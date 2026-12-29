**한국어** · [English](README.en.md)　 /　[전체 프로젝트](https://github.com/KIM-WAN-TAE?tab=repositories)　 /　[CI](https://github.com/KIM-WAN-TAE/dual-arm-act-packing/actions/workflows/checks.yml)

# 양팔 로봇의 물체 파지와 포장 실험

## 언제 사용하나요?

사람이 두 팔로 물건을 집어 포장하는 과정을 시연하면, 로봇이 카메라 영상과 관절 상태를 보고 다음 동작을 따라 하도록 학습합니다. 시연 녹화부터 물체 색상에 맞는 모델 선택까지 다룹니다.

> **예시** · 녹화 속도가 10 FPS에서 20 FPS로 오르면 두 기록 사이의 간격은 100 ms에서 50 ms로 줄어듭니다. 같은 4초 동안 손과 물체의 변화를 40쌍 대신 80쌍의 관측과 명령으로 남길 수 있습니다.

## 핵심 기능과 동작 원리

| 기능별 코드 | 처리 방식과 결과 |
| --- | --- |
| [시연 수집](src/dual_arm/scripts/lerobot_record.py#L800-L819) | 조작자가 움직인 리더 팔의 명령과 실제로 움직이는 팔의 관측을 동시에 읽고, 둘 다 도착하면 한 프레임을 저장합니다. |
| [모방학습](src/dual_arm/policies/act/modeling_act.py#L125-L134) | ACT는 한 번에 여러 시점의 동작을 예측합니다. 20 FPS로 녹화한 데이터에서 80스텝은 4초 분량입니다. |
| [모델 선택](src/dual_arm/scripts/command_control.py#L55-L98) | 색상 명령으로 정책을 선택합니다. 정지 명령이 섞여 있으면 색상보다 정지를 우선합니다. |

**주요 기여** · LeRobot 수집기의 두 읽기 작업을 병렬화하고 카메라 배치와 예측 길이를 비교했습니다. 20 FPS는 실험 장비의 녹화 속도입니다.

[아키텍처](#system-architecture) · [빠른 실행](#빠른-실행)

## System architecture

**How does a recorded demonstration become a robot action?** Each training example pairs a leader command with the follower’s camera images and joint readings. During execution, a color command selects a trained policy. The dashed path carries fresh observations to that policy for the next movement.

[![ACT recording, training and control](docs/architecture/system.svg)](docs/architecture/system.svg)

<details>
<summary>View the Mermaid diagram</summary>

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

<details>
<summary>Component interfaces and source files</summary>

| Component | Input | Output and design decision |
| --- | --- | --- |
| [Recorder](src/dual_arm/scripts/lerobot_record.py) | Leader action and follower observation | Wait for both reads before adding a frame. Parallel reads reduce waiting time but do not guarantee a common hardware timestamp. |
| [ACT](src/dual_arm/policies/act/modeling_act.py) | Joint state and images | Predict a sequence of actions. At 20 FPS an 80-step horizon covers four seconds. |
| [Command parser](src/dual_arm/scripts/command_control.py) | Local control message | Prioritize stop and reject ambiguous colors. A policy switch must clear the previous policy state. |

[`lerobot_record.py`](src/dual_arm/scripts/lerobot_record.py) · [`lerobot_train.py`](src/dual_arm/scripts/lerobot_train.py) · [`command_control.py`](src/dual_arm/scripts/command_control.py)

</details>

### Policy switch

**What changes when the operator selects a new color?** The recorder checks the cache before loading a checkpoint. Both paths reset the policy and its input and output processors, so the new selection starts with a fresh observation.

[![Switching the active ACT policy](docs/architecture/runtime.svg)](docs/architecture/runtime.svg)

<details>
<summary>View the Mermaid diagram</summary>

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

## 빠른 실행

<details>
<summary>이 브랜치 내려받기</summary>

```bash
git clone --branch main --single-branch https://github.com/KIM-WAN-TAE/dual-arm-act-packing.git
cd dual-arm-act-packing
```

</details>

**Python 3.12 · Flask 3** · 저장소 루트에서 실행합니다.

```bash
python3 -m pip install "Flask>=3,<4"
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

10개 테스트가 통과하면 `OK`가 표시됩니다. 로컬 소켓과 웹 요청을 사용하며 모터는 구동하지 않습니다.

### 실제 구동 조건과 순서

로컬 패널은 `PYTHONPATH=src python3 -m dual_arm.scripts.web_control`로 시작합니다. [장비 설정](docs/hardware.ko.md)에서 관절 ID와 보정 파일을 확인한 뒤 카메라 수에 맞는 수집 명령을 선택하세요.

## 프로젝트 배경

**2026.07 · 제어로봇시스템학회 학부생 논문상**　관련 연구 「사이클로이드 감속기 기반 양팔로봇의 ACT-MoveIt2 융합 제어 및 패키징 공정 응용」을 제1저자로 발표했습니다. 논문은 ACT와 MoveIt 2를 결합한 포장 공정을 다루며, 이 저장소에서는 시범 수집과 ACT 학습, 정책 전환 코드를 확인할 수 있습니다.

<p align="center"><a href="assets/demo.gif"><img width="400" src="assets/demo.gif" alt="실제 로봇의 물체 파지와 두 카메라 시점"></a></p>

| Dual-arm hardware | Camera placement study |
| --- | --- |
| <img src="docs/portfolio/dual-arm-rig.jpg" alt="Dual-arm rig and objects on a tray" width="420"> | <img src="docs/portfolio/camera-views.png" alt="Gripper and overhead camera views" width="300"> |

왼쪽은 양팔 플랫폼, 오른쪽은 카메라 배치를 비교한 선행 실험입니다. [4000 × 3000 원본 사진](docs/portfolio/dual-arm-rig.jpg)에서 작업 공간을, 오른쪽 두 시점에서 손끝이 물체를 가리는 구간을 확인할 수 있습니다.

## 브랜치별 구현

- [`project/arm-control`](https://github.com/KIM-WAN-TAE/dual-arm-act-packing/tree/project/arm-control) · 텔레오퍼레이션, 모션 재생, 그리퍼 부하 감시

## 무엇을 바꿨나

| 문제 | 조치와 관찰 |
| --- | --- |
| 관절별 가동 범위가 다름 | 모터별 최솟값과 최댓값을 측정해 정규화 기준에 반영했습니다. |
| 그리퍼 근처에서 물체가 가려짐 | 위쪽 카메라 각도를 90°에서 45°로 바꾸고 그리퍼 근접 시점을 추가했습니다. |
| 관측과 명령을 차례로 읽는 동안 발생하는 지연 | 리더의 동작과 팔로워 관측을 두 작업으로 나눠 동시에 읽었습니다. 당시 장비의 기록 주기는 **10 → 20 FPS**로 개선됐습니다. |
| 행동 묶음의 길이 선택 | 20 FPS에서 20·40·60·80·100을 비교했습니다. 해당 파지 실험에서는 80이 가장 안정적이었습니다. 80스텝은 4초 분량입니다. |

위 비교는 실험 당시 관찰입니다. 현재 색상별 기본값은 초록·빨강 100, 파랑 80입니다. 영상은 물체 조작 예시이며 완제품 포장 공정의 성공률을 평가하지 않았습니다.

## 구현 살펴보기

- [수집 및 정책 교체](src/dual_arm/scripts/lerobot_record.py) · 관측과 조작 명령의 병렬 수집, 정책 캐시, 색상 변경 시 상태 초기화
- [ACT 학습](src/dual_arm/scripts/lerobot_train.py) · [모델 구현](src/dual_arm/policies/act/modeling_act.py) · Hugging Face LeRobot 기반 코드와 장비별 변경 사항
- [명령 해석](src/dual_arm/scripts/command_control.py) · [웹 화면](src/dual_arm/scripts/web_control.py) · 로컬 TCP 명령, 정지 우선순위, 잘못된 색상 거부
- [보정 파일 검증](src/dual_arm/calibration_io.py) · 관절명과 모터 ID, 범위 확인

## 테스트 범위

테스트는 실제 모터 대신 루프백 소켓과 Flask 테스트 클라이언트를 사용합니다. [하드웨어 실험 안내](docs/hardware.ko.md)에 카메라 2대·3대 구성과 학습·평가 명령을 정리했습니다.

## 실기 연결 전

현재 드라이버는 팔로워 ID 1–8, 리더 ID 21–28을 사용합니다. [이전 장비 예시](examples/legacy_calibration/)는 관절 구성이 다릅니다. 장비에서 직접 측정한 `calibration/follower.json`, `calibration/leader.json`을 준비하세요. 보정 파일을 불러올 때 값이 맞지 않으면 중단합니다.

학습 가중치는 `GREEN_POLICY_PATH`, `RED_POLICY_PATH`, `BLUE_POLICY_PATH`로 지정합니다. 명령 서버 기본 주소는 `127.0.0.1:8765`입니다. 웹 제어는 `PYTHONPATH=src python3 -m dual_arm.scripts.web_control`로 열고 `http://127.0.0.1:5000`에 접속합니다. 소프트웨어 대기 명령만으로 비상 정지를 대신할 수 없습니다.
