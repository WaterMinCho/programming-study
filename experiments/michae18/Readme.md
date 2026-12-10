# michae18 SmallLSTM 모델 실습

학습자의 과거 풀이 이력과 현재 문제 정보를 이용해 다음 문제의 정답 확률을 예측하는 Knowledge Tracing 모델입니다.

- 담당: `michae18` / SmallLSTM
- 기존 작업 브랜치: `michae18-train-lstm`
- 기록된 작업 브랜치: `model/michae18-lstm-12-07` (현재 브랜치 및 커밋은 실행 환경에서 확인)
- 기존 PR: https://github.com/WaterMinCho/programming-study/pull/337
- 현재 단계: AI 개론에서 일반 LSTM·Residual·Early Fusion을 동일한 오답 가중치 3, 시드 42·43·44로 비교했습니다. 평균 ROC-AUC는 Residual(0.62568), 평균 Log Loss는 일반 LSTM(0.51763)이 가장 좋았습니다. 4.2~4.3절은 12월 8일 일반 LSTM 가중치 탐색, 4.6절은 최신 세 모델 비교입니다. 최종 Test 평가는 미실행입니다.

**2026-12-07 공통 코드 전환 안내:**

`train.py`는 세 모델이 같이 쓰는 [공통 코드](../common/README.md)로 자료 읽기, 학습, 채점을 합니다. 기본 자료는 12월 3일 묶음(`common-input-f8-ai-20261203`)이고, 학습 구간의 문제 번호를 30% 가립니다. 학습률, 오답 가중치, patience, 시드 같은 공통 조건은 `constants.py`가 공통 코드의 값을 가져오며, 바꿀 때는 `python -m experiments.michae18.train --seed 43`처럼 옵션으로 넘깁니다. `train.py`는 `constants.py`의 `Trainconfig` 값과 `Modelconfig.dropout`을 읽지 않고 실행 옵션을 씁니다. `test_model.py`가 부르는 `train_model`만 그 값을 씁니다. `input_check.py`와 `test_model.py`도 `constants.py`의 `DATASET_PATH`를 읽으므로 12월 3일 묶음을 읽고, 이 둘은 문제 번호를 가리지 않습니다. `DATASET_PATH`는 저장소 위치로 계산한 절대 경로가 됐습니다. `input_check.py`의 출력을 README에 붙일 때는 경로에서 계정 이름이 든 앞부분을 지웁니다. 학습 기록(history)의 `train_acc`·`val_acc`는 정답 확률 0.5를 기준으로 세고, 아래 옛 기록은 0.7을 기준으로 센 값이라 서로 비교하지 않습니다. 오답 분석은 전처럼 `prediction_threshold` 0.7을 씁니다. 5절과 6절의 과거 수치는 11월 30일 묶음이나 그 이전 자료로 낸 값입니다. 특히 5절의 12월 6일 v15와 12월 7일 AI 개론 v1은 모두 Dropout 0.3으로 학습했으며, 1.1절 표의 현재 학습 조건은 Dropout 0.2입니다. 11월 30일 묶음의 값을 다시 내려면 `--dataset`에 그 묶음의 `recorded` 경로를 주고 `--hide-rate 0`을 붙입니다.

## 1. 최신 실행 환경 및 데이터

### 1.1 Colab 실험 조건 (12월 8일 가중치 탐색 · 12월 10일 모델 비교)

| 항목 | 값 |
|---|---|
| Dataset | `common-input-f8-ai-20261203/recorded` |
| Features Version / Format | 8 / 1 |
| Track / Course | ai / intro |
| Train / Validation / Test | 3647 / 646 / 384 (Test 평가 미실행) |
| Validation 정답 / 오답 | 509 / 137 |
| Sequence Length / manifest history_limit | 32 / 128 |
| Embedding / Hidden | 16 / 16 |
| Learning Rate / Weight Decay | 0.001 / 0.001 |
| Dropout | 0.2 |
| Max Epoch / Patience | 500 / 50 |
| Hide Rate | 0.3 (학습 구간 문제 ID) |
| Seed | 42, 43, 44 |
| Wrong Weight | 12월 8일 일반 LSTM 탐색 1·2·3 / 최신 세 모델 비교 3 고정 |
| 공통 Accuracy Threshold | 0.5 |
| 기본 오답 분석 Threshold | 0.7 |
| Early Stopping | 비가중 Validation BCE |
| PyTorch / CUDA | 2.14.1+cu130 / 13.0 (이전 기록, 최신 노트북에는 버전 출력 없음) |
| GPU | 최신 비교 노트북 출력 Tesla T4 (CUDA) |
| Python / Commit SHA / manifest SHA | 최신 로그의 데이터 묶음 식별자 앞 12자리 ae1b8bef2916. 전체 SHA 및 Python·커밋 버전은 별도 확인 |

### 1.2 로컬 환경 (기존 기록)

Windows, Python 3.13.5, PyTorch 2.15.0, Intel Core i7-9750H, NVIDIA GeForce GTX 1650. 최신 Colab 실행 환경과 구분합니다.

### 1.3 프로젝트 구조

```text
model_study/
├── programming-study/
│   ├── experiments/
│   │   ├── common/
│   │   │   ├── conditions.py
│   │   │   ├── run.py
│   │   │   └── training.py
│   │   └── michae18/
│   │       ├── README.md
│   │       ├── colab_smallLSTM.ipynb
│   │       ├── SmallLSTM_model_comparison.ipynb
│   │       ├── constants.py
│   │       ├── input_check.py
│   │       ├── residual_model.py
│   │       ├── early_model.py
│   │       ├── model.py
│   │       ├── train.py
│   │       ├── error_analysis.py
│   │       ├── test_model.py
│   │       └──  test_data_model.py
│   ├── learning_server/score.py
│   └── .local/
│       ├── validation-results/
│       └── model-comparisons/
└── study-data/
    ├── common-input-f8-ai-20261203/recorded/
    ├── common-input-f8-ai-addition-20261130/recorded/
    └── common-input-f8-20261118/recorded/
```

`constants.py`는 `COMMON = Conditions()`의 `dataset`, `seed`, `track`, `length` 등을 가져옵니다. `DATASET_PATH = COMMON.dataset`은 저장소 위치를 기준으로 계산한 절대 경로입니다. 상대 경로 예시는 `../study-data/common-input-f8-ai-20261203/recorded`입니다. 실제 manifest 및 SHA는 실행 환경에서 확인합니다.

## 2. 실행 방법 및 모델 구조

```bash
python -c "from pathlib import Path; from experiments.michae18.constants import DATASET_PATH; p=Path(DATASET_PATH).resolve(); print(p); print(p.is_dir()); print((p/'manifest.json').is_file()); print((p/'baseline.json').is_file())"
```

### 2.1 실행 명령

Python 3.10 이상 및 PyTorch, NumPy, Matplotlib가 필요합니다. 프로젝트의 공통 모듈 의존성도 설치해야 합니다. 실제 사용 Python/PyTorch 버전은 실행 로그로 기록합니다.

```bash
python -m experiments.michae18.input_check
python -m experiments.michae18.test_data_model
python -m experiments.michae18.train
```

`input_check`는 Test의 입력 구조도 확인하지만 학습이나 최종 채점에는 사용하지 않습니다. `train.py`는 Train/Validation만 사용합니다. `test_model.py`는 실제 학습 확인용입니다.

