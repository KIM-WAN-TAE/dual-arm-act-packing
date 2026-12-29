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

Recording and inference share the follower interface. Only recording needs the leader to supply the target action.

[![Dual-arm imitation learning](docs/architecture/system.svg)](docs/architecture/system.svg)

<details>
<summary>View the Mermaid diagram</summary>

```mermaid
flowchart TD
A["Leader joints"] --> C["Parallel collection"]
B["Follower joints and camera frames"] --> C
C --> D["Paired action and observation"]
D --> E["LeRobot dataset"]
E --> F["ACT training"]
F --> G["Policy cache"]
H["Web panel or TCP command"] --> I["Command validation"]
I --> G
B --> J["ACT inference"]
G --> J
J --> K["Follower action"]
```

</details>

### Component interfaces

| Component | Input | Output and design decision |
| --- | --- | --- |
| [Recorder](src/dual_arm/scripts/lerobot_record.py) | Leader action and follower observation | Wait for both reads before adding a frame. Parallel reads reduce waiting time but do not guarantee a common hardware timestamp. |
| [ACT](src/dual_arm/policies/act/modeling_act.py) | Joint state and images | Predict a sequence of actions. At 20 FPS an 80-step horizon covers four seconds. |
| [Command parser](src/dual_arm/scripts/command_control.py) | Local control message | Prioritize stop and reject ambiguous colors. A policy switch must clear the previous policy state. |

### Policy switch

[![Switching policies between observations](docs/architecture/runtime.svg)](docs/architecture/runtime.svg)

<details>
<summary>View the Mermaid diagram</summary>

```mermaid
sequenceDiagram
    participant UI as Operator
    participant R as Recorder
    participant P as Policy cache
    participant F as Follower
    UI->>R: Select a different color
    R->>P: Resolve the requested policy
    P-->>R: Policy and processors
    R->>R: Reset state for the new selection
    F-->>R: Next observation
    R->>F: Action from the selected policy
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
