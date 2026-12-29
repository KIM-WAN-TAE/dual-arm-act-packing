[한국어](README.md) · **English**　 /　[All projects](https://github.com/KIM-WAN-TAE/KIM-WAN-TAE/blob/main/README.en.md)　 /　[CI](https://github.com/KIM-WAN-TAE/dual-arm-act-packing/actions/workflows/checks.yml)

# Dual-arm manipulation and packing with ACT

I compared camera placement, recording frequency and action horizons on a custom robot. The recorder reads the leader action and follower observation concurrently. During inference a command selects a color-specific ACT policy.

<p align="center"><a href="assets/demo.gif"><img width="400" src="assets/demo.gif" alt="Physical grasping experiment with two camera views"></a></p>

## Engineering decisions

| Observation | Change and outcome |
| --- | --- |
| Joint travel differs by motor | Measured each joint’s limits for normalization. |
| The gripper occluded the object | Changed the overhead view from 90° to 45° and added a close-up view. |
| Sequential reads delayed recording | Read leader actions and follower state concurrently. The recorded rate on the experimental rig improved from **10 to 20 FPS**. |
| Action horizon affected grasp consistency | Compared 20, 40, 60, 80 and 100 steps at 20 FPS. In that experiment, 80 steps (four seconds) gave the most stable behavior. |

These are observations from the original experiments. Current green and red checkpoints default to 100 steps, blue to 80. The video illustrates manipulation. Full packing success was not measured.

## Code map

- [Recording and inference](src/dual_arm/scripts/lerobot_record.py) · Parallel reads, runtime caching and state resets on policy changes.
- [Training](src/dual_arm/scripts/lerobot_train.py) · [ACT](src/dual_arm/policies/act/modeling_act.py) · Built on Hugging Face LeRobot with hardware-specific integration.
- [Command parser](src/dual_arm/scripts/command_control.py) · [Web panel](src/dual_arm/scripts/web_control.py) · Local TCP, stop priority and rejection of ambiguous colors.
- [Calibration](src/dual_arm/calibration_io.py) · Validate joint names, bus IDs and ranges before using a file.

## Hardware-free tests

```bash
python3 -m pip install "Flask>=3,<4"
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

The tests use a loopback socket and Flask test client. The [hardware guide](docs/hardware.ko.md) contains two- and three-camera recording, training and evaluation commands.

## Hardware requirements

The active drivers use follower IDs 1–8 and leader IDs 21–28. The [legacy examples](examples/legacy_calibration/) have a different layout. Supply measured `calibration/follower.json` and `calibration/leader.json` for your rig. Never rely on the software idle command for emergency stopping.

Set `GREEN_POLICY_PATH`, `RED_POLICY_PATH` and `BLUE_POLICY_PATH` to trained checkpoints. The command server defaults to `127.0.0.1:8765`. Run `PYTHONPATH=src python3 -m dual_arm.scripts.web_control` to open the local panel at `http://127.0.0.1:5000`.