검증 결과는 `.local/validation-results/<날짜>/<모델명-날짜-v번호>/predictions.csv` 및 `score.json`에 저장됩니다. [공통 검증 채점기 사용법](../../docs/LEARNING_STARTER.md#공통-검증-채점기)을 참고합니다.

SmallLSTM은 과거 문제 임베딩, 개념, 정오답을 LSTM에 입력하고 마지막 유효 hidden state와 현재 문제 임베딩 및 개념을 결합합니다. Dropout과 Linear를 거쳐 logit을 반환하며, 예측 시 sigmoid를 적용합니다. 빈 이력과 패딩 처리의 기존 검증 기록은 6절에 보존합니다.

최신 `train.py`의 `main()`은 공통 `run()`을 호출하며, `build()`와 `to_inputs()`를 전달합니다. 학습은 공통 `fit()`을 이용합니다. `train_model()`은 별도 테스트용 진입점이며 최신 Colab 비교에서는 직접 호출하지 않습니다.

### 2.2 세 모델의 비교 실행 경로

첨부한 `SmallLSTM_model_comparison.ipynb`는 세 클래스를 셀에서 직접 정의합니다. 일반 LSTM은 `SmallLSTM`, Residual은 `ResidualSmallLSTM(use_residual=True)`, Early Fusion은 `EarlySmallLSTM(use_early_fusion=True)`를 생성합니다. 세 경우 모두 노트북의 `build`와 프로젝트의 `to_inputs`를 공통 `run("small-lstm", build, to_inputs, conditions)`에 전달합니다. 프로젝트의 모델 파일을 바꾼 경우 비교 셀의 정의에도 같은 변경을 반영해야 합니다.

## 3. Google Colab 실행

자료의 클라우드 사용 허용 여부를 먼저 확인하고, 허용된 경우에만 비공개 Drive에 프로젝트와 자료를 위와 동일한 형제 폴더 구조로 배치합니다. 런타임 유형에서 GPU를 선택합니다.

```python
from google.colab import drive
drive.mount('/content/drive')
from pathlib import Path
import os, sys, subprocess, json, re
from datetime import datetime, timezone
from itertools import product
from dataclasses import asdict
import pandas as pd
import torch
project = Path('/content/drive/MyDrive/로키_스터디/model_study/programming-study')
assert (project / 'experiments/michae18/train.py').is_file(), 'project 경로를 수정하세요.'
os.chdir(project)
if str(project) not in sys.path:
    sys.path.insert(0, str(project))
print('GPU:', torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU')
```

Drive 연결 → 세 모델 클래스 정의 → 학습 → 모델별 점수·예측 비교 → 학습 곡선·기본 오답 기준 집계 순서로 실행합니다. 학습 셀의 실제 설정은 다음과 같습니다.

```python
seeds = [42, 43, 44]
weights = [3]
models = ["Lstm", "Residual", "Early Fusion"]
```

3개 시드 × 1개 가중치 × 3개 모델로 총 9회입니다. 각 실행에서 모델을 학습 전에 복제하고 같은 Validation 입력의 비가중 BCE를 계산해 `epoch0_loss`로 기록합니다. 학습된 체크포인트 중 검증 손실이 가장 낮은 epoch와 초기 모델의 차이는 4.6절에 정리했습니다.

### 3.1 결과 저장 및 재사용

공통 채점 결과는 `.local/validation-results/<날짜>/<모델 버전>/`의 `score.json`, `predictions.csv`에 저장됩니다. 이번 실행의 비교 폴더는 `.local/model-comparisons/20261209T201641116101Z/`입니다.

| 비교 폴더 파일 | 내용 |
|---|---|
| `manifest.csv` | 모델명·시드·가중치, 공통 결과 폴더, 최적 epoch, epoch 0 손실과 평가 지표 |
| `{model}_{seed}_{weight}_history.csv` | 모델별 epoch 학습·검증 기록 |
| `{slug}_seed{seed}_weight{weight}_predictions.csv` | 모델별 이벤트 ID, 실제 정답, 정답 확률. slug는 lstm, residual, early_fusion |
| `paired_predictions_{seed}_{weight}.csv` | 동일 이벤트의 세 모델 예측 확률과 세 쌍의 확률 차이 |
| `paired_metric_differences.csv` | 동일 조건의 Residual − Lstm, Early Fusion − Lstm, Early Fusion − Residual 지표 차이 |
| `thresholds.csv` | 선택적 후처리 셀의 출력 파일. 이번 비교에는 공통 채점 로그의 기본 기준(0.70) 집계만 인용 |

공통 채점기에 전달하는 이름은 모두 `small-lstm`이므로 모델과 버전은 manifest의 실행 폴더로 연결합니다. 예측 비교 셀은 이벤트 ID의 일대일 대응과 실제 정답 일치를 확인합니다. 이전 단일 모델 노트북의 `history.json`과 이번 비교 노트북의 모델별 history CSV는 저장 위치와 형식이 다릅니다.

### 3.2 재현성 확인

```bash
git branch --show-current
git rev-parse HEAD
git status --short
python -m experiments.michae18.train --help
```

실행 당시 커밋, 데이터 manifest SHA, GPU, Python/PyTorch 버전 및 실제 CLI 조건을 기록합니다. 저장 결과 분석만 수행할 때는 GPU가 필요하지 않습니다.

## 4. 하이퍼파라미터 탐색 및 최신 결과

### 4.1 일반 LSTM 가중치 탐색 (2026-12-08)

| 변수 | 비교 값 |
|---|---|
| Seed | 42, 43, 44 |
| Wrong Weight | 1, 2, 3 |

학습 9회, Threshold 적용 후보 144개(9 × 16), Seed 평균 후보 48개(3 × 16)입니다. 별도로 진행한 최신 세 모델 비교는 가중치 3에서 9회이며, 실제 라벨 기준의 0.70 탐지 결과는 4.6절에 기록했습니다. 나머지 학습 조건은 1절의 설정을 사용합니다.

### 4.2 일반 LSTM 가중치 탐색의 공통 Score 결과

표 4.2는 12월 3일 묶음(`common-input-f8-ai-20261203`)에 대해 시드 42·43·44와 오답 가중치 1·2·3을 조합한 9회의 공통 Validation 채점 결과입니다. 표 4.3은 표 4.2의 표시값을 가중치별로 평균낸 결과입니다.

현재 문서의 조건으로 한 조합을 실행하는 예시는 다음과 같습니다. 저장소 루트에서 실행하며, 나머지 조합은 `--seed`와 `--wrong-weight`를 바꿉니다.

```bash
python -m experiments.michae18.train --dataset ../study-data/common-input-f8-ai-20261203/recorded --seed 42 --wrong-weight 3 --hide-rate 0.3
```

2026-12-08 Colab에서 colab_smallLSTM.ipynb의 학습 셀을 실행했습니다. experiments.michae18.train에서 build, to_inputs를 가져오고 
공통 run("small-lstm", build, to_inputs, conditions)을 호출했습니다. 명시적으로 바꾼 옵션은 --seed(42, 43, 44)와 --wrong-weight(1, 2, 3)입니다. 
실행 로그에 기록된 조건은 데이터 common-input-f8-ai-20261203, track=ai, course=intro, hide_rate=0.3, dropout=0.2이며, 
학습 3,647행과 검증 646행을 사용했습니다. 아래 점수는 각 호출이 반환한 run_dir의 score.json에서 읽었습니다.

| Seed | Weight | Accuracy ↑ | Log Loss ↓ | ROC-AUC ↑ | Brier ↓ |
|---:|---:|---:|---:|---:|---:|
| 42 | 1 | 0.78793 | 0.52227 | 0.53420 | 0.16970 |
| 42 | 2 | 0.78793 | 0.52261 | 0.54078 | 0.16986 |
| 42 | 3 | 0.78793 | 0.52428 | 0.56812 | 0.17068 |
| 43 | 1 | 0.78793 | 0.51904 | 0.54359 | 0.16839 |
| 43 | 2 | 0.78793 | 0.51815 | 0.55362 | 0.16805 |
| 43 | 3 | 0.78483 | 0.50808 | 0.66061 | 0.16479 |
| 44 | 1 | 0.78638 | 0.52132 | 0.53555 | 0.16936 |
| 44 | 2 | 0.78793 | 0.52085 | 0.54620 | 0.16915 |
| 44 | 3 | 0.78793 | 0.52099 | 0.56582 | 0.16926 |

### 4.3 가중치별 평균 성능

| Weight | Accuracy ↑ | Log Loss ↓ | ROC-AUC ↑ | Brier ↓ |
|---:|---:|---:|---:|---:|
| 1 | 0.78741 | 0.52088 | 0.53778 | 0.16915 |
| 2 | 0.78793 | 0.52054 | 0.54687 | 0.16902 |
| 3 | 0.78690 | 0.51778 | **0.59818** | 0.16824 |

위 값은 공유된 공통 Score 표의 표시값을 이용한 산술평균으로, 원본 JSON 정밀도와 소폭 다를 수 있습니다.

- Majority Accuracy는 509/646 = 78.79%입니다. 대부분의 모델이 이 값과 유사하므로 Accuracy만으로 오답 검출 능력을 판단하지 않습니다.
- 세 Seed 모두 Weight 3에서 ROC-AUC가 가장 높습니다. 단일 최고 ROC-AUC는 **`0.66061`(시드 43, 가중치 3)**입니다.
- Weight 3은 평균 Log Loss와 Brier도 가장 낮지만, 실제 오답 검출에 최적인 Threshold는 별도 평가가 필요합니다.
- 이전 탐색 결과와 학습 파이프라인 및 실행 조건이 다를 수 있으므로 개선 원인을 특정 변수에 귀속하지 않습니다.
- 최신 기준선 및 처음 보는 문제에 대한 성능은 원본 Score를 확인한 후 추가합니다.


### 4.4 이전 실험의 Threshold 선정 방법

`predictions.csv`의 event_id를 실제 Validation 라벨과 일대일로 연결합니다. 정답 확률이 Threshold 미만이면 오답, 이상이면 정답으로 분류합니다. 실제 라벨이 없으면 예측 건수만 확인할 수 있으며 검출 성능은 계산할 수 없습니다.

- Balanced Accuracy = (오답 Recall + 정답 Recall) / 2
- Wrong Recall = 검출한 오답 / 실제 오답
- Wrong Precision = 검출한 오답 / 오답 예측 건수
- Wrong F1 = Precision과 Recall의 조화평균 (분모가 0이면 0으로 처리)

단일 후보는 Balanced Accuracy 내림차순, Wrong F1 내림차순, ROC-AUC 내림차순, Log Loss 오름차순으로 선정합니다. 공통 후보는 Weight와 Threshold별 세 Seed 평균 Balanced Accuracy를 우선하고, 동점이면 평균 Wrong F1, Balanced Accuracy 표준편차(작을수록 우선), 평균 ROC-AUC, 평균 Log Loss 순으로 비교합니다.

이번 세 모델 비교에서는 정확도 기준 0.50과 오답 분석 기준 0.70을 고정했습니다. 이전 결과는 부록 A에 보존합니다. 동일 Validation에서 선택한 결과에는 선택 편향이 있으므로 최종 설정을 고정한 뒤 Test에서 검증합니다.

### 4.5 추가 실험 계획

| 변수 | 후보 (미실행) |
|---|---|
| Wrong Weight | 1~3 외 후보, 기존 제안 7 포함 검토 |
| Patience | 50, 70, 100 |
| Dropout | 0.2, 0.3, 0.4, 0.5 |

변수별 영향을 분리하여 비교합니다. 가중 Validation BCE를 별도로 실험할 경우 Train 가중치를 재사용하지 않고 Validation 라벨로 가중치를 생성하며, 기존 비가중 BCE 및 Early Stopping 기준과 구분합니다.

---

### 4.6 일반 LSTM · Residual · Early Fusion 비교 (2026-12-10)

#### 실험 목적 및 설정

같은 AI 개론 Validation 646건(정답 509건, 오답 137건)에서 과거 정답률을 결합하는 위치에 따라 예측이 어떻게 달라지는지 비교했습니다. 정확도는 기존 기준 0.50, 오답 경고는 기존 기준 0.70으로 집계했습니다. 오답 가중치는 3으로 고정하고 시드 42·43·44에서 세 모델을 각각 학습했습니다.

| 모델 | 정답 확률을 계산하는 방식 |
|---|---|
| 일반 LSTM | 과거 풀이를 요약한 LSTM 상태와 현재 문제의 임베딩·개념을 FC에 입력합니다. |
| Residual | 최근 최대 32개 풀이에서 정답률을 `(정답 수 + 1) / (풀이 수 + 2)`로 평활화합니다. 기준 logit에 FC 출력의 0.1배를 더하고, 빈 이력에는 학습 가능한 기준 logit을 사용합니다. |
| Early Fusion | 각 과거 문제를 풀기 직전까지의 정답률을 해당 시점의 LSTM 입력에 한 차원 추가합니다. |

#### 시드별 Validation 성능

Δ Loss는 선택된 epoch의 Log Loss에서 학습 전(epoch 0) 손실을 뺀 값입니다. 음수면 초기 예측보다 개선됐습니다. 아래 차이는 반올림 전 계산해 제공된 값을 사용했습니다.

| 시드 | 모델 | 최적 epoch | Epoch 0 Loss | ROC-AUC ↑ | 정확도 ↑ | Log Loss ↓ | Brier ↓ | Δ Loss |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 42 | 일반 LSTM | 79 | 0.75114 | 0.56641 | 0.78793 | 0.52418 | 0.17064 | -0.22697 |
| 42 | Residual | 1 | 0.51887 | 0.61799 | 0.76935 | 0.51893 | 0.17126 | +0.00006 |
| 42 | Early Fusion | 72 | 0.71330 | 0.57714 | 0.78793 | 0.52211 | 0.16989 | -0.19119 |
| 43 | 일반 LSTM | 140 | 0.66092 | 0.66106 | 0.78483 | 0.50771 | 0.16463 | -0.15321 |
| 43 | Residual | 1 | 0.51889 | 0.61818 | 0.74613 | 0.51894 | 0.17127 | +0.00005 |
| 43 | Early Fusion | 116 | 0.67919 | 0.61062 | 0.78793 | 0.52043 | 0.16955 | -0.15876 |
| 44 | 일반 LSTM | 75 | 0.74794 | 0.56630 | 0.78793 | 0.52102 | 0.16926 | -0.22692 |
| 44 | Residual | 1 | 0.51886 | 0.64088 | 0.72910 | 0.51893 | 0.17126 | +0.00007 |
| 44 | Early Fusion | 67 | 0.68887 | 0.57983 | 0.78793 | 0.52087 | 0.16923 | -0.16799 |

#### 세 시드 평균 및 비교

| 모델 | ROC-AUC ↑ | 정확도 ↑ | Log Loss ↓ | Brier ↓ |
|---|---:|---:|---:|---:|
| 일반 LSTM | 0.59792 ± 0.05468 | 0.78689 ± 0.00179 | **0.51763 ± 0.00874** | **0.16818 ± 0.00315** |
| Residual | **0.62568 ± 0.01316** | 0.74819 ± 0.02020 | 0.51893 ± 0.00000 | 0.17126 ± 0.00000 |
| Early Fusion | 0.58920 ± 0.01860 | **0.78793 ± 0.00000** | 0.52114 ± 0.00087 | 0.16956 ± 0.00033 |

값은 시드 간 평균 ± 표준편차이며 소수점 다섯 자리로 표시했습니다. Residual의 평균 ROC-AUC는 일반 LSTM보다 0.02776 높았고, 세 시드 모두 Early Fusion보다 높았습니다. 시드 43에서는 일반 LSTM이 AUC 0.66106, Log Loss 0.50771로 세 모델 중 가장 좋았습니다. Early Fusion의 정확도는 세 시드 모두 전체 정답 비율(509/646)과 같았습니다. 실제 오답을 얼마나 찾아냈는지는 기본 기준 0.70의 탐지 건수와 오경보 건수를 함께 확인합니다.

Residual의 최적 epoch는 세 번 모두 1이었고, 선택된 손실은 초기 손실보다 0.00005~0.00007 높았습니다. 이번 구현은 FC 가중치를 표준편차 0.001의 정규분포로 초기화해 epoch 0에도 작은 보정값이 들어갑니다. 높은 평균 AUC와 학습을 통한 개선을 구분하려면 epoch 0의 AUC도 같은 샘플에서 비교해야 합니다.

#### 전체 검증 데이터의 평균 예측 확률

시드 42, 오답 가중치 3에서 동일한 검증 풀이 646건을 기준으로 집계했습니다.

| 모델 | 실제 정답률 | 평균 예측 확률 |
|---|---:|---:|
| 일반 LSTM | 0.7879 | 0.7489 |
| Residual | 0.7879 | 0.7236 |
| Early Fusion | 0.7879 | 0.7537 |

#### 학생별 모델 비교 (시드 42, 오답 가중치 3)

동일한 Validation 646건을 학생 5명으로 나누고, 학생 한 명의 풀이 안에서 모델별 ROC-AUC를 계산했습니다. 아래 A~E는 이 표에서만 사용하는 임의 표기입니다. 값이 높을수록 그 학생이 맞힌 문제에 틀린 문제보다 높은 정답 확률을 부여하는 경향이 큽니다.

| 학생 | 일반 LSTM | Residual | Early Fusion |
|---|---:|---:|---:|
| A | 0.5322 | **0.7331** | 0.5366 |
| B | **0.5250** | 0.4750 | 0.4750 |
| C | 0.4992 | 0.5123 | **0.5189** |
| D | **0.5437** | 0.5380 | 0.5425 |
| E | 0.5000 | 0.4524 | **0.5476** |

같은 시드의 전체 ROC-AUC는 Residual이 0.6180으로 가장 높았고, 학생별로는 Residual이 1명, 일반 LSTM과 Early Fusion이 각각 2명에서 가장 높았습니다. 특히 A에서는 Residual의 AUC가 일반 LSTM보다 0.2009 높았지만, E에서는 Early Fusion이 Residual보다 0.0952 높았습니다. 학생별 표는 시드 42 한 번의 결과이며, 위의 세 시드 평균과 구분합니다.

#### 공통 채점 출력의 오답 탐지 결과 (Threshold 0.70)

각 칸은 실제 오답 137건 중 탐지한 건수 / 실제 정답 509건 중 잘못 경고한 건수입니다. 버전은 일반 LSTM, Residual, Early Fusion 순서입니다.

| 시드 | 실행 버전 | 일반 LSTM | Residual | Early Fusion |
|---:|---|---:|---:|---:|
| 42 | v88 / v89 / v90 | 21 / 73 | 67 / 160 | 22 / 75 |
| 43 | v91 / v92 / v93 | 54 / 123 | 67 / 160 | 44 / 110 |
| 44 | v94 / v95 / v96 | 21 / 84 | 67 / 160 | 21 / 84 |

세 시드에서 Residual은 오답 67건(48.9%)을 탐지했고 정답 160건에 경고했습니다. 시드 43에서 일반 LSTM과 비교하면 오답 13건을 더 탐지하면서 오경보가 37건 늘었습니다. 이 집계는 공통 채점 로그에 출력된 값입니다. 최적 임계값은 이번 비교에서 선정하지 않았습니다.

## 5. 추가 자료 실험 기록 (2026-12-06~07)

아래는 11월 30일 추가 자료의 실험 기록입니다. 초기 자료 실험은 6절에 보존합니다.
`constants.py`의 dropout 기본값을 0.3에서 0.2로 변경했습니다. 12월 6일 v15와 12월 7일 AI 개론 v1의 수치는 Dropout 0.3으로 학습한 결과입니다.

### 5.1 추가 데이터 및 실험 조건

- 데이터 경로: `../study-data/common-input-f8-ai-addition-20261130/recorded`
- Track: `ai`, 과거 이력 길이: 32, Seed: 42
- 추가 자료는 연구 활용에 동의한 참여자의 실제 첫 풀이 기록입니다.
- 기존 자료와 문항 번호표가 다를 수 있으므로 추가 자료에 포함된 `vocabulary.json`을 사용합니다.

| 구간 | AI 개론(intro) | AI 응용(app) | 전체 |
|---|---:|---:|---:|
| Train | 2,076 | 4 | 2,080 |
| Validation | 115 | 6 | 121 |
| Test | 177 | 54 | 231 |

전체 데이터 실험에서 Train 정답 1,823건(87.64%), 오답 257건(12.36%), Validation 정답 83건(68.60%), 오답 38건(31.40%)을 확인했습니다. 정답으로만 예측해도 Validation Accuracy가 약 68.60%가 되므로 정확도만으로 모델을 판단하기 어렵습니다. 이 수치는 개론 필터링 전 결과이며, 개론 전용 정오답 분포는 아래 v15 실험에서 확인했습니다.

AI 응용 비율이 Train 0.19%, Validation 4.96%, Test 23.38%로 서로 달라 과목별 분포 차이의 영향을 확인하기 위해 개론 전용 실험을 추가했습니다. 데이터 불균형이나 과목별 분포 차이가 과적합의 직접적인 원인인지는 아직 확인하지 못했습니다.

### 5.2 파일별 추가 및 수정 사항

| 파일 | 변경 내용 |
|---|---|
| `constants.py` | 추가 자료 경로, Dropout 0.3, Patience 50, 오답 가중치 3.0 설정 |
| `input_check.py` | `batch()` 실행 전 `course == "intro"` 필터링 |
| `model.py` | `Modelconfig`의 임베딩·은닉 차원 및 Dropout 적용, 기존 생성자 호출 방식 유지 |
| `train.py` | 정오답 분포 출력, 오답 가중치 적용, 가중/비가중 손실 기록, 그래프 출력, FP 분석 및 개론 채점 요청 |
| `error_analysis.py` | 오답 탐지율 및 FP 인덱스 추출, 과거 공통 개념 정답률 비교 |
| `test_model.py` | 실제 Train/Validation을 이용한 학습 함수 실행 및 최적 Epoch 출력 |
| `test_data_model.py` | 빈 이력·패딩·출력 범위 테스트 유지 |
| `learning_server/score.py` | 과목별 채점 지원 구현 확인(제공된 충돌 해결본 기준) |

### 5.3 현재 하이퍼파라미터 및 모델 구조

| 항목 | 초기 실험 | 12월 6일 v15 | 12월 7일 v1 |
|---|---:|---:|---:|
| Embedding Dimension | 16 | 16 | 16 |
| Hidden Size | 16 | 16 | 16 |
| Dropout | 0.2 | 0.3 | 0.3 |
| Learning Rate | — | 0.001 | 0.001 |
| Weight Decay | 0.001 | 0.001 | 0.001 |
| Max Epoch | 500 | 500 | 500 |
| Patience | 20 | 100 | 50 |
| Prediction Threshold | — | 0.5 | 0.7 |
| Wrong Weight | 미적용 | 3.0 | 3.0 |

개론 필터링 이후 확인한 Train 입력 구조:

```text
questions: (2076, 32)
concepts: (2076, 32, 280)
results: (2076, 32)
lengths: (2076,)
query_question: (2076,)
query_concepts: (2076, 280)
targets: (2076,)
questions vocabulary: 414
concepts vocabulary: 280
```

12월 7일 실행 로그에서 확인한 모델 구조:

```text
Embedding(414, 16, padding_idx=0)
LSTM(297, 16, batch_first=True)
Dropout(p=0.3)
Linear(in_features=312, out_features=1, bias=True)
```

학습 가능 파라미터 수: 27,097개(Embedding 6,624 + LSTM 20,160 + Linear 313). Dropout은 학습 파라미터가 없습니다. Vocabulary는 전체 추가 자료의 번호표를 유지합니다.

### 5.4 클래스 불균형 완화: 오답 가중치

정답(1)에 비해 오답(0)이 적어 오답을 잘못 예측할 때 더 큰 손실이 반영되도록 수정했습니다.

```python
num_correct = (train_targets == 1).sum().item()
num_wrong = (train_targets == 0).sum().item()
wrong_weight = config.wrong_weight
sample_weights = torch.where(train_targets == 0, wrong_weight, 1.0)
train_criterion = nn.BCEWithLogitsLoss(weight=sample_weights)
criterion = nn.BCEWithLogitsLoss()
```

초기 전체 자료에서는 `num_correct / num_wrong`으로 약 7.0934를 계산했습니다. 이후 1, 2, 3, 4, 5, 7.0934를 비교했으며 현재 설정은 3.0입니다. `pos_weight`는 정답(1)에 적용되므로 여기서는 행별 `weight`를 사용합니다.

- `weighted_train_loss`: 오답 가중치를 적용한 학습 목적 함수의 평가 모드 측정값
- `train_loss`: 가중치를 적용하지 않은 Train BCE
- `val_loss`: 가중치를 적용하지 않은 Validation BCE, Early Stopping 기준

매 Epoch마다 세 손실 및 Train/Validation Accuracy를 기록하고 Matplotlib으로 시각화합니다. 과적합 판단에는 동일한 비가중 손실인 `train_loss`와 `val_loss`를 비교합니다. 가중 손실은 척도가 다릅니다. 최저 Validation Loss의 모델 가중치를 복원한 뒤 예측합니다.

#### 전체 자료에서 확인한 가중치 비교(개론 필터링 이전)

| 오답 가중치 | Log Loss ↓ | Brier ↓ | ROC-AUC ↑ | Accuracy ↑ | 오답 탐지율 ↑ |
|---:|---:|---:|---:|---:|---:|
| 1 | 0.6210 | 0.2150 | 0.5518 | 0.6860 | 0% |
| 2 | 0.5908 | 0.2018 | 0.6669 | 0.6860 | 0% |
| 3 | 0.5764 | 0.1951 | 0.7110 | 0.6694 | 0% |
| 4 | 0.5961 | 0.2040 | 0.6695 | 0.6777 | 7.89% |
| 5 | 0.6107 | 0.2120 | 0.6517 | 0.6529 | 55.26% |
| 7.0934 | 0.6524 | 0.2303 | 0.6628 | 0.5950 | 60.53% |

위 표는 이전에 공유한 전체 Validation 121건 실험 기록입니다(Seed 42, Patience 100, Threshold 0.5). 초기 Patience 20 실험에서는 가중치 7.0934의 Best Epoch가 1이었으나 이후 설정에서는 달라졌습니다. 가중치 3은 확률 예측 지표가 가장 좋았지만 실제 오답을 탐지하지 못했습니다. 가중치 5는 실제 오답 38건 중 21건을 탐지했습니다. 개론 전용 성능은 아래 v15 실험 결과를 참고합니다.

### 5.5 오답 및 FP 사례 분석

`error_analysis.py`를 추가하여 실제 정오답과 모델의 예측을 비교합니다. 정답을 양성 클래스(1)로 정의합니다.

| 구분 | 실제 | 모델 예측 |
|---|---|---|
| TN | 오답 | 오답 |
| FP | 오답 | 정답 |
| FN | 정답 | 오답 |
| TP | 정답 | 정답 |

`analyze_wrong_predictions()`는 TN, FP 및 오답 탐지율 `TN / (TN + FP)`을 출력하고 FP 인덱스를 반환합니다.

`calculate_concept_accuracy()`는 패딩을 제외한 과거 풀이 중 현재 문제와 하나 이상의 개념이 겹치는 문제를 찾고, 해당 문제들의 정답률을 계산합니다. 여러 개념이 겹쳐도 과거 문제 한 건을 한 번만 계산합니다.

`analyze_fp_case()`는 FP를 모델의 정답 확률이 높은 순으로 정렬하고 비교 가능한 과거 이력이 있는 첫 번째 사례를 출력·반환합니다. FP가 없거나 비교 가능한 이력이 없으면 `None`을 반환합니다. 현재는 전체 FP 분석이 아닌 단일 사례 분석이며, 이 단순 정답률은 공식 `past-concept-ratio-v1`과 동일한 계산이라고 볼 수 없습니다.


### 5.6 실행 방법 및 현재 상태

프로젝트 루트에서 실행합니다.

```bash
python -m experiments.michae18.input_check
python -m experiments.michae18.test_data_model
python -m experiments.michae18.train
```

개론 전용 채점이 가능한 공통 채점기를 사용하여 마지막 명령을 실행합니다. `test_model.py`는 별도의 실제 학습 확인용이며 최종 Test 평가를 수행하지 않습니다.

현재 확인된 사항은 개론 Train 2,076건 입력 구조와 코드상 필터링·가중 손실·FP 분석 구현입니다. 개론 전용 채점 성공 및 성능은 v15와 12월 7일 v1 로그로 확인했습니다. 최신 단위 테스트 통과 여부는 미확인입니다. Validation 표본과 참여자 수가 적고 동일 검증 구간을 반복 사용했으므로 현재 가중치 비교 결과를 일반화 성능의 확정적 근거로 사용하지 않습니다.


### 5.7 AI 개론 전용 실험 결과 (2026-12-07, v1)

#### 실험 목적 및 설정

과목별 데이터 분포 차이의 영향을 확인하기 위해 `course == "intro"`인 대상 행만 학습 및 검증에 사용했습니다. 기존 전체 Vocabulary와 과거 이력 구성은 유지했습니다. 이전 개론 v15 대비 Patience를 100에서 50으로, Prediction Threshold를 0.5에서 0.7로 변경했습니다. 나머지 기록된 설정은 유지했습니다.

| 항목 | 값 |
|---|---|
| 모델 버전 | `small-lstm-2026-12-07-v1` |
| 데이터 묶음 | `2feba60c601c` (SHA 접두어), features version 8 |
| PyTorch / 장치 | 2.15.0+cpu / CPU |
| Seed / Sequence Length | 42 / 32 |
| Embedding / Hidden | 16 / 16 |
| Dropout / Weight Decay | 0.3 / 0.001 |
| Adam Learning Rate | 0.001 |
| Max Epoch / Patience | 500 / 50 |
| 오답 가중치 / Threshold | 3.0 / 0.7 |

#### 정오답 분포

| 구간 | 전체 | 정답 | 오답 | 정답률 | 오답률 |
|---|---:|---:|---:|---:|---:|
| Train | 2,076 | 1,820 | 256 | 87.6686% | 12.3314% |
| Validation | 115 | 81 | 34 | 70.4348% | 29.5652% |

정오답 비율 기반 가중치는 1820 / 256 = 7.109375이지만 이번 실험은 통제변인 유지를 위해 3.0을 사용했습니다. 개론만 선택해도 클래스 불균형은 남아 있습니다.

#### 학습 결과 및 과적합 분석

| 로그 epoch (0부터 시작) | Train Loss | Validation Loss | Train Accuracy | Validation Accuracy |
|---:|---:|---:|---:|---:|
| 0 | 0.6637 | 0.6769 | 0.1233 | 0.2957 |
| 50 | 0.5216 | 0.6108 | 0.1301 | 0.3043 |
| 100 | 0.4362 | 0.5835 | 0.6541 | 0.5652 |
| 150 | 0.4035 | 0.5831 | 0.6840 | 0.5565 |


- Best Epoch: 126 (1부터 시작), Best Validation Loss: 0.5785456299781799
- Early Stopping: 176 Epoch
- 마지막 Epoch: Train Loss 0.3850, Weighted Train Loss 0.6380, Validation Loss 0.5842, Train Accuracy 0.6768, Validation Accuracy 0.5826
- 최종 채점은 126 Epoch의 복원된 최적 가중치를 사용했습니다. 마지막 Epoch의 지표와 구분합니다.

최적 Validation Loss 0.5785에서 종료 시 0.5842로 약 0.98% 증가했습니다. 이전 v15의 약 19.1% 증가보다 종료 시점의 손실 악화 폭이 작지만, Train/Validation Loss 차이가 남아 있고 학습 종료 이후 더 낮은 Validation Loss에 도달할 수 있었는지는 확인하지 못했습니다. 과적합이 해결되었다고 단정할 수 없습니다. Threshold 변경은 비가중 BCE 및 Early Stopping 기준 자체를 바꾸지 않습니다.

Optimizer 첫 업데이트의 최대/평균 가중치 변화는 0.0010000002 / 0.0009998807입니다. Train/Eval logit 차이의 최대/평균은 0.5162184 / 0.1356336입니다. Dropout 동작과 일치합니다. 

#### Validation 성능 및 기준선 비교
115행, 오답 34행, 가명 3개 미만, 끼운 변형 4행
| 모델 | Log Loss ↓ | Brier ↓ | ROC-AUC ↑ | Accuracy ↑ |
|---|---:|---:|---:|---:|
| small-lstm-2026-12-07-v1 | 0.5785 ± 0.0359 / - | 0.1963 ± 0.0164 / - | 0.6520 ± 0.0535 / - | 0.7043 ± 0.0426 / - |
| majority | - | 0.2957 ± 0.0427 / - | - | 0.7043 ± 0.0426 / - |
| overall-mean | 0.7115 ± 0.0838 / - | 0.2379 ± 0.0322 / - | 0.5000 ± 0.0592 / - | 0.7043 ± 0.0426 / - |
| per-question | 0.7378 ± 0.0944 / - | 0.2393 ± 0.0326 / - | 0.5724 ± 0.0573 / - | 0.7043 ± 0.0426 / - |
| per-concept | 0.7971 ± 0.1063 / - | 0.2466 ± 0.0340 / - | 0.5508 ± 0.0581 / - | 0.7043 ± 0.0426 / - |
| per-participant | - | - | - | - |
| past-concept-ratio-v1 | 0.6545 ± 0.0260 / - | 0.2314 ± 0.0118 / - | 0.5833 ± 0.0569 / - | 0.6957 ± 0.0429 / - |

- SmallLSTM은 Log Loss 0.5785, Brier Score 0.1963, ROC-AUC 0.6520, Accuracy 0.7043을 기록했습니다.

- 비교 가능한 모든 기준선보다 Log Loss, Brier Score, ROC-AUC에서 우수한 성능을 보였습니다.

- 공통 채점 Accuracy(Threshold 0.5)는 majority와 동일한 70.43%입니다. 별도 Threshold 0.7 오답 분석에서는 Recall 61.76%, Accuracy 61.74%를 기록했습니다.

- 이전 실험(v15) 대비 Accuracy는 0.87%p 증가했으나, Log Loss와 Brier Score는 증가하고 ROC-AUC는 0.0555 감소했습니다.

- 검증 데이터의 표본 및 참여자 수가 제한적이므로, 여러 Seed와 하이퍼파라미터를 활용한 반복 실험이 필요합니다.

#### 처음 보는 문제 (기존 Vocabulary 기준)

37개: 51행, 오답 21행, 가명 3개 미만, 끼운 변형 1행

| 모델 | Log Loss ↓ | Brier ↓ | ROC-AUC ↑ | Accuracy ↑ |
|---|---:|---:|---:|---:|
| small-lstm-2026-12-07-v1 | 0.6633 ± 0.0424 / - | 0.2357 ± 0.0201 / - | 0.6151 ± 0.0792 / - | 0.5882 ± 0.0689 / - |
| majority | - | 0.4118 ± 0.0696 / - | - | 0.5882 ± 0.0689 / - |
| overall-mean | 0.9392 ± 0.1365 / - | 0.3254 ± 0.0524 / - | 0.5000 ± 0.0829 / - | 0.5882 ± 0.0689 / - |
| per-question | 0.9375 ± 0.1350 / - | 0.3243 ± 0.0515 / - | 0.5000 ± 0.0829 / - | 0.5882 ± 0.0689 / - |
| per-concept | 1.0406 ± 0.1629 / - | 0.3382 ± 0.0549 / - | 0.5040 ± 0.0829 / - | 0.5882 ± 0.0689 / - |
| per-participant | - | - | - | - |
| past-concept-ratio-v1 | 0.6690 ± 0.0469 / - | 0.2363 ± 0.0210 / - | 0.6246 ± 0.0786 / - | 0.6275 ± 0.0677 / - |

- SmallLSTM은 처음 보는 문제에서 Log Loss 0.6633, Brier Score 0.2357로 비교 가능한 기준선 중 가장 낮은 값을 기록했습니다.

- past-concept-ratio-v1 대비 확률 예측 지표는 소폭 개선되었으나, ROC-AUC는 0.0095, Accuracy는 3.93%p 낮았습니다.

 - 전체 Validation 대비 모든 평가 지표에서 성능 저하가 관측되었으며, 제한된 표본으로 인해 처음 보는 문제에 대한 일반화 성능은 추가 검증이 필요합니다.

#### 오답 탐지 분석 (Threshold 0.7)

정답 확률이 0.7 이상이면 정답(1), 미만이면 오답(0)으로 분류합니다.

| 실제 / 예측 | 오답(0) | 정답(1) | 합계 |
|---|---:|---:|---:|
| 오답(0) | TN = 21 | FP = 13 | 34 |
| 정답(1) | FN = 31 | TP = 50 | 81 |
| 합계 | 52 | 63 | 115 |

| 지표 | 계산 | 결과 |
|---|---|---:|
| 오답 Recall | 21 / 34 | 61.76% |
| 오답 Precision | 21 / 52 | 40.38% |
| 오답 F1 | 42 / 86 | 48.84% |
| 정답 Recall | 50 / 81 | 61.73% |
| Balanced Accuracy | (21/34 + 50/81) / 2 | 61.75% |
| Accuracy (0.7) | 71 / 115 | 61.74% |
| 공통 채점 Accuracy (0.5) | 81 / 115 | 70.43% |

- Train 예측: 정답 1,371건, 오답 705건; 확률 최소 0.48677257, 최대 0.875543, 평균 0.7231553.
- Validation에서 실제 오답 34건 중 21건을 탐지했지만 실제 정답 31건을 오답으로 분류했습니다.
- 위 혼동 행렬의 FN, TP 및 파생 지표는 실행 로그의 집계값으로 계산했습니다. 마지막 Epoch의 Validation Accuracy 0.5826과 최적 모델의 Accuracy 0.6174는 구분합니다.
- 공통 score.py의 Accuracy는 0.5 고정이며 Log Loss, Brier, ROC-AUC는 분류 Threshold에 직접 의존하지 않습니다.


#### 이전 개론 실험(v15)과 비교

| 항목 | 12월 6일 v15 | 12월 7일 v1 |
|---|---:|---:|
| Patience | 100 | 50 |
| 오답 분석 Threshold | 0.5 | 0.7 |
| Best Epoch / 종료 | 224 / 324 | 126 / 176 |
| Log Loss | 0.5740 | 0.5785 |
| Brier | 0.1924 | 0.1963 |
| ROC-AUC | 0.7075 | 0.6520 |
| 공통 Accuracy (0.5) | 0.6957 | 0.7043 |
| 오답 Recall (각 실험 Threshold) | 0% | 61.76% |

두 실험은 동일한 데이터 묶음 접두어와 개론 Validation 115행을 사용했습니다. 오답 Recall은 증가했으나 확률 지표는 악화되었습니다. Patience와 Threshold를 동시에 변경했으므로 효과를 분리하려면 동일 체크포인트에서 Threshold만 바꾸는 비교와 동일 Threshold에서 Patience만 바꾸는 비교가 필요합니다.

#### 이전 개론 전용 실험(v15)과 비교

| 항목 | 12-06-v15 | 12-07-v1 |
|---|---:|---:|
| Train / Validation | 2076 / 115 | 2076 / 115 |
| Seed | 42 | 42 |
| Learning Rate | 0.001 | 0.001 |
| Weight Decay | 0.001 | 0.001 |
| Embedding / Hidden Size | 16 / 16 | 16 / 16 |
| Dropout | 0.3 | 0.3 |
| Wrong Weight | 3.0 | 3.0 |
| Patience | 100 | 50 |
| Prediction Threshold | 0.5 | 0.7 |
| Best Epoch / 종료 | 224 / 324 | 126 / 176 |
| Log Loss ↓ | 0.5740 | 0.5785 |
| Brier ↓ | 0.1924 | 0.1963 |
| ROC-AUC ↑ | 0.7075 | 0.6520 |
| Accuracy ↑ (Threshold 0.5) | 0.6957 | 0.7043 |
| Accuracy ↑ (설정 Threshold) | 0.6957 | 0.6174 |
| TN | 0 | 21 |
| FP | 34 | 13 |
| FN | 1 | 31 |
| TP | 80 | 50 |
| 오답 Recall ↑ | 0.00% | 61.76% |
| 오답 Precision ↑ | 0.00% | 40.38% |
| 오답 F1 Score ↑ | 0.0000 | 0.4884 |

#### 비교 분석

- Patience를 100에서 50으로 변경하여 학습 종료 시점이 324 Epoch에서 176 Epoch로 단축되었습니다.
- 최적 Epoch 대비 마지막 Epoch의 Validation Loss 증가율은 약 19.10%에서 0.98%로 감소했습니다.
- Log Loss, Brier Score, ROC-AUC는 이전 실험보다 소폭 또는 일부 하락했습니다.
- Prediction Threshold를 0.5에서 0.7로 변경한 실험에서 오답 탐지율은 0%에서 61.76%로 증가했으나, 설정 Threshold 기준 Accuracy는 69.57%에서 61.74%로 감소했습니다.
- Patience와 Threshold를 동시에 변경했으므로 각 변수의 영향을 독립적으로 확인하기 위한 추가 실험이 필요합니다.
- 오답 탐지율 : 0% -> 61.76%
- ROC-AUC : 0.7075 -> 0.6520

※ 공통 채점기의 Accuracy는 Threshold 0.5를 기준으로 계산하며, 오답 분석 지표는 각 실험에서 설정한 Threshold를 기준으로 계산합니다.

#### 채점 결과 및 다음 작업

예측 확률, event_id, Validation target 개수 모두 115건으로 일치하며 채점 결과 저장까지 완료했습니다.

저장 경로: `.local/validation-results/2026-12-07/small-lstm-2026-12-07-v1/`

이전 v15 결과: `.local/validation-results/2026-12-06/small-lstm-2026-12-06-v15/`

- [x] 개론 전용 학습 및 Validation 채점 성공
- [x] FP 조건문 수정 후 재실행 검증
- [ ] 동일 개론 Validation에서 전체 학습 모델과 비교
- [ ] Threshold 후보별 오답 Recall, Precision, F1 및 혼동 행렬 비교 (공통 채점 Accuracy는 0.5 고정)
- [ ] 가중치 및 정규화 통제 실험, 여러 Seed에서 재현성 확인
- [ ] 최신 score.py 및 단위 테스트 확인, 최종 Test는 설정 확정 후 평가

현재 상태: 개론 전용 평가 및 결과 저장은 성공했습니다. 조기 종료 시점의 손실 악화 폭은 감소했고 Threshold 0.7에서 오답 탐지율은 61.76%였으나, 확률 예측 성능과 오답 Precision은 추가 개선이 필요합니다. FP 분석 오류 수정 후 재실행 기록은 있습니다. 제공된 소스는 확인했으나 로컬 최신 커밋 및 결과 JSON은 직접 확인하지 않았으며, 위 수치는 제공된 실행 로그를 기준으로 기록했습니다.


---

## 6. 초기 자료 실험 기록 (11월 18일 자료)

아래는 과거 실행 기록이며 현재 설정과 구분합니다. 기존 README의 manifest SHA와 별도 제공된 v1 채점 JSON의 SHA가 일치하지 않아 동일 묶음 여부는 미확인입니다.

### 현재 진행 상황

기존 합성자료 기반 LSTM 순전파 및 입력 처리 검증을 완료한 후, 실제 기록 기반 F8 데이터로 학습과 Validation 평가를 진행했습니다.

과적합 완화를 위해 Dropout(p=0.2), Adam Optimizer의 Weight Decay(1e-3), Validation Loss 기반 Early Stopping(patience=20)을 적용했습니다.

이번 실험에서는 다음 작업을 추가로 완료했습니다.

- `SmallLSTM` init 함수에 기존 인자 할당 방법과 Modelconfig 전달 방식 호환 가능하도록 보완하였습니다.
    - 호출 가능 방법들 : `SmallLSTM(10, 4, 32, 64)` , `SmallLSTM(10, 4, config=Modelconfig())`
- `optimizer.step()` 전후 가중치 변화를 비교하여 파라미터 업데이트 확인
- `model.train()`과 `model.eval()`의 출력 차이 확인
- Validation 예측 확률 및 `event_id`를 이용한 CSV 생성
- CSV 데이터 개수, 중복, 결측값 및 확률 범위 검증
- Learning Server를 이용한 Validation 평가
- Log Loss, Brier Score, ROC-AUC, Accuracy 및 기준선 모델 비교

**현재 단계:** 실제 기록 기반 데이터 학습, Validation 평가 및 기준선 비교 완료. 최종 Test 평가와 추가 하이퍼파라미터 실험은 미완료입니다.

### 초기 실험 실행 조건

| 항목 | 사용 값 |
|---|---|
| 운영체제 | Windows |
| Python | 3.13.5 |
| 프로젝트 경로 | `C:\Users\user\Documents\model_study\programming-study` |
| 작업 브랜치 | `michae18-train-lstm` |
| 실제 자료 경로 | `C:\Users\user\Documents\model_study\study-data\common-input-f8-20261118` |
| 입력 버전 | `features_version: 8` |
| 자료 종류 | Recorded Data (`recorded`) |
| 데이터 형식 | `format: 1` |
| 트랙 및 분할 | `ai` |
| CUDA 사용 가능 | False |
| PyTorch CUDA 버전 | None |
| 학습 장치 | CPU |
| AI Train 기록 수 | 953 |
| AI Validation  기록 수 | 299 |
| AI Test  기록 수 | 260 |
| 입력 확인용 배치 크기 | 각 데이터 수만큼 |
| 과거 이력 길이 | 32 |
| 원본 manifest의 `history_limit` | 128 |
| 시드 | 42 |
| 본인 Fork | `michae18/programming-study` |
| 작업 기준 커밋 SHA | 미확인 |
| 공통 원격 main SHA | 미확인 |
| `manifest.json` SHA-256 | 기존 README 기록과 별도 채점 JSON의 SHA가 달라 재확인 필요 |
| `question_min_count` | 미확인 |
| 변형 행 제외 여부 | 미확인 |
| PyTorch 버전 | `2.15.0` |
| CPU | Intel Core i7-9750H @ 2.60GHz |
| GPU | NVIDIA GeForce GTX 1650 |
| hidden_size = 16, 임베딩 차원 = 16, 파라미터 수 | Embedding + LSTM + Dropout + Linear = 19,884 |


### 실행한 명령과 결과

모든 명령은 `programming-study` 저장소 루트에서 실행합니다.

### 6.1 데이터 준비
'SEED 값 : 42' 로 고정
```bash
python -m zipfile -e ZIP파일경로 ../study-data/common-input-f8-20261118
```

- 데이터 경로: `../study-data/common-input-f8-20261118/recorded/`
- 데이터 유형: 실제 데이터
- Track: `ai`
- 데이터 버전: 8

### 6.2 입력 구조 확인

```bash
python -m experiments.michae18.input_check
```

실제 실행 결과:

```text
데이터 경로: ../study-data/common-input-f8-20261118/recorded
데이터 개수: 953

=== INPUT SHAPES ===
questions: (953, 32)
concepts: (953, 32, 235)
results: (953, 32)
lengths: (953,)
query_question: (953,)
query_concepts: (953, 235)

=== TARGET SHAPE ===
(953,)

=== VOCABULARY SIZES ===
questions: 146
concepts: 235

 ****************************************

=== VALIDATION DATASET ===
데이터 경로: ../study-data/common-input-f8-20261118/recorded
데이터 개수: 299

=== INPUT SHAPES ===
questions: (299, 32)
concepts: (299, 32, 235)
results: (299, 32)
lengths: (299,)
query_question: (299,)
query_concepts: (299, 235)

=== TARGET SHAPE ===
(299,)

=== VOCABULARY SIZES ===
questions: 146
concepts: 235

 ****************************************

=== TEST DATASET ===
데이터 경로: ../study-data/common-input-f8-20261118/recorded
데이터 개수: 260

=== INPUT SHAPES ===
questions: (260, 32)
concepts: (260, 32, 235)
results: (260, 32)
lengths: (260,)
query_question: (260,)
query_concepts: (260, 235)

=== TARGET SHAPE ===
(260,)

=== VOCABULARY SIZES ===
questions: 146
concepts: 235

```

입력 데이터의 Train(953개), Validation(299개), Test(260개) 샘플 수와 각 입력 Tensor의 Shape, Target Shape 및 Vocabulary 크기를 확인했습니다.

과거 풀이 이력의 최대 길이는 32이며, 실제 Tensor의 개별 값이나 전체 데이터 내용은 출력하지 않았습니다.

### 6.3 LSTM 학습 및 검증

```bash
python -m experiments.michae18.train
```

학습 로그:

epoch: 0 | train_loss: 0.6851 | val_loss: 0.6797 
                | train_acc: 0.5908 | val_acc: 0.6087 

epoch: 100 | train_loss: 0.2779 | val_loss: 0.3676 
                | train_acc: 0.9224 | val_acc: 0.8763 

epoch: 200 | train_loss: 0.2489 | val_loss: 0.3477 
                | train_acc: 0.9234 | val_acc: 0.8763 

epoch: 300 | train_loss: 0.2290 | val_loss: 0.3057 
                | train_acc: 0.9244 | val_acc: 0.8796 

early stopping at epoch 368


마지막 Epoch 기록:
```text
{
    'epoch': 368, 
    'train_loss': 0.20542867481708527, 
    'train_acc': 0.929695725440979, 
    'val_loss': 0.2964141070842743, 
    'val_acc': 0.8795986771583557
}
```

최적 epoch 선택 기록
```text
    Best Epoch : 348
    Best valid loss : 0.2950547933578491
    예측 확률 shape: (299,)
```

최대 학습 Epoch는 500으로 설정했으나, Validation Loss가 20회 연속 개선되지 않아 368 Epoch에서 학습을 종료했습니다.

최적 모델은 Validation Loss가 가장 낮았던 348 Epoch의 가중치를 복원하여 사용했습니다.

마지막 Epoch의 Validation Loss는 0.2964였으며, 최적 모델의 Validation Loss는 0.2951이었습니다.

따라서 최종 예측과 Learning Server 평가에는 마지막 Epoch의 가중치가 아닌 복원된 최적 가중치를 사용했습니다.

#### LSTM 모델 구조
실제 출력된 모델 구조:
```text
SmallLSTM(
  (embedding): Embedding(146, 16, padding_idx=0)
  (lstm): LSTM(252, 16, batch_first=True)
  (dropout): Dropout(p=0.2, inplace=False)
  (fc): Linear(in_features=267, out_features=1, bias=True)
)
```

- 실 데이터의 train, validation을 학습 및 검증에 사용하였으며, 손실 함수는 BCEWithLogitsLoss로 정하였으며, 최적화 함수는 adam으로 구현하였고,
과적합 방지를 위해 early_stopping, weight_decay = 1e-3으로 사용하였으며 추가 검증이 필요합니다.
- 모델은 학습과 검증을 진행하였으며, 추가적인 검증이 필요합니다.
- 위 숫자는 실행 당시의 결과이며, seed 값에 따라 값이 달라질 수 있습니다.

### 6.4 빈 이력과 패딩 테스트

```bash
python -m experiments.michae18.test_data_model
```

텐서 데이터:
```
[0, 0, 0, 0],
[1, 2, 0, 0],
[0, 0, 0, 0],
[3, 4, 5, 6]
```

실제 실행 결과:

```text
PASS: 일부 빈 이력 처리
PASS: 전체 빈 이력 처리
PASS: 패딩 변경에 대한 예측 불변성
```

테스트는 합성자료를 사용하지 않고 직접 만든 텐서를 사용하여 일부 빈 이력과 전체 빈 이력, 패딩 변경에 대한 예측 불변성에 대한  테스트를 진행하였으며, 정상 동작을 확인하였습니다.


### LSTM 모델 구조

1. 과거 문제 ID를 `nn.Embedding`으로 벡터로 변환합니다.
2. 문제 임베딩, 개념 정보, 과거 정오답을 결합합니다.
3. `nn.LSTM`으로 과거 풀이 이력을 처리합니다.
4. 마지막 유효 시점의 hidden state를 학습자의 이력 상태로 사용합니다.
5. 이력 상태와 이번 문제의 임베딩 및 개념 정보를 결합합니다.
6. 과적합 현상이 발견되어 dropout(0.2)를 사용하여 과적합 방지를 시도하였습니다.
7. nn.Linear를 통해 이번 문제의 정답 예측 점수(logit)를 반환합니다.

반환값 : sigmoid -> logit 변경, dropout 사용

Embedding 크기는 첫 배치의 최대 문제 ID가 아니라 전체 `vocabulary`를 기준으로 설정합니다.
### 수정전
```python
super().__init__()
        # 문제 번호를 컴퓨터를 위해 번역한다 nn.Embedding 사용
        self.embedding = nn.Embedding(num_questions, embeding_num,padding_idx=0)
        # 과거 기록을 읽는 기억 장치(문제 푼 순서를 따라가며 학습 상태를 계산), 학습 가능한 내부 벡터 생성한다.
        self.lstm = nn.LSTM(embeding_num + num_concepts + 1, hidden_num,batch_first=True)
        # 점수 계산(분류기 생성한다.)
        self.fc = nn.Linear(hidden_num + embeding_num + num_concepts,1)

        forward() 내부 
        # 과거 상태 + 예측할 문제
        combined = torch.cat(
            [history_state, query_vector],
            dim=-1
        )

        #  logits 값으로 전달
        logits = self.fc(combined).squeeze(-1)

        return logits
```

### 수정 후
```python

        super().__init__()
        # 문제 번호를 컴퓨터를 위해 번역한다 nn.Embedding 사용
        self.embedding = nn.Embedding(num_questions, embeding_num,padding_idx=0)
        # 과거 기록을 읽는 기억 장치(문제 푼 순서를 따라가며 학습 상태를 계산), 학습 가능한 내부 벡터 생성한다.
        self.lstm = nn.LSTM(embeding_num + num_concepts + 1, hidden_num,batch_first=True)

        self. dropout = nn.Dropout(p = 0.2)
        # 점수 계산(분류기 생성한다.)
        self.fc = nn.Linear(hidden_num + embeding_num + num_concepts,1)
        forward() 내부
        # 과거 상태 + 예측할 문제
        combined = torch.cat(
            [history_state, query_vector],
            dim=-1
        )

        # dropout 추가하기(입력 값으로 combined 사용)
        # 과적합을 막기 위한 수단
        dropout = self.dropout(combined)
        
        #  logits 값으로 전달
        logits = self.fc(dropout).squeeze(-1)

        return logits
```
이력 상태와 이번 문제의 임베딩 및 개념 정보가 결합된 데이터를 dropout의 입력값으로 넣어 과적합 방지 하였으며, dropout이 fc에 넘어가게 변경 완료
### 빈 이력과 패딩 처리

### 1. 빈 이력 (`lengths = 0`)

과거 풀이 기록이 없는 학습자도 예측할 수 있도록 이력 상태를 0으로 초기화했습니다.

```python
history_state = history_input.new_zeros(
    batch_size, self.lstm.hidden_size
)
```

`lengths > 0`인 행만 LSTM에 전달합니다.

빈 이력인 행은 초기화된 상태 벡터와 이번 문제 정보를 결합해 예측합니다.

직접 만든 테스트 입력에서 일부 행이 빈 경우와 모든 행이 빈 경우 모두 정상적인 예측을 확인했습니다.

### 2. 빈 자리(Padding)

문제 ID 0을 패딩 인덱스로 설정했습니다.

```python
self.embedding = nn.Embedding(
    num_questions, embeding_num, padding_idx=0
)
```


`pack_padded_sequence`를 사용해 실제 이력 길이까지만 LSTM이 처리하도록 구현했습니다.

테스트에서 실제 이력이 2개인 행의 3~4번째 위치만 변경해도 평가 모드의 예측값이 변하지 않음을 확인했습니다.

### 추가한 것
### 상수 모듈 생성
constants.py에 상수들을 모듈하였으며, 하이퍼파라미터들은 dataclass로 만들었습니다.
해당 모듈들은 input_check, model, train에서 볼 수 있습니다.

### Train/Eval 및 Optimizer 검증
1. model.train()과 model.eval() 비교

실험 목적

동일한 모델과 Validation 입력을 사용하여 학습 모드와 평가 모드의 출력 차이를 확인했습니다.

실험 방법

1. 학습 완료 후 최적 모델 가중치를 복원했습니다.

2. 동일한 Validation 데이터를 입력했습니다.

3. model.train() 상태에서 Logit을 계산했습니다.

4. model.eval() 상태에서 Logit을 계산했습니다.

5. 두 출력의 절댓값 차이를 비교했습니다.

두 모드 모두 torch.no_grad()를 사용하여 기울기 계산을 비활성화했습니다.

실험 결과
``` text
=== Train vs Eval ===

Train:
tensor([0.5688, 1.6493, 2.1892, 1.8791, 1.7923])

Eval:
tensor([1.2004, 1.9679, 1.9291, 1.7687, 1.6732])

Max Difference: 1.1795722246170044
Mean Difference: 0.26205509901046753
```

결과 분석

현재 모델은 Dropout(p=0.2)을 사용합니다.

model.train()에서는 Dropout이 활성화되며, model.eval()에서는 비활성화됩니다.

이번 실험에서는 동일한 입력에 대해 Train/Eval 출력 차이가 발생하는 것을 확인했습니다.

torch.no_grad()는 기울기 계산을 비활성화하는 기능이며, Dropout의 활성화 여부와는 별개라는 점을 확인했습니다.

따라서 Validation 예측 확률을 생성할 때는 model.eval()을 사용하도록 구현했습니다.

2. optimizer.step() 전후 가중치 비교

실험 목적

Optimizer가 모델 파라미터를 실제로 업데이트하는지 확인했습니다.

실험 방법

첫 번째 Epoch에서 model.fc.weight를 대상으로 optimizer.step() 실행 전후 가중치를 비교했습니다.
```python

weight_before = model.fc.weight.detach().clone()

optimizer.step()

weight_after = model.fc.weight.detach().clone()

weight_change = (
    weight_after - weight_before
).abs()
```

detach()를 사용해 Autograd 계산 그래프에서 분리하고, clone()을 사용해 업데이트 전 가중치를 별도 메모리에 복사했습니다.

실험 결과

```text
=== Optimizer Step Comparison ===

Before:
tensor([ 0.0017, -0.0577, 0.0121, -0.0067, 0.0557])

After:
tensor([ 0.0027, -0.0587, 0.0131, -0.0057, 0.0567])

Max Weight Change: 0.0010000001639127731
Mean Weight Change: 0.000999827403575182
```

결과 분석

첫 번째 Epoch에서 optimizer.step() 실행 후 fc.weight가 변경되는 것을 확인했습니다.

최대 가중치 변화량은 약 0.001로, 설정한 학습률과 유사했습니다.

이는 첫 번째 Adam 업데이트에서 관측한 결과이며, 이후 모든 Epoch에서 동일한 변화량이 발생한다는 의미는 아닙니다.


### 실제 자료 검증 결과

#### 평가 데이터
| 항목 | 결과 |
|---|---|
| Track | "ai" |
| Split | validation |
| 전체 행 수 | 299 |
| 오답 행 수 | 37 |
| 학습자 가명 수 | 3 |
| 끼운 변형 행 수 | 0 |
| Features Version | 8 |
| 모델 버전 | small-lstm-v1 |

#### 모델 성능 비교
| 모델 | Log Loss ↓ | Brier ↓ | ROC-AUC ↑ | Accuracy ↑ |
|---|---|---|---|---|
| SmallLSTM | 0.2951 | 0.0867 | 0.8293 | 0.8796 | 
| majority |    -   | 0.1237 |    -   | 0.8763 |
| overall-mean | 0.3871 | 0.1106 | 0.5000 | 0.8763 |
| per-question | 0.4819 | 0.1257 | 0.4849 | 0.8763 | 
| per-concept | 0.4751 | 0.1213 | 0.4745 | 0.8763 | 
| per-participant | 0.3632 | 0.1035 | 0.8014 | 0.8763 | 
| past-concept-ratio-v1 | 0.3174 | 0.0936 | 0.8874 | 0.8796 | 

4. 성능 분석

Log Loss

SmallLSTM은 0.2951로 비교한 기준선 중 가장 낮은 Log Loss를 기록했습니다.

overall-mean의 0.3871보다 약 23.8% 낮았습니다.

Brier Score

SmallLSTM은 0.0867로 비교한 기준선 중 가장 낮은 Brier Score를 기록했습니다.

overall-mean의 0.1106보다 약 21.6% 낮았습니다.

ROC-AUC

SmallLSTM의 ROC-AUC는 0.8293으로, per-participant의 0.8014보다 높았습니다.

반면 past-concept-ratio-v1의 0.8874보다는 낮았습니다.

따라서 이번 Validation 데이터에서 정답과 오답의 순위 구분 능력은 과거 개념 정답 비율 기준선이 더 높게 나타났습니다.

Accuracy

SmallLSTM의 Accuracy는 0.8796으로, majority의 0.8763보다 약 0.33%p 높았습니다.

past-concept-ratio-v1과는 동일한 Accuracy를 기록했습니다.

5. 평가 결과의 한계

이번 Validation 데이터는 오답 37행, 학습자 가명 3개로 구성되어 있습니다.

Learning Server는 오답이 50행 미만이거나 학습자가 5명 미만인 구간에서는 모델 비교 결과를 신중하게 해석하도록 경고합니다.

따라서 이번 결과만으로 SmallLSTM이 기준선보다 일반화 성능이 우수하다고 결론 내리기는 어렵습니다.

이번 실험은 모델 학습, 예측 파일 생성, CSV 검증 및 로컬 평가 파이프라인의 정상 동작을 확인한 결과로 활용합니다.

### SmallLSTM 생성자에서 기존 위치 인자 방식과 Modelconfig 전달 방식 호환성 확인

#### 모델 생성하기

```python
python -c "from experiments.kimjs85529_a11y.model import TimeGapLSTM; TimeGapLSTM(10, 4)" 
```

#### 테스트 실행 (kimjs85529_a11y,michae18)

```python
python -m experiments.kimjs85529_a11y.test_data_model 
```

```text
사용 장치: cpu                      
통과: 기본 LSTM과 초기 출력 일치
통과: 출력 형상·확률·빈 이력·패딩
통과: 시간 미확인/0초 구분
통과: gap_log의 출력 반영
통과: 역전파 및 가중치 갱신
통과: 실제 데이터 전체 순전파 953 건
통과: 모델 저장·복원 후 출력 일치
```

```python
python -m experiments.michae18.test_data_model 
```

```text
PASS: 일부 빈 이력 처리             
PASS: 전체 빈 이력 처리
PASS: 패딩 변경에 대한 예측 불변성
```

#### 인자 추가하여 테스트 진행

```python
python -c "from experiments.kimjs85529_a11y.model import TimeGapLSTM; TimeGapLSTM(10, 4, embeding_num=16, hidden_num = 32)" 
```

```python
python -m experiments.kimjs85529_a11y.test_data_model     
```

```text
사용 장치: cpu
통과: 기본 LSTM과 초기 출력 일치
통과: 출력 형상·확률·빈 이력·패딩
통과: 시간 미확인/0초 구분
통과: gap_log의 출력 반영
통과: 역전파 및 가중치 갱신
통과: 실제 데이터 전체 순전파 953 건
통과: 모델 저장·복원 후 출력 일치

기능 검증 완료
실제 학습 및 성능 평가는 미실행
```

```python
python -m experiments.michae18.test_data_model   
```

```text
PASS: 일부 빈 이력 처리
PASS: 전체 빈 이력 처리
PASS: 패딩 변경에 대한 예측 불변성
```

SmallLSTM 생성자에서 기존 위치 인자 방식과 Modelconfig 전달 방식 호환성 확인하였습니다.

### 다음 작업

- 검증 구간으로 설정을 조정하고 학습·검증 손실 차이를 확인합니다.
- 실행 환경과 전체 커밋 SHA 기록
- 이슈 121의 담당자와 LSTM 구조 및 실험 결과 공유

현재 구현 범위는 **실제 기록 기반 데이터 학습, Validation 평가, 기준선 비교 및 학습 동작 검증**까지입니다.
Test 데이터는 최종 모델 설정을 확정한 후 평가할 예정입니다.

---



## 7. 현재 진행 상황 및 향후 계획

- [x] SmallLSTM 구현, 빈 이력 및 패딩 검증 (과거 실행)
- [x] Dropout, Weight Decay, Early Stopping, 오답 가중치 적용
- [x] 공통 학습 및 평가 연동
- [x] Colab 9개 모델 학습 및 공통 Score 비교
- [x] History 기반 학습 곡선 비교
- [ ] 최신 실행별 GPU, Commit SHA, manifest SHA 확인
- [ ] 최신 Predictions와 Validation 실제 라벨 연결
- [ ] 144개 분류 후보 평가 및 Seed 평균 최적 설정 선정
- [ ] 최신 기준선 및 처음 보는 문제 비교
- [ ] 공개 가능한 집계 그래프 저장 및 README 삽입
- [ ] 최신 단위 테스트 재실행
- [ ] 최종 Test 평가

최종 Test 성능은 아직 확인하지 않았습니다.


## 부록 A. 이전 Colab 탐색 기록 (최신 공통 Score 실험과 별도)
부록 A는 12월 3일 데이터 묶음으로 수행한 이전 Threshold 탐색 기록입니다. *이전 탐색 · 실행 조건 재확인 필요*. 당시 Colab 노트북에서는 train 함수를 불러와 12월 3일 데이터 묶음에 시드 42·43·44와 오답 가중치 1·2·3을 적용했습니다. 나머지 학습 설정은 당시 공통 기본값을 사용했고, 학습 후 여러 Threshold를 비교했습니다. 당시 실제 hide_rate 값과 정확한 호출문은 확인되지 않았습니다. 가중치 3의 평균 ROC-AUC는 0.48716이었고, Threshold 0.71에서 평균 균형 정확도는 53.30%였습니다. 현재 표 4.2의 실행은 공통 run()을 직접 호출했고 로그에서 hide_rate=0.3을 확인했습니다. 두 실행의 점수가 달라진 원인은 확인되지 않았습니다.

이전 실행에서 **세 시드(42,43,44)에 공통으로 적용할 후보는 오답 가중치 3, 기준 확률 0.71입니다.** 같은 검증셋에서 학습한 9개 모델 중 한 모델을 선택하면 **시드 42, 가중치 3, 기준 확률 0.72, epoch 77**이 가장 높은 균형 정확도를 기록했습니다.

### 데이터와 선정 기준

- 저장소 루트 `programming-study/` 기준 데이터 경로는 `../study-data/common-input-f8-ai-20261203/recorded/`입니다. Colab에서 읽은 Train은 3,647건이고, Validation은 646건(오답 137건, 정답 509건)입니다.
- `colab_smallLSTM.ipynb`에서 시드 *42·43·44* 각각에 `wrong_weight` *1·2·3*을 적용해 총 9번 학습했습니다. 모델마다 검증 로그 손실이 가장 낮았던 epoch를 복원하고, 같은 검증 예측 확률에 *0.60부터 0.75*까지 0.01 간격으로 16개 기준을 적용했습니다. 정답 예측 확률이 기준보다 작으면 오답으로 표시하며, 기준과 같으면 정답으로 표시합니다. 당시 README에는 constants 설정 및 L4 사용으로 기록되어 있으나, 실제 마스킹 적용 여부와 실행 조건은 재확인이 필요합니다.

- 선정 지표는 **균형 정확도**입니다. 실제 오답을 잡은 비율과 실제 정답을 정답으로 유지한 비율의 산술평균입니다. 공통 후보는 가중치·기준 확률 48개 조합 각각에서 세 시드의 균형 정확도를 평균내어 골랐습니다. 단일 모델은 시드까지 포함한 144개 결과 중에서 골랐습니다.

### 공통 후보 · 가중치별 최선의 기준 확률

| 오답 가중치 | 평균 균형 정확도가 가장 높은 기준 확률 | 평균 균형 정확도 ↑ | 평균 Log Loss ↓ | 평균 ROC-AUC ↑ |
|---:|---:|---:|---:|---:|
| 1 | 0.64 | 49.46% | **0.52871** | 0.49826 |
| 2 | 0.74 | 49.47% | 0.53208 | **0.50585** |
| **3** | **0.71** | **53.30%** | 0.55290 | 0.48716 |

모든 평균은 시드 42·43·44에 동일한 비중을 주었습니다. Log Loss와 ROC-AUC는 기준 확률을 적용하기 전의 예측 확률에서 계산합니다. 오답을 얼마나 잘 가려내는지를 균형 정확도로 평가하면 가중치 3이 앞섰고, 정답 확률 예측의 로그 손실은 세 시드 모두 가중치 1에서 가장 낮았습니다.

### 공통 후보를 각 시드에 적용한 결과와 단일 최고 모델

| 선택 | 시드 | 가중치 | 기준 확률 | 최적 epoch | 잡은 오답 / 137건 | 잘못 잡은 정답 / 509건 | 균형 정확도 ↑ | 오답 F1 ↑ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 공통 후보 | 42 | 3 | 0.71 | 77 | 38 | 76 | 56.40% | 0.3028 |
| 공통 후보 | 43 | 3 | 0.71 | 78 | 42 | 112 | 54.33% | 0.2887 |
| 공통 후보 | 44 | 3 | 0.71 | 78 | 117 | 443 | 49.18% | 0.3357 |
| **단일 최고** | **42** | **3** | **0.72** | **77** | **68** | **151** | **59.98%** | **0.3820** |

시드 42에서 기준을 0.71에서 0.72로 올리자 오답 30건을 더 잡았고 정답 75건을 더 잘못 표시했습니다. 반면 시드 44는 공통 기준 0.71에서도 정답 509건 중 443건을 오답으로 표시했습니다. 이 편차 때문에 공통 후보의 평균 53.30%를 새 시드나 새 데이터에서의 보장 성능으로 해석하기는 어렵습니다. 두 후보 모두 Validation에서 선택했으며, 최종 성능은 설정을 고정한 뒤 별도 Test에서 평가할 예정입니다.

**당시 결과 확인 경로.** 이 부록의 실험 당시 README에 기록된 결과 경로는 `.local/seed-weight-comparison/<실행 ID>/`입니다.
현재 Colab 노트북의 실행별 저장 경로는 3.1절에서 확인할 수 있습니다. 
위 건수는 `validation_seed{seed}_weight{weight}.csv`의 실제 정답과 예측 확률에서 다시 계산했으며, 144개 조합 모두 `threshold_counts.csv`와 일치했습니다. README 상단에 기록한 공통 학습 코드의 history 정확도 기준은 0.5입니다. 오답 탐지 건수는 원하는 기준 확률을 적용한 표에서 직접 확인합니다. [기준 확률별 건수](https://drive.google.com/file/d/1aXrLS7N4moZ4gidcFAy87enIlgQFbmbk/view) · [모델별 검증 지표](https://drive.google.com/file/d/1xzNwONgNSt0bNBjsGd-gG8hbzNPjnCDm/view) · [최적 epoch 요약](https://drive.google.com/file/d/19fACkOBkIlCwL609nB-N36zjINB2lHuL/view)

위 평균 균형 정확도 53.30%는 항상 한 클래스로 예측하는 기준선 50%보다 3.30%p 높지만, 동일 Validation에서 후보를 선택한 결과입니다. 가중치 3의 평균 ROC-AUC 0.48716은 무작위 순위 기준 0.5보다 낮으므로 구분 능력이 개선되었다고 결론 내리지 않습니다. 이 결과를 최신 공통 학습의 최적 설정으로 사용하지 않습니다.

