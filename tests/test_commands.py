import json
import socket
import unittest
from unittest.mock import patch

from dual_arm.scripts.command_control import decode_command, parse_command, send_command
from dual_arm.scripts import web_control


class CommandTests(unittest.TestCase):
    def test_korean_and_english(self):
        self.assertEqual(parse_command("초록색 집어 줘"), ("policy", "green"))
        self.assertEqual(parse_command("Pick RED!"), ("policy", "red"))
        self.assertEqual(parse_command("파란 물체"), ("policy", "blue"))

    def test_ambiguous_or_unknown(self):
        for text in ("blue and red", "acquired", "question", "", "redwood"):
            self.assertEqual(parse_command(text), ("idle", "none"))

    def test_stop_overrides_action(self):
        self.assertEqual(parse_command("정지 후 홈"), ("idle", "none"))

    def test_package_is_not_process_exit(self):
        self.assertEqual(parse_command("포장 종료"), ("package_complete", "none"))
        self.assertEqual(parse_command("q"), ("exit", "none"))

    def test_invalid_policy_request(self):
        for line in ['{"mode":"policy"}', '{"mode":"idle","color":"red"}', '[]', 'bad']:
            with self.assertRaises(ValueError):
                decode_command(line)

    def test_wire_format_on_loopback(self):
        with socket.socket() as server:
            server.settimeout(2)
            server.bind(("127.0.0.1", 0))
            server.listen()
            send_command("초록", *server.getsockname())
            conn, _ = server.accept()
            with conn, conn.makefile("rb") as stream:
                line = stream.readline()
                self.assertTrue(line.endswith(b"\n"))
                self.assertEqual(json.loads(line), dict(mode="policy", color="green", raw_text="초록"))

    @patch.object(web_control, "send_command")
    def test_web_requests(self, send):
        client = web_control.app.test_client()
        self.assertEqual(client.get("/send?command=red").status_code, 405)
        for body in ([], {"command": []}, {"command": "other"}):
            self.assertEqual(client.post("/send", json=body).status_code, 400)
        send.assert_not_called()
        send.return_value = parse_command("red")
        self.assertEqual(client.post("/send", json={"command": "red"}).status_code, 200)
        send.assert_called_once_with("red")
        send.side_effect = ConnectionRefusedError()
        self.assertEqual(client.post("/send", json={"command": "red"}).status_code, 503)
