**한국어** · [English](README.en.md)　/　[프로젝트 개요](https://github.com/KIM-WAN-TAE/dual-arm-act-packing)

# 양팔 하드웨어 · 원격 조작과 모션 재생

시범을 수집하기 전에 양쪽 팔의 초기 위치와 회전 방향을 맞추는 하드웨어 실험입니다. 실시간 추종과 저장한 동작의 재생을 별도로 구성했습니다.

<img src="https://raw.githubusercontent.com/KIM-WAN-TAE/dual-arm-act-packing/main/docs/portfolio/dual-arm-rig.jpg" width="680" alt="Dual-arm hardware · Teleoperation and motion replay">

## System architecture

Teleoperation, trajectory execution and recorded playback are alternative hardware entry points. Use only one writer on a motor bus at a time.

[![Moving two arms from a common reference](docs/architecture/system.svg)](docs/architecture/system.svg)

<details>
<summary>Mermaid 다이어그램 펼치기</summary>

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

## 코드에서 확인할 지점

그리퍼 부하가 잠깐 튀는 경우와 지속적인 과부하를 구분합니다. 기본 설정에서 임계값을 7회 넘은 뒤 정상으로 돌아오면 카운트가 초기화됩니다. 8회 연속 넘으면 호출부에 고정 요청을 반환합니다. 실제 비상 정지 장치는 별도로 필요합니다.
