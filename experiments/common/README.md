# 세 모델이 같이 쓰는 학습·채점 코드

세 모델(SmallLSTM, TimeGapLSTM, SmallTransformer)이 같은 자료와 같은 조건으로 학습하고 채점하도록 묶은 코드입니다. 폴더마다 자료 경로, 과정 거르기, 난수 시드, 학습 루프, 채점 호출을 따로 구현해서 조건이 서로 달라지는 일이 있었고, 그 다섯 가지만 이 폴더로 옮겼습니다.

이 폴더는 운영자만 고칩니다. 다른 작성자의 PR이 이 폴더의 파일을 바꾸면 `PR 제목` 검사가 실패합니다. 조건의 값은 코드를 고치지 않고 실행 옵션으로 바꿉니다. 모델 class, 입력 변환, 모델을 만드는 코드는 각자 폴더에 있고 이 폴더는 모델 종류를 알지 못합니다.

| 파일 | 하는 일 |
|---|---|
| `conditions.py` | 공통 조건의 기본값과 실행 옵션을 정합니다. |
| `data.py` | 자료 한 구간을 읽고, 과정을 거르고, 학습 구간의 문제 번호를 가립니다. |
| `training.py` | 장치를 고르고, 난수 시드를 넣고, 학습 루프를 돕니다. |
| `scoring.py` | 검증 구간의 정답 확률을 내고, 공통 채점기를 부르고, 기준 확률별 오답 건수를 셉니다. |
| `run.py` | 위 순서를 한 번에 실행합니다. |

## 실행 명령

