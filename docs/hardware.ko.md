[프로젝트로 돌아가기](../README.md)

# 하드웨어 실험 설정

아래는 실험 장비의 명령 예시입니다. 저장소 루트에서 `export PYTHONPATH="$PWD/src"`를 먼저 실행합니다. 포트, 카메라, 모델 경로, 모터 ID와 장비별 보정 파일을 확인하고 비상 정지 장비를 준비하세요. 기록과 평가 과정에서 로봇이 움직입니다. 데이터 업로드는 기본적으로 꺼져 있습니다.

## 1. 데이터 수집 (Data Collection)
이 프로젝트에서는 데이터 수집 시 카메라를 2개 또는 3개 사용할 수 있습니다.

현재 코드에서 사용하는 카메라 이름은 다음과 같습니다.

| 코드에서 사용하는 이름 | 실제 카메라 | 실제 시점 |
|---|---|---|
| `realsense` | RealSense D435 | Top View, 작업 공간을 위에서 바라보는 카메라 |
| `laptop` | OV9726 USB Camera | Robot View, 로봇 또는 그리퍼 근처 시점 카메라 |
| `extra_cam` | OV9726 USB Camera | Body View, 로봇 몸체 또는 전체 작업 공간 시점 카메라 |

데이터셋에는 예를 들어 다음과 같은 feature 이름으로 이미지가 저장됩니다.
```text
observation.images.realsense
observation.images.laptop
observation.images.extra_cam
```
---
## 카메라 2개 사용: Top View + Robot View

이 설정은 다음 두 카메라를 사용합니다.

- `realsense`: RealSense D435, Top View
- `laptop`: OV9726 USB Camera, Robot View

```bash
python -m dual_arm.scripts.lerobot_record \
--robot.type=so100_follower \
--robot.port=/dev/ttyUSB0 \
--robot.cameras="{laptop: {type: opencv, index_or_path: /dev/video8, width: 640, height: 480, fps: 30}, realsense: {type: intelrealsense, serial_number_or_name: 'YOUR_CAMERA_SERIAL', width: 640, height: 480, fps: 30}}" \
--teleop.type=so100_leader \
--teleop.port=/dev/ttyUSB1 \
--dataset.root=./dual_arm/total_dataset/sample_data10 \
--dataset.repo_id=wt/run_010 \
--dataset.num_episodes=100 \
--dataset.single_task="Pick the cube" \
--dataset.push_to_hub=false \
  --dataset.fps=20 \
--display_data=true
```

---

## 카메라 3개 사용: Top View + Robot View + Body View

이 설정은 다음 세 카메라를 사용합니다.

- `realsense`: RealSense D435, Top View
- `laptop`: OV9726 USB Camera, Robot View
- `extra_cam`: OV9726 USB Camera, Body View

```bash
python -m dual_arm.scripts.lerobot_record \
--robot.type=so100_follower \
--robot.port=/dev/ttyUSB0 \
--robot.cameras="{laptop: {type: opencv, index_or_path: /dev/video8, width: 640, height: 480, fps: 30}, extra_cam: {type: opencv, index_or_path: /dev/video10, width: 640, height: 480, fps: 30}, realsense: {type: intelrealsense, serial_number_or_name: 'YOUR_CAMERA_SERIAL', width: 640, height: 480, fps: 30}}" \
--teleop.type=so100_leader \
--teleop.port=/dev/ttyUSB1 \
--dataset.root=./dual_arm/total_dataset_blue/sample_data10 \
--dataset.repo_id=wt/run_010 \
--dataset.num_episodes=100 \
--dataset.single_task="Pick the cube" \
--dataset.push_to_hub=false \
  --dataset.fps=20 \
--display_data=true
```

---

## 카메라 장치 번호 확인

USB 카메라는 재부팅하거나 다시 연결하면 `/dev/video8`, `/dev/video10` 같은 장치 번호가 바뀔 수 있습니다.

녹화 전에 아래 명령어로 카메라 장치 번호를 확인합니다.

```bash
v4l2-ctl --list-devices
```

또는:

```bash
ls /dev/video*
```

RealSense 카메라의 serial number는 다음 명령어로 확인할 수 있습니다.

```bash
rs-enumerate-devices
```

아래 자리표시자를 장치의 실제 일련번호로 교체합니다.

```text
YOUR_CAMERA_SERIAL
```

---

## 2. 모델 학습 (Model Training)

수집된 데이터를 사용하여 ACT 모델을 학습시킵니다. 이미지 변형(Augmentation) 옵션이 포함되어 있습니다.

```bash
python3 -m dual_arm.scripts.lerobot_train \
  --dataset.repo_id=total_dataset_red_merged \
  --dataset.root=dual_arm/total_dataset_red_merged \
  --policy.type=act \
  --policy.device=cuda \
  --batch_size=16 \
  --num_workers=8 \
  --optimizer.lr=5e-5 \
  --steps=10000 \
  --save_freq=5000 \
  --job_name=red_0518_chunk100 \
  --policy.chunk_size=100 \
  --policy.n_action_steps=100 \
  --dataset.image_transforms.enable=true
```

---

## 3. 추론 및 평가 (Inference & Evaluation)

학습된 모델 가중치를 사용하여 실시간으로 로봇을 제어합니다.

```bash
python -m dual_arm.scripts.lerobot_record \
  --robot.type=so100_follower \
  --robot.port=/dev/ttyUSB0 \
  --robot.cameras='{"laptop":{"type":"opencv","index_or_path":"/dev/video10","width":640,"height":480,"fps":30},"extra_cam":{"type":"opencv","index_or_path":"/dev/video8","width":640,"height":480,"fps":30},"realsense":{"type":"intelrealsense","serial_number_or_name":"YOUR_CAMERA_SERIAL","width":640,"height":480,"fps":30}}' \
  --policy.path=./outputs/triple_camera/chunk80/010000/pretrained_model \
  --dataset.single_task="Pick the cube" \
  --dataset.repo_id=local/eval_results_recorded \
  --policy.n_action_steps=80 \
  --dataset.push_to_hub=false \
  --dataset.fps=20
```

---
