[한국어](README.md) · **English**　/　[Project overview](https://github.com/KIM-WAN-TAE/dual-arm-act-packing/blob/main/README.en.md)

# Dual-arm hardware · Teleoperation and motion replay

## When to use it

Use this branch when commissioning a dual-arm rig. Check joint direction and zero positions through live following or repeat a known motion with playback.

> **Example** · A brief load spike can resemble a jam. With the default settings, seven high readings followed by one normal reading reset the count to zero.

## How it works

| Source by feature | What the code does |
| --- | --- |
| [Follow](src/teleoperate.py#L193-L209) | Map leader movement to the follower using joint direction and reference positions. |
| [Replay](src/motion_play.py#L107-L142) | Repeat a saved motion to isolate the effect of a changed starting pose. |
| [Load guard](src/gripper_guard.py#L23-L44) | After eight consecutive samples at or above 80% absolute load, `check()` requests a position hold. |

**My contribution** · I separated the load decision from motor writes so threshold behavior can be tested offline. The caller must implement the hold.

[Architecture](#system-architecture) · [Quick start](#quick-start)

## System architecture

[한국어](README.md#시스템-아키텍처) · **English**

Teleoperation uses changes in leader angles, playback mirrors a recorded motion, and MoveIt supplies planned trajectories. Run **one command source per motor bus** so conflicting targets cannot reach the same motors.

[![Dual arms · Three command paths for the arm motors](docs/architecture/system.svg)](docs/architecture/system.svg)

<details>
<summary>How each step works</summary>

1. **Teleoperation** · A 50 ms timer samples the leader joints. Add each change from the starting pose to the follower’s initial motor position.
2. **Playback** · Read the recorded right-arm motion and starting positions from JSON. Mirror the changes according to joint direction and send paired goals to both arms.
3. **Planned motion** · A scenario number selects target poses. MoveIt plans a joint trajectory and the action server executes it while publishing joint states, gripper feedback and the executed trajectory.
4. **Load monitoring** · A separate guard returns true after eight consecutive readings at or above 80% absolute load. The caller must write the measured position back as the goal to hold the gripper.

</details>

<details>
<summary>View detailed flow · Mermaid</summary>

```mermaid
flowchart TB
    A(["Leader joints · 50 ms timer"])
    B(["Saved motion · JSON · initial pulses"])
    C(["/scenario_trigger · Scenario number"])
    D["TeleopNode · Read joint angles"]
    E["MotionPlayer · Measure right-arm changes"]
    F["MoveIt client · Plan joint motion from poses"]
    G["follower_callback · Offset from initial pose"]
    H["compute_left_goals · Mirror the right-arm changes"]
    I["DualArmActionServer · FollowJointTrajectory"]
    J(["Follower bus · Initial pulse + delta"])
    K(["Dual-arm bus · Left + right goals"])
    L["Trajectory execution · Send goals and read feedback"]
    M(["JointState · /joint_states · /gripper_states"])
    N(["JointTrajectory · /executed_trajectory"])
    classDef source fill:#f3f7fb,stroke:#96b9de,color:#18324e,stroke-width:2px
    class A,B,C source
    classDef operation fill:#e0eaf5,stroke:#709fd2,color:#18324e,stroke-width:2px
    class D,E,F,G,H,I,L operation
    classDef result fill:#22466d,stroke:#22466d,color:#ffffff,stroke-width:2px
    class J,K,M,N result
    A -->|"read"| D
    B -->|"frames"| E
    C -->|"scenario"| F
    D -->|"/teleop_angles"| G
    E -->|"pulse deltas"| H
    F -->|"left / right"| I
    G -->|"goals"| J
    H -->|"sync write"| K
    I -->|"execute"| L
    L -->|"state"| M
    L -->|"executed path"| N
```

</details>

<details>
<summary>Component interfaces and source files</summary>

| Component | Input | Output and design decision |
| --- | --- | --- |
| [Teleoperation](src/teleoperate.py) | Leader joint readings | Publish Float64MultiArray every 50 ms and handle follower goals. The timer period is a target. |
| [Playback](src/motion_play.py) | Recorded motion and initial positions | Calculate mirrored goals relative to the initial pose. Check joint directions before replay. |
| [Action server](src/action.py) | Arm trajectory | Expose joint, gripper and executed trajectory feedback. |
| [Load guard](src/gripper_guard.py) | Absolute load percentage | Default settings require eight consecutive samples at or above 80 percent. The caller applies the hold. |

[`teleoperate.py`](src/teleoperate.py) · [`motion_play.py`](src/motion_play.py) · [`gripper_guard.py`](src/gripper_guard.py)

</details>

## Quick start

<details>
<summary>Get this branch</summary>

```bash
git clone --branch project/arm-control --single-branch https://github.com/KIM-WAN-TAE/dual-arm-act-packing.git
cd dual-arm-act-packing
```

</details>

**Python 3.12** · From the repository root

```bash
PYTHONPATH=src python3 - <<'PY'
import gripper_guard as guard
guard.configure(1)
print([guard.check(81) for _ in range(8)])
print(guard.check(0))
PY
```

Only sample eight returns `True`. The unloaded sample returns `False`.

### Run the system

With ROS 2 and the DYNAMIXEL SDK, verify serial ports, zero offsets, limits and the physical stop. Use `python3 src/teleoperate.py` for live following or `python3 src/motion_play.py` for playback. Keep one writer per motor bus.

## Reference image

<img src="https://raw.githubusercontent.com/KIM-WAN-TAE/dual-arm-act-packing/main/docs/portfolio/dual-arm-rig.jpg" width="680" alt="Dual-arm hardware · Teleoperation and motion replay">

## What to inspect

The load guard distinguishes spikes from sustained load. A normal reading after seven high samples resets the counter. Eight consecutive high samples request a hold from the caller. Independent hardware emergency stops remain essential.