저장소 폴더 옆의 `study-data/common-input-f8-ai-20261203`에 [12월 3일 묶음](../../docs/LEARNING_DATA_ACCESS.md#11월-18일-뒤에-만든-ai-자료-묶음)을 풀어 두고, 저장소 맨 위 폴더에서 본인 모델의 명령을 실행합니다.

```bash
python -m experiments.michae18.train
python -m experiments.kimjs85529_a11y.train_compare_intro
python -m experiments.wamangdoo.train --skip-overfit-check
```

`train_compare_intro`는 SmallLSTM과 TimeGapLSTM을 차례로 학습합니다. `experiments/michae18`과 `experiments/kimjs85529_a11y`의 스크립트는 학습 곡선을 그리므로 matplotlib이 필요합니다.

## 공통 조건과 옵션

| 옵션 | 기본값 | 뜻 |
|---|---|---|
| `--dataset` | 저장소 옆 `study-data/common-input-f8-ai-20261203/recorded` | 자료 폴더입니다. |
| `--track` | `ai` | 과목입니다. |
| `--course` | `intro` | 이 과정의 행만 학습하고 채점합니다. `all`이면 거르지 않습니다. |
| `--seed` | 42 | 난수 시드입니다. |
| `--length` | 32 | 모델에 넣는 과거 풀이 이력의 최대 길이입니다. |
| `--lr` | 0.001 | Adam의 학습률입니다. |
| `--weight-decay` | 0.001 | Adam의 weight decay입니다. |
| `--wrong-weight` | 3.0 | 학습 손실에서 오답 행에 주는 가중치입니다. 정답 행은 1이고, 검증 손실에는 가중치를 주지 않습니다. |
| `--patience` | 50 | 검증 손실이 이 epoch 수만큼 낮아지지 않으면 멈춥니다. |
| `--max-epochs` | 500 | 학습할 최대 epoch 수입니다. |
| `--dropout` | 0.2 | 모델의 dropout 비율입니다. |
| `--hide-rate` | 0.3 | 학습 구간에서 문제 번호를 `<UNK>`로 가리는 문항의 비율입니다. 0이면 가리지 않고 1이면 모두 가립니다. |

값을 바꿔 실험할 때는 옵션을 붙입니다. 아래 명령은 시드 43, 오답 가중치 1로 SmallLSTM을 학습합니다.

```bash
python -m experiments.michae18.train --seed 43 --wrong-weight 1
```

학습은 전체 배치로 합니다. 1 epoch이 optimizer 1 step입니다. 검증 손실이 가장 낮았던 epoch의 가중치로 채점합니다.

## 학습 구간의 문제 번호를 가리는 까닭

12월 3일 묶음의 개론 검증 구간 646행 가운데 576행은 이번 문제가 학습 구간의 번호표에 없어서 문제 번호가 `<UNK>`로 들어옵니다. 이력에 들어가는 지난 문제도 검증 구간에서는 18,816자리 가운데 14,040자리가 `<UNK>`입니다. 학습 구간에서는 이번 문제가 3,647행 가운데 118행, 지난 문제가 112,733자리 가운데 3,210자리만 `<UNK>`입니다.

문제 번호를 가리지 않고 학습하면 모델은 문제 번호가 있는 입력으로 배우고, 문제 번호가 거의 없는 입력으로 채점받습니다. 2026년 12월 7일에 운영자 맥에서 세 모델을 시드 42·43·44로 학습해 보니, 가리지 않았을 때는 검증 ROC-AUC가 9번 가운데 7번 0.5보다 낮았습니다(0.37~0.56). 문항의 30%를 가렸을 때는 9번 모두 0.55~0.66이었고, 검증 로그 손실도 0.54~0.59에서 0.51~0.53으로 내려갔습니다. 30%는 이 비교에서 확인한 값이고, 다른 비율과는 아직 충분히 비교하지 않았습니다.

`--hide-rate`는 학습 구간의 행에만 적용합니다. `learning_server.input_example.hide_questions()`가 번호표에 있는 문항 가운데 그 비율만큼을 골라 이번 문제와 지난 풀이 양쪽에서 문제 번호를 `<UNK>`로 바꿉니다. 개념과 정오답 이력은 남습니다. 어느 문항을 가릴지는 `--seed`로 정해집니다.

## 내 모델을 공통 순서로 돌리기

각자 폴더의 학습 스크립트는 함수 두 개를 만들어 `run()`에 넘깁니다. `build(vocabulary, conditions)`는 모델을 만들고, `to_inputs(raw, device)`는 공통 입력 배열을 그 모델의 입력으로 바꿉니다.

```python
from experiments.common import conditions as common_conditions
from experiments.common.run import parser, run


def build(vocabulary, conditions):
    return MyModel(len(vocabulary["questions"]), len(vocabulary["concepts"]), dropout=conditions.dropout)


def to_inputs(raw, device):
    return {key: value.to(device) for key, value in my_tensors(raw).items()}


def main():
    args = parser("내 모델을 공통 조건으로 학습합니다.").parse_args()
    outcome = run("my-model", build, to_inputs, common_conditions.from_args(args))
```

`run()`은 시드를 넣고 모델을 만든 다음, 같은 시드를 다시 넣고 학습합니다. 돌려주는 값에는 학습한 모델(`model`), epoch별 기록(`history`), 최적 epoch(`best_epoch`), 검증 구간의 정답 확률(`probabilities`), 공통 채점 결과(`result`)가 들어 있습니다. 폴더마다 필요한 분석과 그림은 이 값을 받아 각자 스크립트에서 이어서 합니다. 다른 기준 확률은 `scoring.threshold_rows(outcome["probabilities"], outcome["validation"]["targets"], thresholds=(0.5, 0.8))`처럼 본인 스크립트에서 셉니다.

학습 루프 자체를 바꾸는 실험(미니배치, 다른 손실)은 본인 폴더에 따로 구현하고, 자료 읽기(`data.load_split`)와 채점(`scoring.score`)은 이 폴더의 함수를 그대로 씁니다.

## 출력 읽기

실행하면 조건, 행 수, 최적 epoch과 종료 epoch, 공통 채점 표, 처음 보는 문제 표, 기준 확률 표가 차례로 나옵니다. 조건 줄의 `dataset`에는 전체 경로가 아니라 묶음 폴더 이름만 나옵니다. 기준 확률 표는 정답 확률이 기준보다 낮은 행을 오답으로 예측했다고 보고, 실제 오답 가운데 몇 건과 실제 정답 가운데 몇 건이 그렇게 됐는지 셉니다.

```text
기준 확률 | 오답 중 오답으로 예측 | 정답 중 오답으로 예측
0.60 | 137건 중 8건 | 509건 중 30건
```

공통 코드의 동작은 torch가 설치된 환경에서 아래 명령으로 확인합니다.

```bash
python -m unittest experiments.common.test_common
```
