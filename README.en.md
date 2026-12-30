[한국어](README.md) · **English**　 /　[All projects](https://github.com/KIM-WAN-TAE?tab=repositories)　 /　[CI](https://github.com/KIM-WAN-TAE/dual-arm-act-packing/actions/workflows/checks.yml)

# Dual-arm manipulation and packing with ACT

## When to use it

An operator demonstrates a two-arm packing task. The robot learns which movements to make from camera images and joint positions. This project covers recording, imitation learning and selection of a trained policy by object color.

> **Example** · Going from 10 to 20 FPS cuts the recording interval from 100 to 50 ms. Four seconds of motion now yield 80 observation–action pairs instead of 40.

## How it works

| Source by feature | What the code does |
| --- | --- |
| [Record](src/dual_arm/scripts/lerobot_record.py#L800-L819) | Read the operator’s command and follower observation concurrently. Write one frame when both reads finish. |
| [Train](src/dual_arm/policies/act/modeling_act.py#L125-L134) | Action Chunking Transformer (ACT) predicts a sequence of actions. An 80-step sequence spans four seconds at 20 FPS. |
| [Select](src/dual_arm/scripts/command_control.py#L55-L98) | Choose the policy for the requested color. A stop instruction takes priority even if the command includes a color. |

**My contribution** · I parallelized the recorder’s two reads and compared camera placement and prediction lengths. The measured 20 FPS describes recording throughput on the rig.

[Architecture](#system-architecture) · [Quick start](#quick-start)

## System architecture

[한국어](README.md#시스템-아키텍처) · **English**

The recorder reads operator commands and robot observations in parallel. It saves a frame **only after both reads finish**. ACT learns from those pairs, then the selected color policy predicts the next motion from fresh observations.

[![ACT · Recording demonstrations and controlling both arms](docs/architecture/system.svg)](docs/architecture/system.svg)

<details>
<summary>How each step works</summary>

1. **Record demonstrations** · Read leader targets and follower images and joint angles concurrently. Append a LeRobot frame once both reads finish. The devices can still have different capture times.
2. **Train ACT** · Learn to predict a sequence of future joint targets from an observation. At 20 Hz, an 80-step training target covers the next four seconds.
3. **Select a policy** · A web or TCP command with one unambiguous color selects the model and its input and output processors. Stop takes priority and ambiguous colors leave the robot idle.
4. **Close the loop** · Feed the latest images and joint angles into the model. Send the next target from its predicted sequence to the follower. The resulting observation informs the next prediction.

</details>

<details>
<summary>View detailed flow · Mermaid</summary>

```mermaid
flowchart TB
    A(["Leader arm · Target joint positions"])
    B(["Follower arm · Cameras and joint positions"])
    C["lerobot_record.py · Wait for both reads before saving a frame"]
    D[("LeRobotDataset · Paired observations and actions")]
    E["ACT training · An 80-step prediction spans 4 s at 20 Hz"]
    F(["Web / TCP · Color command"])
    G[("PolicyRuntime cache · Keep each policy with its processors")]
    H["command_control.py · Prioritize stop and check the color"]
    I["get_or_load_policy_runtime · Reuse a stored policy or load its checkpoint"]
    J["predict_action · Predict a sequence from the latest observation"]
    K(["robot.send_action · Send the next target to the follower"])
    classDef source fill:#f2f5f9,stroke:#728399,color:#2b435e,stroke-width:2px
    class A,B,D,F,G source
    classDef operation fill:#ebf4ff,stroke:#447bbc,color:#123f77,stroke-width:2px
    class C,E,H,I,J operation
    classDef result fill:#e4f7f1,stroke:#238270,color:#085949,stroke-width:2px
    class K result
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
    B -.->|"live observation"| J
```

</details>

### Switching colors without carrying over actions

Reuse the selected model from memory or load its checkpoint. Both paths reset the policy and both processors so pending actions from the previous color do not carry over.

[![ACT · Resetting pending actions on a color change](docs/architecture/runtime.svg)](docs/architecture/runtime.svg)

<details>
<summary>View detailed flow · Mermaid</summary>

```mermaid
flowchart TB
    A(["Web / TCP · Operator command"])
    B{"command_control.py · One clear color and no stop request?"}
    C(["Keep selection unchanged · Stop or ambiguous request"])
    D{"get_or_load_policy_runtime · Is the checkpoint already in memory?"}
    E[("Reuse PolicyRuntime · Policy + processors")]
    F["make_policy_runtime · Load the model and its processors"]
    G["reset() · Policy · preprocessor · postprocessor"]
    H(["predict_action · New observation → follower target"])
    classDef source fill:#f2f5f9,stroke:#728399,color:#2b435e,stroke-width:2px
    class A,E source
    classDef operation fill:#ebf4ff,stroke:#447bbc,color:#123f77,stroke-width:2px
    class F,G operation
    classDef decision fill:#fff5dc,stroke:#b7761a,color:#7a4505,stroke-width:2px
    class B,C,D decision
    classDef result fill:#e4f7f1,stroke:#238270,color:#085949,stroke-width:2px
    class H result
    A -->|"parse"| B
    B -->|"no switch"| C
    B -->|"valid color"| D
    D -->|"already loaded"| E
    D -->|"load now"| F
    E -->|"reuse"| G
    F -->|"initialized"| G
    G -->|"next frame"| H
```

</details>

<details>
<summary>Component interfaces and source files</summary>

| Component | Input | Output and design decision |
| --- | --- | --- |
| [Recorder](src/dual_arm/scripts/lerobot_record.py) | Leader action and follower observation | Wait for both reads before adding a frame. Parallel reads reduce waiting time but do not guarantee a common hardware timestamp. |
| [ACT](src/dual_arm/policies/act/modeling_act.py) | Joint state and images | Predict a sequence of actions. At 20 FPS an 80-step horizon covers four seconds. |
| [Command parser](src/dual_arm/scripts/command_control.py) | Local control message | Prioritize stop and reject ambiguous colors. A policy switch must clear the previous policy state. |

[`lerobot_record.py`](src/dual_arm/scripts/lerobot_record.py) · [`lerobot_train.py`](src/dual_arm/scripts/lerobot_train.py) · [`command_control.py`](src/dual_arm/scripts/command_control.py)

</details>

## Quick start

<details>
<summary>Get this branch</summary>

```bash
git clone --branch main --single-branch https://github.com/KIM-WAN-TAE/dual-arm-act-packing.git
cd dual-arm-act-packing
```

</details>

**Python 3.12 · Flask 3** · From the repository root

```bash
python3 -m pip install "Flask>=3,<4"
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

Expect `OK` after 10 tests. The suite uses a loopback socket and HTTP test client without driving motors.

### Run the full workflow

Start the local panel with `PYTHONPATH=src python3 -m dual_arm.scripts.web_control`. Match joint IDs and calibration files to the rig before choosing the two- or three-camera command in the [hardware guide](docs/hardware.ko.md).

## Project context

**July 2026 · Undergraduate Paper Award, Institute of Control, Robotics and Systems**　As first author, I presented related work on combining ACT and MoveIt 2 for packaging with a dual-arm robot using cycloidal reducers. This repository covers demonstration collection, ACT training and policy switching.

<p align="center"><a href="assets/demo.gif"><img width="400" src="assets/demo.gif" alt="Physical grasping experiment with two camera views"></a></p>

| Dual-arm hardware | Camera placement study |
| --- | --- |
| <img src="docs/portfolio/dual-arm-rig.jpg" alt="Dual-arm rig and objects on a tray" width="420"> | <img src="docs/portfolio/camera-views.png" alt="Gripper and overhead camera views" width="300"> |

The rig and the camera comparison come from separate stages of the project. The original 4000 × 3000 [hardware photo](docs/portfolio/dual-arm-rig.jpg) shows the workspace. Compare the gripper view with the overhead image to see where the fingers obscure the object.

## Related branches

- [`project/arm-control`](https://github.com/KIM-WAN-TAE/dual-arm-act-packing/blob/project/arm-control/README.en.md) · Teleoperation, motion replay and gripper load checks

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

## Test scope

The tests use a loopback socket and Flask test client. The [hardware guide](docs/hardware.ko.md) contains two- and three-camera recording, training and evaluation commands.

## Hardware requirements

The active drivers use follower IDs 1–8 and leader IDs 21–28. The [legacy examples](examples/legacy_calibration/) have a different layout. Supply measured `calibration/follower.json` and `calibration/leader.json` for your rig. Never rely on the software idle command for emergency stopping.

Set `GREEN_POLICY_PATH`, `RED_POLICY_PATH` and `BLUE_POLICY_PATH` to trained checkpoints. The command server defaults to `127.0.0.1:8765`. Run `PYTHONPATH=src python3 -m dual_arm.scripts.web_control` to open the local panel at `http://127.0.0.1:5000`.
