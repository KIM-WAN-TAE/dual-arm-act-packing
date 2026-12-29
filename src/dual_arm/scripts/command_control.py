import json
import logging
import os
import re
import socket
from dataclasses import dataclass
from enum import Enum
from threading import Lock
from threading import Thread
from typing import Optional


class RobotMode(str, Enum):
    IDLE = "idle"
    POLICY = "policy"
    RESET_HOME = "reset_home"
    EXIT = "exit"
    PACKAGE_START = "package_start"
    PACKAGE_COMPLETE = "package_complete"


class ObjectColor(str, Enum):
    NONE = "none"
    GREEN = "green"
    RED = "red"
    BLUE = "blue"


@dataclass
class CommandState:
    mode: RobotMode = RobotMode.IDLE
    color: ObjectColor = ObjectColor.NONE
    raw_text: str = ""
    version: int = 0


# Override these paths for the trained checkpoints on the control machine.
POLICY_REGISTRY = {
    color: os.getenv(
        f"{color.name}_POLICY_PATH", f"checkpoints/{color.value}/pretrained_model"
    )
    for color in (ObjectColor.GREEN, ObjectColor.RED, ObjectColor.BLUE)
}

CHUNK_REGISTRY = {
    ObjectColor.GREEN: int(os.getenv("GREEN_CHUNK_SIZE", "100")),
    ObjectColor.RED: int(os.getenv("RED_CHUNK_SIZE", "100")),
    ObjectColor.BLUE: int(os.getenv("BLUE_CHUNK_SIZE", "80")),
}

COMMAND_HOST = os.getenv("COMMAND_HOST", "127.0.0.1")
COMMAND_PORT = int(os.getenv("COMMAND_PORT", "8765"))


def parse_command(text: str) -> tuple[RobotMode, ObjectColor]:
    """Parse Korean phrases and whole English tokens. A stop takes priority."""
    text = " ".join(text.lower().split())

    def matches(*words):
        return any(
            re.search(r"(?<![a-z0-9_])" + re.escape(word) + r"(?![a-z0-9_])", text)
            if word.isascii()
            else word in text
            for word in words
        )

    if matches("멈춰", "정지", "대기", "stop", "idle", "wait"):
        return RobotMode.IDLE, ObjectColor.NONE
    if matches(
        "포장종료",
        "포장 종료",
        "포장완료",
        "포장 완료",
        "package end",
        "package_end",
        "package complete",
        "package_complete",
    ):
        return RobotMode.PACKAGE_COMPLETE, ObjectColor.NONE
    if matches("종료", "끝내", "끝", "exit", "quit") or text == "q":
        return RobotMode.EXIT, ObjectColor.NONE
    if matches("포장시작", "포장 시작", "package start", "package_start"):
        return RobotMode.PACKAGE_START, ObjectColor.NONE
    if matches("초기화", "원위치", "홈", "home", "reset"):
        return RobotMode.RESET_HOME, ObjectColor.NONE

    colors = [
        color
        for color, words in (
            (ObjectColor.GREEN, ("초록", "녹색", "green")),
            (ObjectColor.RED, ("빨강", "빨간", "적색", "red")),
            (ObjectColor.BLUE, ("파랑", "파란", "청색", "blue")),
        )
        if matches(*words)
    ]
    if len(colors) == 1:
        return RobotMode.POLICY, colors[0]
    return RobotMode.IDLE, ObjectColor.NONE


def command_input_loop(command_state: CommandState, state_lock: Lock, events: dict):
    print("[Command] 자연어 명령 대기: 초록/빨강/파랑 물체 잡아줘, 멈춰, 초기화, 종료")

    while not events.get("stop_recording", False):
        try:
            text = input("[명령 입력] ").strip()
        except EOFError:
            break

        if not text:
            continue

        mode, color = parse_command(text)

        with state_lock:
            command_state.mode = mode
            command_state.color = color
            command_state.raw_text = text
            command_state.version += 1

        logging.info(
            "[Command] text=%r mode=%s color=%s", text, mode.value, color.value
        )

        if mode == RobotMode.EXIT:
            events["stop_recording"] = True
            break


