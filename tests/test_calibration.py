import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from dual_arm.calibration_io import load_calibration


class CalibrationTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "arm.json"
        self.row = dict(id=1, range_min=-100, range_max=100, drive_mode=0, homing_offset=0)

    def test_valid_extended_range(self):
        self.path.write_text(json.dumps({"joint": self.row}))
        self.assertEqual(load_calibration(self.path, {"joint": 1})["joint"], self.row)

    def test_wrong_motor_or_empty_range(self):
        for values in [dict(id=3), dict(range_max=-100), dict(range_min=None)]:
            self.path.write_text(json.dumps({"joint": dict(self.row, **values)}))
            with self.assertRaises(ValueError):
                load_calibration(self.path, {"joint": 1})

    def test_missing_file_never_uses_defaults(self):
        with self.assertRaises(FileNotFoundError):
            load_calibration(self.path, {"joint": 1})
