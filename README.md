**한국어** · [English](README.en.md)　/　[프로젝트 개요](https://github.com/KIM-WAN-TAE/dual-arm-act-packing)

# 양팔 하드웨어 · 원격 조작과 모션 재생

시범을 수집하기 전에 양쪽 팔의 초기 위치와 회전 방향을 맞추는 하드웨어 실험입니다. 실시간 추종과 저장한 동작의 재생을 별도로 구성했습니다.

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

## 코드에서 확인할 지점

그리퍼 부하가 잠깐 튀는 경우와 지속적인 과부하를 구분합니다. 기본 설정에서 임계값을 7회 넘은 뒤 정상으로 돌아오면 카운트가 초기화됩니다. 8회 연속 넘으면 호출부에 고정 요청을 반환합니다. 실제 비상 정지 장치는 별도로 필요합니다.