def decode_command(line: str) -> tuple[RobotMode, ObjectColor, str]:
    payload = json.loads(line)
    if not isinstance(payload, dict):
        raise ValueError("Expected a JSON object")
    mode = RobotMode(payload["mode"])
    color = ObjectColor(payload.get("color", "none"))
    raw_text = payload.get("raw_text", "")
    if (mode == RobotMode.POLICY) != (color != ObjectColor.NONE) or not isinstance(
        raw_text, str
    ):
        raise ValueError("Invalid mode, color or text")
    return mode, color, raw_text


def command_server_loop(
    command_state: CommandState, state_lock: Lock, events: dict, host: str, port: int
):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind((host, port))
        server.listen()
        server.settimeout(0.5)
        logging.info("[Command] Listening on %s:%s", host, port)
        print(f"[Command] 명령 수신 서버 대기 중: {host}:{port}")

        while not events.get("stop_recording", False):
            try:
                conn, addr = server.accept()
            except socket.timeout:
                continue

            with conn:
                logging.info("[Command] Client connected: %s", addr)
                for raw_line in conn.makefile("r", encoding="utf-8"):
                    if events.get("stop_recording", False):
                        break

                    try:
                        mode, color, raw_text = decode_command(raw_line)
                    except (ValueError, TypeError, KeyError) as exc:
                        logging.warning("[Command] Invalid command payload: %s", exc)
                        continue

                    with state_lock:
                        command_state.mode = mode
                        command_state.color = color
                        command_state.raw_text = raw_text
                        command_state.version += 1

                    logging.info(
                        "[Command] received mode=%s color=%s text=%r",
                        mode.value,
                        color.value,
                        raw_text,
                    )

                    if mode == RobotMode.EXIT:
                        events["stop_recording"] = True
                        break


def start_command_server(
    command_state: CommandState,
    state_lock: Lock,
    events: dict,
    host: str = COMMAND_HOST,
    port: int = COMMAND_PORT,
) -> Thread:
    thread = Thread(
        target=command_server_loop,
        args=(command_state, state_lock, events, host, port),
        daemon=True,
    )
    thread.start()
    return thread


def send_command(text: str, host: str = COMMAND_HOST, port: int = COMMAND_PORT):
    mode, color = parse_command(text)
    payload = {
        "mode": mode.value,
        "color": color.value,
        "raw_text": text,
    }

    with socket.create_connection((host, port), timeout=2.0) as client:
        client.sendall((json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8"))

    return mode, color


def main():
    print(
        f"[Command] lerobot_record 명령 서버로 송신합니다: {COMMAND_HOST}:{COMMAND_PORT}"
    )
    print(
        "[Command] 예시: 초록 물체 잡아줘 / 빨간 물체 잡아줘 / 파란 물체 잡아줘 / 멈춰 / 초기화 / 종료"
    )

    while True:
        try:
            text = input("[명령 입력] ").strip()
        except EOFError:
            break

        if not text:
            continue

        try:
            mode, color = send_command(text)
        except OSError as exc:
            print(f"[Command] 전송 실패: {exc}")
            print("[Command] lerobot_record.py가 먼저 실행되어 있는지 확인하세요.")
            continue

        print(f"[Command] 전송 완료: mode={mode.value}, color={color.value}")

        if mode == RobotMode.EXIT:
            break


def snapshot_command(
    command_state: Optional[CommandState], state_lock
) -> tuple[RobotMode, ObjectColor, int]:
    if command_state is None or state_lock is None:
        return RobotMode.IDLE, ObjectColor.NONE, 0

    with state_lock:
        return command_state.mode, command_state.color, command_state.version


def set_command_idle(command_state: Optional[CommandState], state_lock):
    if command_state is None or state_lock is None:
        return

    with state_lock:
        command_state.mode = RobotMode.IDLE
        command_state.color = ObjectColor.NONE
        command_state.version += 1


def get_policy_path_for_color(target_color: ObjectColor) -> str | None:
    return POLICY_REGISTRY.get(target_color)


def get_chunk_size_for_color(target_color: ObjectColor) -> int | None:
    return CHUNK_REGISTRY.get(target_color)


if __name__ == "__main__":
    main()
