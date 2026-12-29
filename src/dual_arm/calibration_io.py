"""Validate hardware-specific calibration before assigning it to a motor bus."""
import json
from pathlib import Path


def load_calibration(path, motor_ids):
    source = Path(path).expanduser()
    data = json.loads(source.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or set(data) != set(motor_ids):
        raise ValueError(f"{source}: joint names must match the configured bus")
    for name, expected in motor_ids.items():
        row = data[name]
        if not isinstance(row, dict) or row.get("id") != expected:
            raise ValueError(f"{source}: expected motor {expected} for {name}")
        if any(type(row.get(key)) is not int for key in (
            "id", "range_min", "range_max", "homing_offset", "drive_mode"
        )) or row["range_min"] >= row["range_max"]:
            raise ValueError(f"{source}: invalid calibration for {name}")
    return data
