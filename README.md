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

[아키텍처](#시스템-아키텍처) · [빠른 실행](#빠른-실행)

<a name="system-architecture"></a>

## 시스템 아키텍처

**한국어** · [English](README.en.md#system-architecture)

사람이 내린 명령과 로봇이 본 장면을 병렬로 읽고 **두 입력이 모두 도착해야** 한 프레임을 저장합니다. ACT는 이렇게 짝지은 기록을 학습하고, 실행 중에는 선택한 색상에 맞춰 새 관측에서 다음 동작을 예측합니다.

[![ACT · 시연 녹화와 색상별 양팔 제어](docs/architecture/system.ko.svg)](docs/architecture/system.ko.svg)

<details>
<summary>단계별 동작 설명</summary>

1. **시연 녹화** · 리더 팔의 목표 관절각과 팔로워의 영상·관절각을 병렬로 읽습니다. 양쪽이 모두 도착해야 LeRobot 데이터에 한 프레임을 추가합니다. 두 장치의 측정 시각이 정확히 같다는 보장은 없습니다.
2. **동작 학습** · ACT는 한 장면에서 이어질 여러 동작을 한 번에 예측하도록 학습합니다. 20 Hz 기록에서 80개 목표는 이후 4초 동안의 움직임에 해당합니다.
3. **정책 선택** · 웹이나 TCP 명령에 색상이 하나만 있으면 해당 모델과 전처리·후처리기를 고릅니다. 정지 요청이 우선이며 색상이 모호하면 대기합니다.
4. **반복 제어** · 현재 영상과 관절각을 모델에 넣고 예측한 시퀀스에서 다음 목표를 팔로워에 보냅니다. 팔이 움직인 뒤의 관측이 다음 예측에 쓰입니다.

</details>

<details>
<summary>세부 처리 흐름 보기 · Mermaid</summary>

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

### 색상 전환과 이전 동작 초기화

새 색상의 모델이 메모리에 있으면 재사용하고 없으면 체크포인트를 읽습니다. 어느 쪽이든 모델과 두 처리기의 상태를 초기화해 이전 색상의 남은 동작을 이어서 실행하지 않도록 합니다.

[![ACT · 색상 변경 시 이전 동작 초기화](docs/architecture/runtime.ko.svg)](docs/architecture/runtime.ko.svg)

<details>
<summary>세부 처리 흐름 보기 · Mermaid</summary>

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
<summary>관련 소스와 인터페이스</summary>

| 구성 요소 | 입력 | 처리와 출력 |
| --- | --- | --- |
| [기록기](src/dual_arm/scripts/lerobot_record.py) | 리더 명령과 팔로워 관측 | 두 읽기가 끝나면 한 프레임을 저장합니다. |
| [ACT](src/dual_arm/policies/act/modeling_act.py) | 관절 상태와 영상 | 20 Hz 기준으로 80개 시점은 4초 분량입니다. |
| [명령 해석기](src/dual_arm/scripts/command_control.py) | 색상과 조작 요청 | 정지 요청을 우선하고 모호한 색상은 거부합니다. |

[`lerobot_record.py`](src/dual_arm/scripts/lerobot_record.py) · [`modeling_act.py`](src/dual_arm/policies/act/modeling_act.py) · [`command_control.py`](src/dual_arm/scripts/command_control.py) · [`lerobot_train.py`](src/dual_arm/scripts/lerobot_train.py)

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
