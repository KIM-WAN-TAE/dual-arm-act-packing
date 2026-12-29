[한국어](README.md) · **English**　/　[Project overview](https://github.com/KIM-WAN-TAE/dual-arm-act-packing/blob/main/README.en.md)

# Dual-arm hardware · Teleoperation and motion replay

This hardware branch covers the checks that precede demonstration collection. Live following and recorded playback use separate paths so joint directions and reference positions can be examined independently.

<img src="https://raw.githubusercontent.com/KIM-WAN-TAE/dual-arm-act-packing/main/docs/portfolio/dual-arm-rig.jpg" width="680" alt="Dual-arm hardware · Teleoperation and motion replay">

## System architecture

Teleoperation, trajectory execution and recorded playback are alternative hardware entry points. Use only one writer on a motor bus at a time.

[![Moving two arms from a common reference](docs/architecture/system.svg)](docs/architecture/system.svg)

<details>
<summary>View the Mermaid diagram</summary>

```mermaid
flowchart TD
A["Leader positions"] --> B["TeleopNode"]
B -->|/teleop_angles| C["Follower callback"]
D["Recorded motion"] --> E["MotionPlayer"]
F["Left or right trajectory"] --> G["Action server"]
G --> H["/joint_states and /gripper_states"]
G --> I["/executed_trajectory"]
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
