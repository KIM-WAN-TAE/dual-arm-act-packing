[한국어](README.md) · **English**　 /　[All projects](https://github.com/KIM-WAN-TAE/KIM-WAN-TAE/blob/main/README.en.md)　 /　[CI](https://github.com/KIM-WAN-TAE/dual-arm-act-packing/actions/workflows/checks.yml)

# Dual-arm manipulation and packing with ACT

I compared camera placement, recording frequency and action horizons on a custom robot. The recorder reads the leader action and follower observation concurrently. During inference a command selects a color-specific ACT policy.

**July 2026 · Undergraduate Paper Award, Institute of Control, Robotics and Systems**　As first author, I presented related work on combining ACT and MoveIt 2 for packaging with a dual-arm robot using cycloidal reducers. This repository covers demonstration collection, ACT training and policy switching.

<p align="center"><a href="assets/demo.gif"><img width="400" src="assets/demo.gif" alt="Physical grasping experiment with two camera views"></a></p>

| Dual-arm hardware | Camera placement study |
| --- | --- |
| <img src="docs/portfolio/dual-arm-rig.jpg" alt="Dual-arm rig and objects on a tray" width="420"> | <img src="docs/portfolio/camera-views.png" alt="Gripper and overhead camera views" width="300"> |

The rig and the camera comparison come from separate stages of the project. The original 4000 × 3000 [hardware photo](docs/portfolio/dual-arm-rig.jpg) shows the workspace. Compare the gripper view with the overhead image to see where the fingers obscure the object.

## Related branches

- [`project/arm-control`](https://github.com/KIM-WAN-TAE/dual-arm-act-packing/blob/project/arm-control/README.en.md) · Teleoperation, motion replay and gripper load checks

## System architecture

Parallel reads produce one training pair. During execution the selected ACT policy combines live follower observations with its saved processors.

[![ACT recording, training and control](docs/architecture/system.svg)](docs/architecture/system.svg)

<details>
<summary>View the Mermaid diagram</summary>

```mermaid
flowchart TB
    A(["Leader · Joint targets"])
    B(["Follower · Joint state · cameras"])
    C["lerobot_record.py · Wait for both reads"]
    D[("LeRobotDataset · Observation + action")]
    E["ACT training · 80 steps at 20 FPS = 4 s"]
    F(["Web / TCP · Color command"])
    G[("PolicyRuntime cache · Policy and processors by path")]
    H["command_control.py · Stop first · reject ambiguous colors"]
    I["get_or_load_policy_runtime · Reuse cached runtime or load checkpoint"]
    J["predict_action · Live observation → action chunk"]
    K(["robot.send_action · Follower joint targets"])
    A -->|"action"| C
    B -->|"observation"| C
    C -->|"add_frame"| D
    D -->|"episodes"| E
    E -->|"checkpoints"| G
    F -->|"parse"| H
    G -->|"policy runtime"| I
    H -->|"selected path"| I
    I -->|"reset on switch"| J
    J -->|"next action"| K
    B -.->|" live observation"| J
```

</details>

### Component interfaces

| Component | Input | Output and design decision |
| --- | --- | --- |
| [Recorder](src/dual_arm/scripts/lerobot_record.py) | Leader action and follower observation | Wait for both reads before adding a frame. Parallel reads reduce waiting time but do not guarantee a common hardware timestamp. |
| [ACT](src/dual_arm/policies/act/modeling_act.py) | Joint state and images | Predict a sequence of actions. At 20 FPS an 80-step horizon covers four seconds. |
| [Command parser](src/dual_arm/scripts/command_control.py) | Local control message | Prioritize stop and reject ambiguous colors. A policy switch must clear the previous policy state. |

### Policy switch

An accepted color selects a checkpoint by path. The policy and both processors reset before inference on a fresh observation.

[![Switching the active ACT policy](docs/architecture/runtime.svg)](docs/architecture/runtime.svg)

<details>
<summary>View the Mermaid diagram</summary>

```mermaid
flowchart TB
    A(["Web / TCP · Operator command"])
    B{"command_control.py · Exactly one color and no stop?"}
    C(["Stop / ambiguous · Do not select a new color"])
    D{"get_or_load_policy_runtime · Cached path?"}
    E[("Reuse PolicyRuntime · Policy + processors")]
    F["make_policy_runtime · Load and cache"]
    G["reset() · Policy · preprocessor · postprocessor"]
    H(["predict_action · New observation → follower target"])
    A -->|"parse"| B
    B -->|"no switch"| C
    B -->|"valid color"| D
    D -->|"hit"| E
    D -->|"miss"| F
    E -->|"reuse"| G
    F -->|"initialized"| G
    G -->|"next frame"| H
```

</details>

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
