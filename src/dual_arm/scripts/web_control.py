"""Local control panel. Only explicit JSON commands can reach the robot client."""

from flask import Flask, jsonify, render_template, request

if __package__:
    from .command_control import send_command
else:
    from command_control import send_command

app = Flask(__name__)
COMMANDS = {"green", "red", "blue", "stop", "home", "exit"}


@app.get("/")
def index():
    return render_template("index.html")


@app.post("/send")
def handle_command():
    data = request.get_json(silent=True)
    cmd = data.get("command") if isinstance(data, dict) else None
    if not isinstance(cmd, str) or cmd not in COMMANDS:
        return jsonify(status="error", message="지원하지 않는 명령입니다."), 400
    try:
        mode, color = send_command(cmd)
    except OSError:
        return jsonify(status="error", message="명령 서버와 연결할 수 없습니다."), 503
    return jsonify(status="success", message=f"{mode.value} / {color.value} 전송됨")


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
