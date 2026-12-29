[한국어](README.md) · **English**　/　[Project overview](https://github.com/KIM-WAN-TAE/dual-arm-act-packing/blob/main/README.en.md)

# Dual-arm hardware · Teleoperation and motion replay

This hardware branch covers the checks that precede demonstration collection. Live following and recorded playback use separate paths so joint directions and reference positions can be examined independently.

<img src="https://raw.githubusercontent.com/KIM-WAN-TAE/dual-arm-act-packing/main/docs/portfolio/dual-arm-rig.jpg" width="680" alt="Dual-arm hardware · Teleoperation and motion replay">

## System architecture

Teleoperation, recorded playback and action execution can each write to the bus. Run one writer at a time. In these three paths, only the action server publishes the feedback shown here.

[![Three independent arm control paths](docs/architecture/system.svg)](docs/architecture/system.svg)

<details>
<summary>View the Mermaid diagram</summary>

```mermaid
flowchart TB
    A(["Leader joints · 50 ms timer"])
    B(["Saved motion · JSON · initial pulses"])
    C(["/scenario_trigger · Int32"])
    D["TeleopNode · Read joint angles"]
    E["MotionPlayer · Compute right deltas"]
    F["MoveIt client · IK · trajectory plan"]
    G["follower_callback · Offset from initial pose"]
    H["compute_left_goals · Mirror joint deltas"]
    I["DualArmActionServer · FollowJointTrajectory"]
    J(["Follower bus · Initial pulse + delta"])
    K(["Dual-arm bus · Left + right goals"])
    L["Trajectory execution · Motor goals and feedback"]
    M(["JointState · /joint_states · /gripper_states"])
    N(["JointTrajectory · /executed_trajectory"])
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

### Component interfaces

| Component | Input | Output and design decision |
| --- | --- | --- |
| [Teleoperation](src/teleoperate.py) | Leader joint readings | Publish Float64MultiArray every 50 ms and handle follower goals. The timer period is a target. |
| [Playback](src/motion_play.py) | Recorded motion and initial positions | Calculate mirrored goals relative to the initial pose. Check joint directions before replay. |
| [Action server](src/action.py) | Arm trajectory | Expose joint, gripper and executed trajectory feedback. |
| [Load guard](src/gripper_guard.py) | Absolute load percentage | Default settings require eight consecutive samples at or above 80 percent. The caller applies the hold. |

## What to inspect

The load guard distinguishes spikes from sustained load. A normal reading after seven high samples resets the counter. Eight consecutive high samples request a hold from the caller. Independent hardware emergency stops remain essential.
