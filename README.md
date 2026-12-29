**한국어** · [English](README.en.md)　/　[프로젝트 개요](https://github.com/KIM-WAN-TAE/dual-arm-act-packing)

# 양팔 하드웨어 · 원격 조작과 모션 재생

## 언제 사용하나요?

처음 조립한 양팔 로봇에서 관절 방향과 초기 자세가 맞는지 확인할 때 씁니다. 사람의 움직임을 따라 하는 모드와 저장한 동작을 반복하는 모드를 분리했습니다.

> **예시** · 그리퍼 부하가 잠깐 80%를 넘은 것과 물체에 걸려 계속 높은 상태를 구분합니다. 기본 설정에서는 7번 연속 높아도 다음 값이 정상이면 다시 0부터 셉니다.

## 핵심 기능과 동작 원리

| 기능별 코드 | 처리 방식과 결과 |
| --- | --- |
| [실시간 추종](src/teleoperate.py#L193-L209) | 리더의 움직임을 읽어 팔로워에 전달합니다. 관절별 방향과 기준점이 맞아야 같은 방향으로 움직입니다. |
| [동작 재생](src/motion_play.py#L107-L142) | 같은 기록을 다시 재생해 초기 자세가 달라졌을 때 궤적이 달라지는지 확인합니다. |
| [부하 감시](src/gripper_guard.py#L23-L44) | 부하의 절댓값이 80% 이상인 상태가 8회 이어지면 `check()`가 위치 유지를 요청합니다. |

**주요 기여** · 부하 판정과 실제 모터 명령을 분리해 장비 없이 경계값을 시험할 수 있게 했습니다. 실제 정지는 호출부가 처리합니다.

[아키텍처](#system-architecture) · [빠른 실행](#빠른-실행)

## System architecture

**Which of these three paths should drive the arm?** Read each column separately. The left follows a leader, the middle replays a recording and the right executes a planned trajectory. Use only one writer on the motor bus at a time. The action server also publishes joint and gripper feedback.

[![Three independent arm control paths](docs/architecture/system.svg)](docs/architecture/system.svg)

<details>
<summary>View the Mermaid diagram</summary>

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
    classDef source fill:#f2f5f9,stroke:#728399,color:#2b435e,stroke-width:2px
    class A,B,C source
    classDef operation fill:#ebf4ff,stroke:#447bbc,color:#123f77,stroke-width:2px
    class D,E,F,G,H,I,L operation
    classDef result fill:#e4f7f1,stroke:#238270,color:#085949,stroke-width:2px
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

## 빠른 실행

<details>
<summary>이 브랜치 내려받기</summary>

```bash
git clone --branch project/arm-control --single-branch https://github.com/KIM-WAN-TAE/dual-arm-act-packing.git
cd dual-arm-act-packing
```

</details>

**Python 3.12** · 저장소 루트에서 실행합니다.

```bash
PYTHONPATH=src python3 - <<'PY'
import gripper_guard as guard
guard.configure(1)
print([guard.check(81) for _ in range(8)])
print(guard.check(0))
PY
```

8번째 표본만 `True`가 되고 부하가 사라지면 `False`로 돌아옵니다.

### 실제 구동 조건과 순서

ROS 2와 DYNAMIXEL SDK를 준비하고 직렬 포트, 영점, 관절 한계, 비상 정지를 확인합니다. 실시간 추종은 `python3 src/teleoperate.py`, 저장 동작은 `python3 src/motion_play.py`입니다. 두 프로그램이 같은 버스에 동시에 쓰지 않도록 하나만 실행합니다.

## 실험 화면

<img src="https://raw.githubusercontent.com/KIM-WAN-TAE/dual-arm-act-packing/main/docs/portfolio/dual-arm-rig.jpg" width="680" alt="Dual-arm hardware · Teleoperation and motion replay">

## 코드에서 확인할 지점

그리퍼 부하가 잠깐 튀는 경우와 지속적인 과부하를 구분합니다. 기본 설정에서 임계값을 7회 넘은 뒤 정상으로 돌아오면 카운트가 초기화됩니다. 8회 연속 넘으면 호출부에 고정 요청을 반환합니다. 실제 비상 정지 장치는 별도로 필요합니다.
