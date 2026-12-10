# kimjs85529_a11y - LSTM + Time Gap 실험 기록

> **2026-12-07 최신 안내**: `train_compare_intro.py`는 [공통 코드](../common/README.md)로 두 모델을 차례로 학습하고 채점한다. 기본 자료는 `common-input-f8-ai-20261203`이며 학습 문항의 30%를 `<UNK>`로 가린다. 현재 실행 방법은 아래 실행 방법 10절, 신규 실험 결과는 결과와 오류 사례 15절을 참고한다. 11월 18일·30일 자료의 실험 기록은 당시 코드와 조건에 대한 기록으로 유지한다. 이전 가중치 재채점 및 기존 자료 건수 고정 검사는 공통 코드 전환 시 제거되었다. 이전 실험을 그대로 재현하려면 당시 코드와 자료를 사용해야 한다.

- **담당 모델:** LSTM + 풀이 간격(Time Gap)
- **담당 이슈:** https://github.com/WaterMinCho/programming-study/issues/121
- **기본 LSTM 참고 PR:** https://github.com/WaterMinCho/programming-study/pull/226
- **이전 입력 확인 PR:** https://github.com/WaterMinCho/programming-study/pull/158
- **관련 PR:** https://github.com/WaterMinCho/programming-study/pull/319
- **실험 구현 브랜치:** `model/kimjs85529_a11y_timegap_lstm`
- **학습·평가 브랜치:** `model/kimjs85529_a11y_timegap_evaluation`
- **전처리·기능 검증일:** 2026-11-22
- **학습·평가 검증일:** 2026-11-24
- **추가 검증일:** 2026-11-25
- **개론 재학습 및 리뷰 대응 검증일:** 2026-12-07
- **개론 재학습 PR:** https://github.com/WaterMinCho/programming-study/pull/425
- **개론 재학습 브랜치:** `model/kimjs85529-a11y-intro-training`
- **공통 학습 실험 브랜치:** `model/kimjs85529-a11y-common-training`
- **공통 코드 도입 PR:** https://github.com/WaterMinCho/programming-study/pull/431
- **신규 공통 학습 검증일:** 2026-12-07

## 예측할 값과 모델을 고른 이유

기본 LSTM이 사용하는 과거 문제 ID, 개념, 정오답 및 현재 문제 정보에 풀이 간격(Time Gap)을 추가하여 다음 문제의 정답 확률을 예측하도록 모델을 구현했다.

목적은 동일한 기본 LSTM 구조에서 시간 정보 추가 여부에 따른 예측 성능 차이를 비교하는 것이다.

시간 특성은 `[gap_log, gap_known]`으로 구성한다.

- `gap_log`: 마지막 풀이 후 경과 시간(초)을 일 단위로 변환하고 `log1p()`를 적용한 값
- `gap_known`: 시간 확인 여부를 나타내는 0.0 또는 1.0

시간 미확인 상태 `[0.0, 0.0]`과 실제 0초 간격 `[0.0, 1.0]`을 구분한다.

SmallLSTM을 기반으로 TimeGapLSTM을 구현하고, 실제 Recorded AI 데이터로 두 모델의 학습·Validation·Test 평가, 공식 Validation 채점 및 과적합 분석을 수행했다. 공식 채점에서 표본 수 부족 경고가 출력되었으므로 모델의 우열을 확정하지 않는다.

## 직접 구현한 부분

| 파일 | 역할 |
|---|---|
| `inspect_gaps.py` | Time Gap 개별 전처리, PyTorch 배치 연산, 장치 및 시드 설정 |
| `test_gaps.py` | 시간 전처리 테스트 10개 및 실제 데이터 검증 |
| `model.py` | 기본 LSTM 상속, 시간 특성 연결 및 공통 가중치 복사 |
| `test_data_model.py` | 기본 모델 비교, 시간 특성 적용, 역전파, 실제 데이터 순전파, 저장·복원 검증 |
| `train_compare.py` | SmallLSTM과 TimeGapLSTM 동일 조건 학습, Early Stopping, 학습 기록·최적 가중치 저장, 공통 Validation 채점 및 결과 자동 저장 |
| `test_compare.py` | 저장된 모델의 Validation·Test 평가, 공식 채점용 예측 CSV 생성, 과적합 분석 및 그래프 출력 |
| `train_compare_intro.py` | 공통 학습 순서로 SmallLSTM·TimeGapLSTM 학습 및 채점, Seed별 가중치·이력·학습 곡선 저장 (이전 방식은 14절 기록 참고) |
| `analyze_time_features.py` | 공통 데이터 로딩 및 기존 `make_model_inputs()`를 사용한 Train·Validation 시간 특성 통계 분석 |
| `compare_prediction_example.py` | 저장된 별도 예측 CSV와 원본 데이터의 풀이별 비교 |
| `README.md` | 실행 환경, 검증 방법, 학습·채점 결과 및 제한 사항 |

### 1. 기본 LSTM과의 관계

팀원 `michae18`의 `SmallLSTM` 모델을 상속하여 `TimeGapLSTM`을 구현했다.

- 기본 모델 경로: `experiments/michae18/model.py`
- 기본 모델 원본 전체 커밋 SHA: `1b95b0c6a45627ffde19afb7e60ff564b94c7254`
- **학습에 사용한 기본 모델 참고 커밋 SHA:** `ae1d76a9834b8a43bdcd9632a515275f25d61fc6`
- 기본 모델 참고 PR: https://github.com/WaterMinCho/programming-study/pull/226
- 기본 LSTM의 Embedding, LSTM 및 `encode_history()` 구조 유지
- 최종 Linear 계층에 시간 특성 `[gap_log, gap_known]` 두 개 추가

`copy_baseline_weights()`를 이용하여 기본 LSTM의 공통 가중치를 복사하고 시간 특성 가중치를 0으로 초기화했다.

동일한 입력에서 기본 LSTM과 TimeGapLSTM의 초기 Logit 일치를 확인했다. 비교 실험은 팀원의 `SmallLSTM` 클래스와 Dropout(p=0.2) 구조를 사용하되, 팀원의 학습된 가중치를 재사용하지 않고 `train_compare.py`로 두 모델을 각각 학습했다.

TimeGapLSTM은 LSTM 상태·현재 문제 벡터·시간 특성 `[gap_log, gap_known]`을 결합한 `combined`에 `self.dropout(combined)`을 적용한 후 최종 Linear 계층에 전달한다. 기존 SmallLSTM의 Dropout 적용 위치를 유지해 비교 구조를 맞춘 설정이지만, 학습 모드에서는 시간 특성 두 칸도 각각 무작위로 0이 될 수 있다. 이로 인해 확인된 시간 입력에서 `gap_known`만 0이 되거나 시간 특성이 소실되는 등 원본 데이터와 다른 조합이 생길 수 있다. PyTorch Dropout은 남은 값도 학습 중 `1/(1-p)`로 스케일하므로, 시간 특성의 값 자체가 달라질 수도 있다. 평가 모드(`model.eval()`)에서는 Dropout이 적용되지 않는다. 따라서 시간 신호의 학습 중 교란이 성능 비교에 영향을 줄 가능성을 실험 해석의 한계로 고려한다.

TimeGapLSTM의 최종 입력에는 시간 특성 두 칸이 추가되므로, 공통 가중치를 복사하고 시간 특성 가중치를 0으로 초기화하더라도 동일한 Seed의 학습 모드에서 Dropout 마스크가 달라질 수 있다. 이를 제외한 초기 출력 비교를 위해 별도의 로컬 검증 코드에서 두 모델의 Dropout 확률을 0으로 설정했다. 기존 모델 구조 및 실제 학습의 Dropout(p=0.2)은 유지했다.

기본 LSTM의 SHA는 다음 명령으로 확인했다.

```powershell
git log -1 --format=%H -- experiments/michae18/model.py
```

확인 결과:

```text
1b95b0c6a45627ffde19afb7e60ff564b94c7254
```

### 2. 풀이 간격 선택 정책 및 UNK 제외 이유

현재 문제에 포함된 개념 중 시간 정보가 확인된 **등록 개념의 최단 풀이 간격 하나**를 Time Gap 특성으로 사용한다.

시간 선택 과정에서 PAD(개념 ID 0)와 UNK(개념 ID 1)는 제외한다.

PAD는 실제 개념이 아닌 패딩이므로 풀이 간격 계산에 사용할 수 없다.

UNK는 Vocabulary에 등록되지 않은 여러 개념이 하나의 ID로 통합되어 표현되는 값이다. 따라서 UNK에 기록된 마지막 풀이 시각이 현재 문제의 특정 개념을 마지막으로 풀이한 시각이라고 보장할 수 없다.

예를 들어 서로 다른 미등록 개념 A와 B가 모두 UNK로 표현된다면, A의 풀이 기록이 B의 마지막 풀이 시각으로 잘못 해석될 가능성이 있다.

이러한 부정확한 시간 정보가 모델에 입력되는 것을 방지하기 위해, 정확한 개념 대응이 가능한 등록 개념의 시간 정보만 사용하도록 구현했다.

다만 UNK를 제외하면 다음과 같은 한계가 발생한다.

- 현재 문제에 UNK만 포함되어 있고 UNK의 시간 정보가 확인되더라도, 등록 개념의 확인 가능한 시간이 없다면 `[gap_log, gap_known] = [0.0, 0.0]`을 반환한다.
- 이 경우 원본 시간 정보가 실제로 없는 기록과 UNK 제외 정책으로 시간 정보를 사용하지 못한 기록이 모델에서 동일한 시간 입력으로 표현된다.
- 실제 v8 Recorded 데이터의 AI 트랙을 확인한 결과, Train 953건에서는 UNK가 포함된 기록이 0건이었으며, Validation 299건에서는 12건, Test 260건에서는 39건으로 확인되었다. 이 중 UNK의 시간은 확인되었지만 등록 개념의 시간은 확인되지 않아 `[gap_log, gap_known] = [0.0, 0.0]`으로 처리된 기록은 Validation 6건, Test 6건이었다. 따라서 Train의 시간 미확인 196건은 UNK 제외 정책의 영향을 받지 않았으며, Validation과 Test에서는 일부 시간 정보가 제외되었음을 확인했다.

UNK 제외 정책은 `test_gaps.py`의 테스트 7에서 인공 입력을 사용하여 확인했다.

UNK의 간격이 등록 개념보다 짧더라도 UNK를 제외하고, 등록 개념 중 확인된 최단 풀이 간격을 선택하는지 검증했다.

### 3. 시간 특성 생성

선택된 풀이 간격은 다음 식으로 변환한다.

```python
gap_days = gap_seconds / 86400.0
gap_log = math.log1p(gap_days)
```

시간이 확인되지 않으면 `[0.0, 0.0]`을 사용한다.

실제 0초 간격이 확인되면 `[0.0, 1.0]`을 사용한다.

개별 전처리에서는 두 값을 Python float로 반환하며, PyTorch 배치 전처리에서는 `(batch_size, 2)` 형태의 `torch.float32` 텐서를 생성한다.

## 실행 조건

아래 실행 조건은 2026-11-22~25의 `common-input-f8-20261118` 실험 기록이다. 2026-12-07의 11월 30일 묶음 실험은 결과와 오류 사례 14절, 12월 3일 묶음의 공통 학습 실험은 15절에 기록한다.

| 항목 | 실제 사용한 값 |
|---|---|
| 본인 Fork | `kimjs85529-a11y/programming-study` |
| 전처리·모델 구현 브랜치 | `model/kimjs85529_a11y_timegap_lstm` |
| 학습·평가 브랜치 | `model/kimjs85529_a11y_timegap_evaluation` |
| 최초 구현 작업 전체 커밋 SHA | `187d7ba4a39fbb602a023bcb49623f656f97df1d` |
| 전처리·모델 구현 당시 공통 main 전체 SHA | `6e6327b964778fddfdae5fd19c61bed51d67e742` |
| 2026-11-24 확인한 `main` 및 `origin/main` | `1b896bb4f25899daf07eb9d277c19b9fa3481642` |
| **학습·평가에 사용한 참고 모델 커밋 SHA** | `ae1d76a9834b8a43bdcd9632a515275f25d61fc6` |
| 기본 LSTM 원본 전체 커밋 SHA | `1b95b0c6a45627ffde19afb7e60ff564b94c7254` |
| `manifest.json` SHA-256 | 비공개 관리, 현재 README에 미기재 |
| 데이터 버전 | `features_version: 8` |
| 데이터 묶음 | `common-input-f8-20261118` |
| 자료 종류 | 실제 수집 자료(Recorded) |
| `question_min_count` | 사용 데이터의 `manifest.json`에 항목 없음 (값 확인 불가) |
| 변형 행 제외 여부 | 공식 Validation 채점 출력에서 끼운 변형 0건; 다른 분할의 제외 설정은 미확인 |
| 트랙 / 분할 | `ai` / Train·Validation·Test |
| 데이터 분할 크기 | Train 953건 / Validation 299건 / Test 260건 |
| 학습 방식 | Full Batch(Train 953, Validation 299) |
| Optimizer / 손실함수 | Adam(lr 0.001, weight_decay 0.001) / BCEWithLogitsLoss |
| Dropout / Early Stopping | p=0.2 (`combined` 전체, 시간 특성 포함) / 최대 500 Epoch, patience 20 |
| 실제 데이터 수 | 953건 |
| 입력 확인 표본 | 무작위 4건, Seed 42 |
| `test_gaps.py` 실제 데이터 검증 배치 크기 | 32 |
| `test_data_model.py` 실제 데이터 순전파 방식 | Full Batch(953건) |
| 과거 이력 길이 | 32 |
| 모델 초기화 Seed | 42 |
| Embedding 차원 | 16 |
| LSTM Hidden 차원 | 16 |
| 문제 Vocabulary 크기 | 146 |
| 개념 Vocabulary 크기 | 235 |
| 기본 LSTM 파라미터 | 19,884개 |
| TimeGapLSTM 파라미터 | 19,886개 |
| 추가된 파라미터 | 2개 |
| Python | 3.13.5 |
| PyTorch | 2.14.1+cpu |
| 운영체제 | Windows |
| 검증 장치 | CPU |

실제 데이터 경로:

```text
C:\study-data\common-input-f8-20261118\recorded
```

실제 데이터는 Git 저장소 외부에서 관리하며 공개 PR에는 포함하지 않는다.


### 모델 파라미터 수 확인

실제 AI Train 데이터의 Vocabulary를 이용하여 두 모델의 파라미터 수를 비교했다.

```python
rows, vocabulary = load(
    str(DATASET_PATH),
    TRACK,
    SPLIT,
)

num_questions = len(vocabulary["questions"])
num_concepts = len(vocabulary["concepts"])

baseline = SmallLSTM(
    num_questions=num_questions,
    num_concepts=num_concepts,
)

timegap = TimeGapLSTM(
    num_questions=num_questions,
    num_concepts=num_concepts,
)

baseline_params = sum(
    p.numel() for p in baseline.parameters()
)

timegap_params = sum(
    p.numel() for p in timegap.parameters()
)
```

실제 실행 결과:

```text
Track: ai
Split: train
전체 데이터: 953
문제 Vocabulary: 146
개념 Vocabulary: 235
기본 LSTM 파라미터: 19884
TimeGapLSTM 파라미터: 19886
파라미터 증가량: 2
```

동일한 Vocabulary와 기본 모델 설정에서 시간 특성 두 개를 추가한 결과, 파라미터 수가 정확히 2개 증가했다.

참고로 인공 테스트 설정(문제 10개, 개념 4개)에서는 기본 LSTM 2,693개, TimeGapLSTM 2,695개로 확인했다.

## 다른 사람이 실행할 방법

저장소 루트 `C:\programming-study`에서 실행한다.

아래 1~8절은 2026-11-22~25 당시의 데이터 및 경로를 기준으로 작성한 실행 기록이다. PR #425 당시의 실행 방법은 9절 및 결과와 오류 사례 14절, 최신 공통 학습 실행 방법은 10절 및 결과와 오류 사례 15절을 참고한다. 과거 명령은 당시 코드 및 데이터 기준이며 최신 코드의 결과를 보장하지 않는다.

실제 데이터 검증을 위해서는 공통 v8 Recorded 데이터와 프로젝트 의존성이 준비되어 있어야 한다.

### 1. 실행 환경 확인

```powershell
cd C:\programming-study

python --version
python -c "import torch; print(torch.__version__)"
```

### 2. 시간 전처리 확인

```powershell
python -m experiments.kimjs85529_a11y.inspect_gaps
```

실제 AI Train 전체 데이터 953건 중 Seed 42로 무작위 4건을 선택하여 시간 특성 생성 결과를 확인한다.

이 실행 예제에서는 배치 크기 4를 사용하며, 실제 데이터 전체 검증에서는 배치 크기 32를 사용한다.

### 3. 시간 전처리 테스트

```powershell
python -m experiments.kimjs85529_a11y.test_gaps
```

시간 미확인, 실제 0초, 최단 간격 선택, UNK 제외, 자료형, 개별·배치 연산 및 대량 입력 처리 등을 검증한다.

### 4. 모델 기능 테스트

```powershell
python -m experiments.kimjs85529_a11y.test_data_model
```

또는 저장소 루트에서 직접 실행할 수 있다.

```powershell
python experiments\kimjs85529_a11y\test_data_model.py
```

기본 LSTM과 초기 출력 비교, 시간 특성 적용, 빈 이력 및 패딩, 역전파, 실제 데이터 순전파, 모델 저장·복원 등을 확인한다.

Dropout을 비활성화한 학습 모드의 초기 출력 비교는 별도의 로컬 코드로 수행했다. 해당 파일은 공개 PR에 포함하지 않으며, 저장소 루트에서 아래 PowerShell 명령으로 동일한 검증 코드를 실행할 수 있다.

```powershell
@'
import torch

from experiments.michae18.model import SmallLSTM
from experiments.kimjs85529_a11y.model import (
    TimeGapLSTM,
    copy_baseline_weights,
)


def main():
    torch.manual_seed(42)

    num_questions = 10
    num_concepts = 4

    baseline = SmallLSTM(num_questions, num_concepts)
    timegap = TimeGapLSTM(num_questions, num_concepts)

    # 공통 가중치를 복사하고 시간 특성 가중치는 0으로 설정
    copy_baseline_weights(baseline, timegap)

    # 두 모델의 Dropout만 비활성화
    baseline.dropout.p = 0.0
    timegap.dropout.p = 0.0

    # 동일한 입력 데이터
    inputs = {
        "questions": torch.tensor([
            [1, 2, 0],
            [3, 0, 0],
        ], dtype=torch.long),
        "concepts": torch.tensor([
            [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 0]],
            [[0, 0, 1, 0], [0, 0, 0, 0], [0, 0, 0, 0]],
        ], dtype=torch.float32),
        "results": torch.tensor([
            [1, 0, 0],
            [0, 0, 0],
        ], dtype=torch.float32),
        "lengths": torch.tensor([2, 1], dtype=torch.long),
        "query_question": torch.tensor(
            [4, 5], dtype=torch.long
        ),
        "query_concepts": torch.tensor([
            [1, 0, 0, 0],
            [0, 1, 0, 0],
        ], dtype=torch.float32),
        "time_features": torch.tensor([
            [0.6931472, 1.0],
            [2.3978953, 1.0],
        ], dtype=torch.float32),
    }

    # 학습 모드에서도 Dropout이 꺼진 상태로 비교
    baseline.train()
    timegap.train()

    with torch.no_grad():
        baseline_output = baseline(inputs)
        timegap_output = timegap(inputs)

    difference = (
        baseline_output - timegap_output
    ).abs()

    print("===== Dropout 비활성화 비교 =====")
    print("SmallLSTM 출력:", baseline_output)
    print("TimeGapLSTM 출력:", timegap_output)
    print("최대 출력 차이:", difference.max().item())

    assert torch.allclose(
        baseline_output,
        timegap_output,
        atol=1e-6,
        rtol=1e-6,
    ), "Dropout을 비활성화했지만 두 모델의 출력이 다릅니다."

    print("통과: Dropout 비활성화 시 두 모델의 출력 일치")


if __name__ == "__main__":
    main()
'@ | python -
```

이 코드는 테스트에서 생성한 두 모델 객체의 Dropout만 비활성화하며, 기존 모델 및 학습 설정을 변경하지 않는다.

### 5. 실제 데이터 학습 및 비교

`train_compare.py`로 SmallLSTM과 TimeGapLSTM을 동일한 조건에서 학습했다. 아래 명령은 재현용이며, 재실행하면 `comparison_results/`의 기존 체크포인트와 학습 이력을 덮어쓴다.

```powershell
python -m experiments.kimjs85529_a11y.train_compare
```

학습 데이터는 Recorded AI Train 953건, Validation 299건이며 Full Batch와 Seed 42를 사용했다. 최적 Validation Loss 기준의 모델 가중치 및 학습 이력을 `comparison_results/`에 저장하였다.

2026-11-25 공통 채점 모듈을 적용한 후에는 위 학습 명령만으로 두 모델의 최적 가중치를 복원하여 Validation 정답 확률을 계산하고, [공통 검증 채점기](../../docs/LEARNING_STARTER.md#공통-검증-채점기)의 `score_validation()`과 `render()`를 통해 공식 채점 결과를 출력·저장한다. 별도의 예측 CSV 생성 및 채점 명령은 필수 과정이 아니다.

2026-11-25 당시에는 `output_root`를 지정하지 않아 공통 기본 경로인 `.local/validation-results/<날짜>/<모델명>-<날짜>-v<번호>/`를 사용한다. 이번 실행에서 생성된 경로는 다음과 같다.

```text
.local/validation-results/2026-11-25/
    small-lstm-retrained-2026-11-25-v1/
        predictions.csv
        score.json
    timegap-lstm-2026-11-25-v1/
        predictions.csv
        score.json
```

공통 모듈의 파일명은 두 모델 모두 `predictions.csv`, `score.json`으로 동일하지만 저장 폴더와 CSV·JSON의 모델 식별자는 서로 다르다. 재학습 SmallLSTM에는 `small-lstm-retrained`를 사용하여 #352의 `small-lstm`과 구분한다. 날짜와 버전 번호는 공통 모듈이 부여한다.

### 6. 저장된 모델 평가·과적합 분석

```powershell
# 기존 최적 모델로 Validation 평가 후 과적합 분석표 및 그래프 출력
python -m experiments.kimjs85529_a11y.test_compare

# Validation 평가 후 그래프 출력
python -m experiments.kimjs85529_a11y.test_compare --split validation

# Test 평가 후 그래프 출력
python -m experiments.kimjs85529_a11y.test_compare --split test

# 저장된 학습 이력으로 과적합 분석 및 그래프만 출력
python -m experiments.kimjs85529_a11y.test_compare --analyze-overfitting
```

`test_compare.py`는 모듈 실행과 파일 직접 실행 모두를 지원하도록 프로젝트 루트를 `sys.path`에 추가한다. 기본 실행 시 평가 종료 후 과적합 분석 결과를 출력하고 `SmallLSTM_overfitting.png`, `TimeGapLSTM_overfitting.png`를 저장한다. 2026-11-24 실행에서는 두 파일의 저장과 분석 완료를 확인했다. GUI 창의 실제 표시 여부는 로그만으로 확인되지 않는다.

2026-11-25에는 `--split` 기본값을 `validation`으로 변경했다. 옵션 없이 실행하면 Validation 299건을 평가하고 `validation_comparison.csv`를 저장하며, `--split test`를 명시한 경우에만 Test 260건을 평가하고 `test_comparison.csv`를 저장한다. 평소 실험 설정 확인에는 Validation을 사용하고 Test 점수를 보고 학습 설정을 반복적으로 선택하지 않는다.

### 7. 공식 Validation 채점용 예측 파일 생성

아래는 기존 체크포인트를 재학습하지 않고 별도로 예측 파일을 생성하는 방법이다. 학습과 함께 공식 채점을 실행할 때는 5절의 공통 채점 방식을 사용한다.

```powershell
python -m experiments.kimjs85529_a11y.test_compare --split validation --export-predictions
```

2026-11-25 당시 예측 파일은 저장소 외부 `C:\study-data\model-predictions`에 `small-lstm-retrained-validation.csv`, `timegap-lstm-validation.csv` 이름으로 생성한다. CSV 열은 `event_id,probability,model_version`이며 기존 파일이 존재하면 덮어쓰지 않고 `FileExistsError`가 발생한다.

#351에서 재학습한 SmallLSTM의 `model_version`은 `small-lstm-retrained-v1`으로 변경하여 #352의 `small-lstm-v1`과 구분한다. TimeGapLSTM은 기존 `timegap-lstm-v1`을 유지한다.

2026-11-25 예측 CSV를 다시 생성하고 내부 모델 식별자 및 예측 수를 확인했다.

```powershell
Import-Csv "C:\study-data\model-predictions\small-lstm-retrained-validation.csv" | Group-Object model_version | Select-Object Name, Count

Import-Csv "C:\study-data\model-predictions\timegap-lstm-validation.csv" | Group-Object model_version | Select-Object Name, Count
```

```text
Name                    Count
----                    -----
small-lstm-retrained-v1   299

Name            Count
----            -----
timegap-lstm-v1   299
```

### 8. 공식 `learning_server.score` 실행

이미 만든 예측 CSV는 아래 명령으로 채점한다. 학습 코드에서 Validation 예측과 점수를 바로 저장할 때는 [공통 검증 채점기](../../docs/LEARNING_STARTER.md#공통-검증-채점기)의 `score_validation()`을 사용하도록 적용했다.

```powershell
python -m learning_server.score --dataset C:\study-data\common-input-f8-20261118\recorded --track ai --predictions C:\study-data\model-predictions\small-lstm-retrained-validation.csv --out C:\study-data\model-predictions\small-lstm-retrained-validation-score.json

python -m learning_server.score --dataset C:\study-data\common-input-f8-20261118\recorded --track ai --predictions C:\study-data\model-predictions\timegap-lstm-validation.csv --out C:\study-data\model-predictions\timegap-lstm-validation-score.json
```

기존 파일명(`small-lstm-validation.csv`, `timegap-lstm-validation.csv`)으로 Validation 공식 채점을 완료하였다. 위 명령은 변경된 예측 CSV의 재채점용이며, 2026-11-25에 별도로 생성한 기존 방식의 CSV에 대한 공식 재채점은 수행하지 않았다. 이후 공통 채점 모듈로 새 예측 CSV를 생성하고 공식 Validation 채점을 완료했다. 아래 공식 채점 원문은 2026-11-25 공통 모듈 실행 결과로 갱신했으며, 기존 실행과 표시된 평가 수치가 일치한다. `--split` 생략 시 Validation 구간이며, 공식 Test 채점은 아직 수행하지 않았다. 생성된 원자료, 체크포인트, 개별 예측 CSV, 점수 JSON은 GitHub에 공개하지 않는다.

### 9. 추가 데이터 학습 및 개론 재학습 실행 (2026-12-07)

PR #425의 수정 코드로 Google Colab(Tesla T4)에서 저장소 루트 `/content/programming-study`로 이동한 후 다음 두 명령을 순서대로 실행했다.

```bash
python -u -m experiments.kimjs85529_a11y.train_compare
python -u -m experiments.kimjs85529_a11y.train_compare_intro
```

첫 번째 명령으로 전체 Train 데이터에서 학습한 두 모델의 최적 가중치를 새로 생성하고 전체 Validation을 공식 채점한다. 두 번째 명령은 해당 가중치를 읽어 개론 Validation에서 기존 모델을 평가하고, 개론 Train으로 별도 재학습한 두 모델을 같은 개론 Validation에서 평가한다. 첫 번째 명령을 먼저 실행해야 하며, 재실행 시 학습 결과 파일을 덮어쓸 수 있다.

PR #425 당시 데이터 경로는 `study-data/common-input-f8-ai-addition-20261130/recorded`이며, 데이터 묶음 폴더 바로 아래의 `comparison_results`, `comparison_results_intro_weight3_patience50`, `model-predictions`를 사용한다. 실제 데이터는 저장소 외부에서 관리한다.

`test_compare.py`의 별도 CSV 내보내기와 `compare_prediction_example.py`는 동일한 `model-predictions` 경로의 평면 CSV 파일을 사용한다. 공통 채점기가 생성하는 모델별 하위 폴더의 `predictions.csv`와는 별도이므로, 비교 스크립트를 실행하려면 필요한 별도 예측 CSV를 먼저 생성해야 한다. 이번 추가 검증에서는 두 학습 스크립트를 실행했으며 별도 CSV 내보내기 및 예측 비교 스크립트는 재실행하지 않았다.

### 10. 신규 공통 학습 실행 (2026-12-07, 12월 3일 묶음)

저장소 옆 `study-data/common-input-f8-ai-20261203/recorded`에 신규 Recorded 자료를 준비한다. Windows에서 실행한 검증 명령은 다음과 같다.

```powershell
cd C:\programming-study
python -m learning_server.sample check --dataset ../study-data/common-input-f8-ai-20261203/recorded
python -m experiments.kimjs85529_a11y.train_compare_intro --help
python -m experiments.kimjs85529_a11y.inspect_gaps
python -m experiments.kimjs85529_a11y.test_gaps
python -m experiments.kimjs85529_a11y.test_data_model
python -m experiments.kimjs85529_a11y.analyze_time_features
python -m unittest experiments.common.test_common -v
```

Google Colab(Tesla T4)에서 최신 공통 main을 복제하고 변경한 담당 파일 4개를 반영한 뒤 신규 자료를 검증하고 다음 명령으로 학습했다(Colab 셀에서는 명령 앞에 `!`를 붙임).

```bash
cd /content/programming-study
python -u -m experiments.kimjs85529_a11y.train_compare_intro --seed 42
python -u -m experiments.kimjs85529_a11y.train_compare_intro --seed 43
python -u -m experiments.kimjs85529_a11y.train_compare_intro --seed 44
```

각 명령은 두 모델을 차례로 학습하고 공식 Validation 채점 및 기준 확률별 오답 집계를 수행한다. 기존 전체 학습 가중치는 필요하지 않다. 조건 변경은 공통 파일을 수정하지 않고 실행 옵션으로 전달한다. 같은 Seed로 재실행하면 Seed별 학습 결과를 덮어쓸 수 있다. 공식 채점 결과는 별도 버전 폴더에 저장된다. 기존 `train_compare.py`, `test_compare.py`, `compare_prediction_example.py`, `test_data_model.py`는 `model.DATASET_PATH`를 import하므로 `model.py`의 경로 변경에 따라 기본 자료도 12월 3일 묶음으로 바뀌었다. 기존 학습·평가 스크립트는 해당 묶음의 `comparison_results` 및 `model-predictions`를 사용한다. `test_compare.py`는 `comparison_results/SmallLSTM_best.pt`, `TimeGapLSTM_best.pt` 및 학습 이력을 찾으므로 신규 `comparison_results_common/seed-N` 결과를 자동으로 읽지 않는다. 9절은 당시 코드와 자료로 재현하는 방법이며, 최신 코드에서 그대로 실행하면 동일한 실험이 되지 않는다.

리뷰 대응으로 다음 명령을 실행하여 기존 결과 경로를 확인했다.

```powershell
python -m experiments.kimjs85529_a11y.test_compare --analyze-overfitting
```

```text
FileNotFoundError: 학습 기록 파일이 없습니다: C:\study-data\common-input-f8-ai-20261203\comparison_results\SmallLSTM_history.csv
```

기존 경로의 학습 이력이 없어 과적합 분석이 중단되었음을 확인했다. 신규 Seed별 결과와 기존 결과 경로는 구분하며, 기존 스크립트의 저장 경로를 변경하거나 재학습하지 않았다.

## 결과와 오류 사례

### 1. 시간 전처리 테스트 재검증

2026-11-22에 전처리·모델 구현 커밋 `187d7ba4a39fbb602a023bcb49623f656f97df1d`의 코드를 기준으로 시간 전처리 테스트를 실행했다.

재검증에는 `model/kimjs85529_a11y_timegap_lstm` 브랜치의 위 커밋을 사용했다.

브랜치와 커밋을 확인하고 전처리 파일 두 개의 변경 내역을 비교했다.

```powershell
cd C:\programming-study

git branch --show-current
git rev-parse HEAD

git diff 187d7ba4a39fbb602a023bcb49623f656f97df1d -- experiments/kimjs85529_a11y/inspect_gaps.py experiments/kimjs85529_a11y/test_gaps.py
```

`git diff`에서 아무 내용도 출력되지 않았으며, `inspect_gaps.py`와 `test_gaps.py`가 해당 커밋 대비 변경되지 않았음을 확인했다.

이후 다음 명령으로 시간 전처리 테스트를 재실행했다.

```powershell
python -m experiments.kimjs85529_a11y.test_gaps
```

실제 실행 결과:

```text
===== 테스트 1. 시간 확인 가능 =====
통과: [0.6931471805599453, 1.0]

===== 테스트 2. 시간 미확인 =====
통과: [0.0, 0.0]

===== 테스트 3. 실제 0초 =====
실제 0초: [0.0, 1.0]

===== 테스트 4. 다른 개념 제외 및 개념 없음 =====
통과: 관련 없는 개념 제외 및 개념 없음 [0.0, 0.0]

===== 테스트 5. 다중 개념의 최단 간격 =====
통과: 확인된 가장 짧은 시간 하나만 선택

===== 테스트 6. 실제 자료의 빈 이력 =====
실제 AI Train 전체 자료 수: 953
시간 확인 가능: 757
시간 미확인: 196
개별·배치 결과 전체 비교 통과
통과: 실제 빈 이력의 lengths=0, mask=False 및 시간 입력 일치
실제 AI Train 빈 이력 레코드 수: 3
빈 이력 중 observed_history의 last_at 보유 레코드 수: 0
빈 이력 중 이번 문제의 시간 확인 가능 레코드 수: 0
<UNK> 포함 + 등록 개념 시간 확인 레코드 수: 0
그중 <UNK>가 등록 개념보다 짧아 선택될 수 있는 레코드 수: 0

===== 테스트 7. UNK 시간 혼합 방지 =====
통과: UNK 시간을 제외하고 등록 개념 중 최단 간격 선택
통과: UNK만 있거나 등록 개념의 시간이 미확인이면 [0.0, 0.0]

===== 테스트 8. 시간 특성 자료형 =====
통과: 두 값 모두 Python float

===== 테스트 9. 배치 시간 특성 =====
통과: 7건 개별·배치 결과 일치

===== 테스트 10. 대량 배치 및 예외 처리 =====
통과: 10,000건, 빈 배치 및 잘못된 입력 검사

전체 테스트 확인 완료 (테스트 1~10 실행)
```

테스트 1~10이 모두 통과했으며, 실제 AI Train 데이터 953건의 개별·배치 전처리 결과가 일치했다.

- 시간 확인 가능: 757건
- 시간 미확인: 196건
- 실제 빈 이력: 3건
- 대량 배치 테스트: 10,000건 처리 통과

마지막 출력 한 줄:

```text
전체 테스트 확인 완료 (테스트 1~10 실행)
```

실제 AI Train 953건의 개별·배치 처리 결과가 일치했으며, 시간 확인 가능 757건과 미확인 196건을 확인했다.

다만 이 검증은 공통 입력으로 제공된 `query_gap_seconds`의 시간 선택 및 전처리 결과를 확인한 것이며, 원본 풀이 타임스탬프에서 경과 시간이 정확하게 생성됐는지를 독립적으로 검증한 결과는 아니다.

### 2. 시간 전처리 입력 확인

`inspect_gaps.py`에서 Seed 42로 무작위 4건을 선택한 실행 결과는 다음과 같다.

```text
===== 공통 입력 데이터 확인 (v8) =====
전체 데이터 수: 953
무작위 선택 데이터 수: 4
무작위 선택 Seed: 42
PyTorch: 설치됨
처리 방법: 개별 처리 + 배치 결과 대조
사용 장치: cpu
시간 특성 Shape: (4, 2)
시간 특성 dtype: torch.float32
시간 확인 가능: 3
시간 미확인: 1
모델 시간 입력 형식: [gap_log, gap_known]
시간 선택 및 숫자 변환 확인 완료
```

이 결과는 무작위 4건에 대한 확인이며 전체 953건의 집계와 구분한다.

### 3. 모델 기능 검증

`test_data_model.py`를 Windows CPU 환경에서 실행하여 다음 항목을 확인했다.

```text
사용 장치: cpu
통과: 기본 LSTM과 초기 출력 일치
통과: 최신 SmallLSTM Dropout(p=0.2) 적용
통과: 출력 형상·확률·빈 이력·패딩
통과: 시간 미확인/0초 구분
통과: gap_log의 출력 반영
통과: 역전파 및 가중치 갱신
통과: 실제 데이터 Full Batch 순전파 953 건
통과: 모델 저장·복원 후 출력 일치

기능 검증 완료
실제 학습 및 성능 평가는 미실행
```

검증 항목은 다음과 같다.

| 검증 항목 | 확인 내용 | 결과 |
|---|---|---|
| 기본 LSTM 비교 | 공통 가중치를 복사하고 초기 Logit 비교 | 통과 |
| Dropout 설정 | SmallLSTM의 Dropout(p=0.2) 적용 확인 | 통과 |
| 출력 형상 | 인공 입력 2건의 Logit Shape 확인 | 통과 |
| 확률 범위 | sigmoid 결과가 0~1 범위인지 확인 | 통과 |
| 빈 이력 | 이력 길이 0에서 상태 벡터 처리 확인 | 통과 |
| 패딩 | 패딩 영역 변경 전후 출력 비교 | 통과 |
| 시간 미확인/0초 | 시간 확인 특성 변경에 따른 Logit 차이 비교 | 통과 |
| gap_log 적용 | 0일과 1일 입력의 Logit 차이 비교 | 통과 |
| 역전파 | 시간 가중치 및 LSTM 기울기 생성 확인 | 통과 |
| 가중치 갱신 | SGD 1회 갱신 후 가중치 변경 확인 | 통과 |
| 실제 데이터 | AI Train 953건 Full Batch 순전파 | 통과 |
| 저장·복원 | 복원 전후 Logit 일치 확인 | 통과 |

시간 미확인 `[0.0, 0.0]`과 실제 0초 `[0.0, 1.0]`을 비교할 때 시간 가중치를 1로 설정하면 Logit 차이가 1이 되는지 확인했다.

또한 0일과 1일의 `gap_log` 차이가 `log(2)`에 해당하는지 확인했다.

이는 모델에 시간 특성이 정상적으로 연결됐다는 기능 검증이며, **이 검증 단독으로는** 실제 예측 정확도의 향상을 의미하지 않는다. 별도로 실행한 학습 및 평가 결과는 아래에 추가하였다.

`test_data_model.py`의 마지막 출력인 `실제 학습 및 성능 평가는 미실행`은 해당 기능 검증 스크립트의 실행 범위를 가리킨다. 실제 데이터 학습과 성능 평가는 각각 `train_compare.py`, `test_compare.py`에서 별도로 수행했다.

2026-11-25에는 앞의 실행 방법 4절에 기록한 별도 로컬 검증 코드로 두 모델의 공통 가중치를 복사하고 추가 시간 가중치를 0으로 초기화한 후 Dropout 확률을 0으로 설정했다. Seed 42, 문제 10개, 개념 4개의 인공 입력 2건을 사용하고 두 모델 모두 `train()` 상태에서 `torch.allclose()`로 비교했다.

실제 실행 결과:

```text
===== Dropout 비활성화 비교 =====
SmallLSTM 출력: tensor([-0.9010,  0.3926])
TimeGapLSTM 출력: tensor([-0.9010,  0.3926])
최대 출력 차이: 0.0
통과: Dropout 비활성화 시 두 모델의 출력 일치
```

이는 Dropout을 끈 상태의 초기 출력 일치에 대한 검증이며, Dropout을 끈 실제 데이터 재학습 및 성능 비교는 수행하지 않았다. 기존 학습 설정인 Dropout(p=0.2)은 유지했다.

### 4. 모델 저장·복원 검증

`torch.save(model.state_dict(), path)`를 사용해 모델 가중치를 임시 파일로 저장했다.

새로운 TimeGapLSTM 객체를 생성하고 `torch.load(..., weights_only=True)`와 `load_state_dict()`로 복원했다.

동일한 입력에 대해 복원 전후 Logit이 일치하는지 확인했다.

임시 파일은 `TemporaryDirectory()`를 사용하여 `with` 블록 종료 시 자동으로 삭제했다.

`test_data_model.py`에서 초기 모델의 저장·복원을 검사했고, `test_compare.py`에서 저장된 최적 가중치(`.pt`)를 별도의 Python 실행에서 불러와 Validation·Test 평가를 수행했다.

### 5. 기능 및 평가 재실행 검증

2026-11-24 당시 기본 평가 구간은 Test였으며 다음 명령을 실행했다.

```powershell
cd C:\programming-study
python -m experiments.kimjs85529_a11y.test_gaps
python -m experiments.kimjs85529_a11y.test_data_model
python -m experiments.kimjs85529_a11y.test_compare
```

전처리 테스트 **1~10 모두 통과**했고 `test_data_model.py`에서 **Dropout(p=0.2) 호출**, 초기 Logit 일치, 시간 특성 적용, 역전파, AI Train 953건 Full Batch 순전파, 모델 저장·복원 등이 통과했다. 통합 `test_compare.py`는 Test 260건을 평가한 뒤 과적합 분석표를 출력하고 두 그래프를 저장했으며, 최적 모델을 재학습하지 않았다.

2026-11-25에는 기본 평가 구간 변경 후 다음 명령을 실행했다.

```powershell
python -m experiments.kimjs85529_a11y.test_compare
python -m experiments.kimjs85529_a11y.test_compare --split test
python -m experiments.kimjs85529_a11y.test_compare --split validation --export-predictions
```

| 검증 항목 | 확인 결과 |
|---|---|
| 기본 평가 | `평가 구간: validation`, 299건, `validation_comparison.csv` 저장, Test 점수 미출력 |
| 명시적 Test 평가 | `평가 구간: test`, 260건, `test_comparison.csv` 저장 |
| 예측 CSV 생성 | 두 모델 각각 299건, 변경된 모델 식별자 확인 |
| 기존 모델 평가 | 기존 Validation·Test 수치와 일치, 추가 학습 없음 |

| 과적합 분석 | SmallLSTM | TimeGapLSTM |
|---|---:|---:|
| 학습 History Epoch 수 | 380 | 356 |
| 최적 Epoch | 360 | 336 |
| 종료 Epoch | 380 | 356 |
| 최적 Train Loss | 0.207787 | 0.211232 |
| 최적 Validation Loss | 0.295160 | 0.294527 |
| Train-Validation Loss 격차 | 0.087374 | 0.083295 |
| 최적 이후 Validation Loss 증가량 | +0.006673 | +0.001175 |

그래프 파일은 `comparison_results/SmallLSTM_overfitting.png`, `comparison_results/TimeGapLSTM_overfitting.png`에 저장하였다. 콘솔 종료까지 확인하였지만 화면의 그래프 창 표시 자체는 직접 확인한 근거가 아니다.

### 6. 실제 학습 및 Early Stopping 결과

동일한 Recorded AI Train 953건, Validation 299건에 대해 Full Batch 학습을 진행했다. Seed 42, Adam(lr 0.001, weight_decay 0.001), BCEWithLogitsLoss, Dropout 0.2, Epoch 최대 500, patience 20을 적용했다.

| 항목 | SmallLSTM | TimeGapLSTM |
|---|---:|---:|
| 파라미터 수 | 19,884 | 19,886 |
| 최저 Validation Loss Epoch | 360 | 336 |
| Early Stopping 종료 Epoch | 380 | 356 |
| 최적 Epoch Train Loss | 0.207787 | 0.211232 |
| 최적 Epoch Validation Loss | 0.295160 | 0.294527 |
| 최적 Epoch Train Accuracy | 0.928646 | 0.926548 |
| 최적 Epoch Validation Accuracy | 0.879599 | 0.879599 |
| 최적 이후 최종 Validation Loss | 0.301833 | 0.295702 |
| 최적 이후 Validation Loss 증가량 | +0.006673 | +0.001175 |

최적 Epoch 이후 두 모델 모두 Train Loss가 감소하는 동안 Validation Loss는 소폭 증가했다. Early Stopping이 더 큰 성능 저하를 제한하는 역할을 했으나, 단일 실행 기록만으로 Time Gap이 과적합을 억제한다고 확정할 수는 없다.

### 7. Validation/Test 자체 평가

`test_compare.py`로 저장된 최적 체크포인트를 불러와 두 모델을 동일 조건에서 비교하였다. **2026-11-24에 Test(260건) 평가를 재실행하여 아래 Test 수치가 그대로 재현되는 것을 확인했다.** 이 표의 Loss는 `BCEWithLogitsLoss`, Accuracy·Precision·Recall·F1은 확률 0.5 기준의 분류 지표이다.

| 구간 / 지표 | SmallLSTM | TimeGapLSTM |
|---|---:|---:|
| Validation(299) Loss | 0.295160 | 0.294527 |
| Validation Accuracy | 0.879599 | 0.879599 |
| Validation Precision | 0.879195 | 0.879195 |
| Validation Recall | 1.000000 | 1.000000 |
| Validation F1 | 0.935714 | 0.935714 |
| Validation TP / TN / FP / FN | 262 / 1 / 36 / 0 | 262 / 1 / 36 / 0 |
| Test(260) Loss | 0.365200 | 0.362452 |
| Test Accuracy | 0.865385 | 0.865385 |
| Test Precision | 0.865385 | 0.865385 |
| Test Recall | 1.000000 | 1.000000 |
| Test F1 | 0.927835 | 0.927835 |
| Test TP / TN / FP / FN | 225 / 0 / 35 / 0 | 225 / 0 / 35 / 0 |

Validation에서는 실제 오답 37건 중 36건을 정답으로 잘못 예측했고, Test에서는 오답 35건을 모두 정답으로 예측했다. 두 모델의 분류 정확도는 동일하므로 작은 손실 개선만을 근거로 정답·오답 판별 능력이 나아졌다고 할 수 없다. Test 자체 평가는 **공식 Test 채점**과 다르다.

### 8. 공식 Validation 채점 원문: SmallLSTM

2026-11-25 `train_compare.py`에서 공통 검증 채점 모듈로 자동 채점한 결과이다. 아래 명령은 저장된 JSON을 다시 출력하며 재학습이나 재채점을 수행하지 않는다.

채점 결과 확인 명령:

```powershell
python -X utf8 -c "import json; from pathlib import Path; from learning_server.score import render; print(render(json.loads(Path('.local/validation-results/2026-11-25/small-lstm-retrained-2026-11-25-v1/score.json').read_text(encoding='utf-8'))))"
```

```text
ai validation 구간: 299행, 오답 37행, 가명 3개, 끼운 변형 0행 (자료 버전 8, 묶음 40141519fa79)
표의 값: 값 ± 행 독립 표준오차 / 가명 묶음 표준오차
이름 | 로그 손실 | Brier | ROC-AUC | 정확도
small-lstm-retrained-2026-11-25-v1 | 0.2952 ± 0.0358 / 0.4815 | 0.0873 ± 0.0128 / 0.1969 | 0.8357 ± 0.0277 / 0.0766 | 0.8796 ± 0.0188 / 0.3534
majority | - | 0.1237 ± 0.0191 / 0.3694 | - | 0.8763 ± 0.0190 / 0.3694
overall-mean | 0.3871 ± 0.0472 / 0.9141 | 0.1106 ± 0.0161 / 0.3120 | 0.5000 ± 0.0508 / 0.0000 | 0.8763 ± 0.0190 / 0.3694
per-question | 0.4819 ± 0.0623 / 1.1781 | 0.1257 ± 0.0170 / 0.3196 | 0.4849 ± 0.0511 / 0.1114 | 0.8763 ± 0.0190 / 0.3694
per-concept | 0.4751 ± 0.0624 / 1.1722 | 0.1213 ± 0.0164 / 0.3107 | 0.4745 ± 0.0513 / 0.0819 | 0.8763 ± 0.0190 / 0.3694
per-participant | 0.3632 ± 0.0539 / 0.7901 | 0.1035 ± 0.0156 / 0.2808 | 0.8014 ± 0.0315 / 0.3406 | 0.8763 ± 0.0190 / 0.3694
past-concept-ratio-v1 | 0.3174 ± 0.0179 / 0.2580 | 0.0936 ± 0.0073 / 0.1066 | 0.8874 ± 0.0214 / 0.1903 | 0.8796 ± 0.0188 / 0.3164
이 구간은 오답 37행, 가명 3개라 모델 비교 근거로 쓰기 어렵습니다.

처음 보는 문제(학습 번호표에 없는 문제) 35개: 72행, 오답 13행, 가명 3개 미만, 끼운 변형 0행
이름 | 로그 손실 | Brier | ROC-AUC | 정확도
small-lstm-retrained-2026-11-25-v1 | 0.4657 ± 0.0940 / 계산할 수 없음 | 0.1454 ± 0.0342 / 계산할 수 없음 | 0.6962 ± 0.0732 / 계산할 수 없음 | 0.8194 ± 0.0453 / 계산할 수 없음
majority | - | 0.1806 ± 0.0456 / 계산할 수 없음 | - | 0.8194 ± 0.0453 / 계산할 수 없음
overall-mean | 0.5277 ± 0.1130 / 계산할 수 없음 | 0.1585 ± 0.0386 / 계산할 수 없음 | 0.5000 ± 0.0891 / 계산할 수 없음 | 0.8194 ± 0.0453 / 계산할 수 없음
per-question | 0.5923 ± 0.1189 / 계산할 수 없음 | 0.1754 ± 0.0381 / 계산할 수 없음 | 0.4100 ± 0.0906 / 계산할 수 없음 | 0.8194 ± 0.0453 / 계산할 수 없음
per-concept | 0.5834 ± 0.1202 / 계산할 수 없음 | 0.1670 ± 0.0356 / 계산할 수 없음 | 0.4804 ± 0.0897 / 계산할 수 없음 | 0.8194 ± 0.0453 / 계산할 수 없음
per-participant | - | - | - | -
past-concept-ratio-v1 | 0.5348 ± 0.0316 / 계산할 수 없음 | 0.1786 ± 0.0144 / 계산할 수 없음 | 0.7014 ± 0.0726 / 계산할 수 없음 | 0.7778 ± 0.0490 / 계산할 수 없음
처음 보는 문제 행은 오답 13행, 가명 3개 미만이라 모델 비교 근거로 쓰기 어렵습니다.
```

### 9. 공식 Validation 채점 원문: TimeGapLSTM

2026-11-25 `train_compare.py`에서 공통 검증 채점 모듈로 자동 채점한 결과이다. 아래 명령은 저장된 JSON을 다시 출력하며 재학습이나 재채점을 수행하지 않는다.

채점 결과 확인 명령:

```powershell
python -X utf8 -c "import json; from pathlib import Path; from learning_server.score import render; print(render(json.loads(Path('.local/validation-results/2026-11-25/timegap-lstm-2026-11-25-v1/score.json').read_text(encoding='utf-8'))))"
```

```text
ai validation 구간: 299행, 오답 37행, 가명 3개, 끼운 변형 0행 (자료 버전 8, 묶음 40141519fa79)
표의 값: 값 ± 행 독립 표준오차 / 가명 묶음 표준오차
이름 | 로그 손실 | Brier | ROC-AUC | 정확도
timegap-lstm-2026-11-25-v1 | 0.2945 ± 0.0355 / 0.4798 | 0.0869 ± 0.0127 / 0.1964 | 0.8361 ± 0.0277 / 0.0749 | 0.8796 ± 0.0188 / 0.3534
majority | - | 0.1237 ± 0.0191 / 0.3694 | - | 0.8763 ± 0.0190 / 0.3694
overall-mean | 0.3871 ± 0.0472 / 0.9141 | 0.1106 ± 0.0161 / 0.3120 | 0.5000 ± 0.0508 / 0.0000 | 0.8763 ± 0.0190 / 0.3694
per-question | 0.4819 ± 0.0623 / 1.1781 | 0.1257 ± 0.0170 / 0.3196 | 0.4849 ± 0.0511 / 0.1114 | 0.8763 ± 0.0190 / 0.3694
per-concept | 0.4751 ± 0.0624 / 1.1722 | 0.1213 ± 0.0164 / 0.3107 | 0.4745 ± 0.0513 / 0.0819 | 0.8763 ± 0.0190 / 0.3694
per-participant | 0.3632 ± 0.0539 / 0.7901 | 0.1035 ± 0.0156 / 0.2808 | 0.8014 ± 0.0315 / 0.3406 | 0.8763 ± 0.0190 / 0.3694
past-concept-ratio-v1 | 0.3174 ± 0.0179 / 0.2580 | 0.0936 ± 0.0073 / 0.1066 | 0.8874 ± 0.0214 / 0.1903 | 0.8796 ± 0.0188 / 0.3164
이 구간은 오답 37행, 가명 3개라 모델 비교 근거로 쓰기 어렵습니다.

처음 보는 문제(학습 번호표에 없는 문제) 35개: 72행, 오답 13행, 가명 3개 미만, 끼운 변형 0행
이름 | 로그 손실 | Brier | ROC-AUC | 정확도
timegap-lstm-2026-11-25-v1 | 0.4609 ± 0.0918 / 계산할 수 없음 | 0.1445 ± 0.0339 / 계산할 수 없음 | 0.7027 ± 0.0724 / 계산할 수 없음 | 0.8194 ± 0.0453 / 계산할 수 없음
majority | - | 0.1806 ± 0.0456 / 계산할 수 없음 | - | 0.8194 ± 0.0453 / 계산할 수 없음
overall-mean | 0.5277 ± 0.1130 / 계산할 수 없음 | 0.1585 ± 0.0386 / 계산할 수 없음 | 0.5000 ± 0.0891 / 계산할 수 없음 | 0.8194 ± 0.0453 / 계산할 수 없음
per-question | 0.5923 ± 0.1189 / 계산할 수 없음 | 0.1754 ± 0.0381 / 계산할 수 없음 | 0.4100 ± 0.0906 / 계산할 수 없음 | 0.8194 ± 0.0453 / 계산할 수 없음
per-concept | 0.5834 ± 0.1202 / 계산할 수 없음 | 0.1670 ± 0.0356 / 계산할 수 없음 | 0.4804 ± 0.0897 / 계산할 수 없음 | 0.8194 ± 0.0453 / 계산할 수 없음
per-participant | - | - | - | -
past-concept-ratio-v1 | 0.5348 ± 0.0316 / 계산할 수 없음 | 0.1786 ± 0.0144 / 계산할 수 없음 | 0.7014 ± 0.0726 / 계산할 수 없음 | 0.7778 ± 0.0490 / 계산할 수 없음
처음 보는 문제 행은 오답 13행, 가명 3개 미만이라 모델 비교 근거로 쓰기 어렵습니다.
```

### 10. 공식 채점 비교·해석

| 지표 | SmallLSTM | TimeGapLSTM |
|---|---:|---:|
| 전체 Validation 로그 손실 (낮을수록 좋음) | 0.2952 | 0.2945 |
| 전체 Brier (낮을수록 좋음) | 0.0873 | 0.0869 |
| 전체 ROC-AUC (높을수록 좋음) | 0.8357 | 0.8361 |
| 전체 정확도 | 0.8796 | 0.8796 |
| 처음 보는 문제 로그 손실 | 0.4657 | 0.4609 |
| 처음 보는 문제 Brier | 0.1454 | 0.1445 |
| 처음 보는 문제 ROC-AUC | 0.6962 | 0.7027 |
| 처음 보는 문제 정확도 | 0.8194 | 0.8194 |

로그 손실을 계산하는 기준선 다섯 개 중 최저값은 **`past-concept-ratio-v1`의 0.3174**다(`majority`는 로그 손실을 표기하지 않음).

- SmallLSTM − 최저 기준선 = `0.2952 − 0.3174 = -0.0222`
- TimeGapLSTM − 최저 기준선 = `0.2945 − 0.3174 = -0.0229`

따라서 두 모델의 로그 손실과 Brier는 해당 기준선보다 낮았다. 그러나 ROC-AUC는 같은 기준선(`0.8874`)이 SmallLSTM(`0.8357`)과 TimeGapLSTM(`0.8361`)보다 높았다. 다만 두 모델은 Validation Loss를 기준으로 최적 Epoch를 선택한 뒤 동일한 Validation 데이터에서 다시 측정한 점수를 기준선과 비교하였다. 따라서 독립적인 최종 평가 결과로 해석할 수 없다.

TimeGapLSTM은 SmallLSTM보다 전체 Validation 손실·Brier가 소폭 낮고 ROC-AUC가 소폭 높지만, **전체 정확도는 같고 두 모델의 혼동행렬도 같다.** 모델별 표준오차는 두 모델 차이에 대한 유의성 검정 결과가 아니며, 공식 채점 경고가 있으므로 우열에 대한 확정 결론을 내리지 않는다.

처음 보는 문제 구간은 오답 13건이고 가명 수가 공개 규칙상 `3개 미만`으로 표시되어 가명 묶음 표준오차를 계산할 수 없다. 공개 README에서도 가명 수를 더 좁혀 추정하지 않는다.

### 11. 오류 사례 및 실험의 한계

- **기능 검증:** `test_gaps.py` 및 `test_data_model.py` 테스트 통과. 원본 타임스탬프와 공통 시간값의 독립적 대조는 수행하지 않았다.
- **VSCode 실행 경로 오류:** 파일 직접 실행 시 `ModuleNotFoundError: No module named 'learning_server'`가 발생하였다. `test_compare.py` 시작 부분에서 프로젝트 루트를 `sys.path`에 추가해 직접 실행 경로를 지원하도록 수정했다. 2026-11-24에는 **PowerShell `python -m` 방식으로 통합 분석이 정상 실행**되었으며, VSCode 실행 버튼으로 직접 재검증했다는 의미는 아니다.
- **공식 채점 CSV 중복 저장:** 이미 만든 예측 파일은 덮어쓰지 않도록 설계했으며 재생성을 시도하면 `FileExistsError`가 예상된다. 이는 예측 결과 보존 장치이며 실제 채점 실패 사례로 기록하지 않는다. 2026-11-25에는 기존 TimeGapLSTM 예측 CSV가 존재하여 `FileExistsError`가 발생했으며, 기존 예측 CSV와 채점 JSON을 백업한 후 정상적으로 예측 CSV를 생성했다.
- **공식 채점 자체:** 두 모델 모두 채점 오류 없이 완료. 다만 전체 Validation에 **오답 37행·가명 3개**, 처음 보는 문제에 **오답 13행·가명 3개 미만**으로 공식 경고가 출력되었다. 해당 값은 성능 우열 판정이 아니라 **채점 파이프라인 실행 확인**으로 기록한다.
- **클래스 불균형:** Validation에서 FP 36 / TN 1, Test에서 FP 35 / TN 0이다. 두 모델 모두 오답 판별이 부족하며 정확도만으로 모델이 유용하다고 말할 수 없다.
- **재현성:** Seed 42와 동일 코드·데이터·환경에서는 반복 학습 결과가 같을 것으로 기대되지만, 환경이 달라지면 비결정성이 발생할 수 있다. Test 추론은 동일 가중치와 데이터에서 동일 값이 기대된다.
- **일반화 한계:** 실제 Validation/Test는 소수의 참가자가 남긴 기록이며, 새로운 학습자에 대한 예측 효과를 입증하지 않는다.

### 12. 검증 범위와 한계

**실제 데이터 학습, 두 모델 성능 비교, 최적 가중치 복원 및 공식 Validation 채점을 완료했다.**

검증 범위에 포함되지 않은 항목은 원본 풀이 타임스탬프와 `query_gap_seconds`의 독립적 대조, UNK 제외 정책의 성능 영향 실험, 공식 Test 채점 및 새로운 학습자에 대한 일반화 검증이다. `question_min_count`는 사용 데이터의 `manifest.json`에서 확인할 수 없으며, 파일 자체의 전체 SHA-256은 기록하지 않았다.

공식 Validation 전체는 **299행·오답 37행·가명 3개**, 처음 보는 문제 구간은 **72행·오답 13행·가명 3개 미만**이어서 공식 채점 도구가 모델 비교 근거로 쓰기 어렵다고 경고했다. 따라서 TimeGapLSTM의 로그 손실이 소폭 낮다는 사실을 통계적으로 입증된 우월성으로 표현하지 않는다.

### 13. 공통 Validation 채점 적용 및 재현성 검증 (2026-11-25)

PR #351 병합 이후 최신 main을 기준으로 `train_compare.py`에 공통 검증 채점 모듈을 적용했다. 모델 구조, 학습 조건, 기존 가중치·학습 이력 저장 및 그래프 출력 방식은 유지했다. `batch()`가 반환하는 `event_ids`를 사용하며, `_encode()`가 원본 행 순서대로 입력을 생성하는 것을 확인했다. 최적 모델을 `model.eval()` 및 `torch.no_grad()` 상태에서 실행하고 sigmoid 확률을 공통 채점 함수에 전달한다.

```powershell
python -m py_compile experiments/kimjs85529_a11y/train_compare.py
python -m experiments.kimjs85529_a11y.test_data_model
python -m experiments.kimjs85529_a11y.test_gaps
python -m experiments.kimjs85529_a11y.train_compare
```

문법 검사, 모델 기능 검증 출력 8개 항목 및 시간 전처리 테스트 1~10을 모두 통과했다. 실제 AI Train 953건의 Full Batch 순전파와 두 모델의 초기 출력 일치를 확인했다. 재학습 시 최적 Epoch는 SmallLSTM 360, TimeGapLSTM 336으로 기존 기록과 일치했다.

이번 공식 채점 원문은 8~9절, 비교 및 해석은 10절에 기록했다. 기존 공식 채점 기록과 표시된 정밀도에서 모든 지표 및 표준오차가 일치했다. 전체 Validation 및 처음 보는 문제 구간의 표본 부족 경고도 동일하게 출력되었다.

| 자동 저장 검증 항목 | SmallLSTM | TimeGapLSTM |
|---|---|---|
| 모델 식별자 | `small-lstm-retrained-2026-11-25-v1` | `timegap-lstm-2026-11-25-v1` |
| 예측 CSV 행 수 | 299 | 299 |
| 고유 event_id 수 | 299 | 299 |
| CSV·JSON 모델 식별자 | 일치 | 일치 |
| Track / Split | ai / validation | ai / validation |
| 공식 채점 행 수 | 299 | 299 |
| 데이터 묶음 SHA-256 | 두 모델 동일 | 두 모델 동일 |

학습 전 백업한 기존 결과와 재학습 결과의 SHA-256을 PowerShell `Get-FileHash -Algorithm SHA256`으로 비교했다.

| 비교 파일 | SHA-256 비교 결과 |
|---|---|
| `SmallLSTM_best.pt` | 동일 |
| `TimeGapLSTM_best.pt` | 동일 |
| `SmallLSTM_history.csv` | 동일 |
| `TimeGapLSTM_history.csv` | 동일 |
| `validation_loss_comparison.png` | 동일 |

비교 대상 5개 파일의 해시가 모두 일치하여 동일 환경·데이터에서 기존 학습 결과가 파일 단위로 재현되었음을 확인했다. 이번 검증에서는 자동 버전 증가를 위한 두 번째 실행 및 독립적인 Test 평가를 수행하지 않았다. Validation은 최적 Epoch 선택에 사용한 구간이며 독립적인 최종 평가가 아니다. 생성된 개별 예측 CSV와 채점 JSON은 공개 PR에 포함하지 않는다.

### 14. 개론 재학습 및 공통 채점기 리뷰 대응 검증 (2026-12-07)

#### 14-1. 수정 사항

PR #425의 리뷰에서 지적된 채점 호출 들여쓰기 및 결과·예측 폴더 경로 불일치를 수정하고, 개론 재학습 비교의 ROC-AUC 직접 계산을 공통 채점 방식으로 변경했다.

| 파일 | 수정 내용 |
|---|---|
| `train_compare.py` | 예측 개수 검증 조건문 밖에서 `score_validation()`을 호출하도록 수정하고 `output_root=PREDICTION_DIR` 전달 |
| `test_compare.py` | 가중치 읽기 및 평가 결과 저장 경로를 데이터 묶음의 `comparison_results`로, 별도 예측 경로를 `model-predictions`로 통일 |
| `compare_prediction_example.py` | 별도 예측 CSV 읽기 경로를 데이터 묶음의 `model-predictions`로 통일 |
| `train_compare_intro.py` | 기존·재학습 모델의 개론 Validation 평가에 `score_validation()` 및 `render()` 사용, `course="intro"`와 `output_root` 전달 |

전체 학습 코드의 경로는 다음과 같이 설정했다.

```python
OUTPUT_DIR = DATASET_PATH.parent / 'comparison_results'
PREDICTION_DIR = DATASET_PATH.parent / 'model-predictions'
```

개론 학습의 기존 가중치 읽기 경로도 `comparison_results`로 일치시켰고, 개론 재학습 결과는 기존 가중치와 분리된 `comparison_results_intro_weight3_patience50`에 저장했다.

#### 14-2. 실행 환경 및 학습 조건

| 항목 | 전체 데이터 학습 | 개론 재학습 |
|---|---|---|
| 데이터 묶음 | `common-input-f8-ai-addition-20261130` | 동일 |
| 자료 버전 / 종류 / 트랙 | 8 / Recorded / ai | 동일 |
| Train / Validation | 2,080 / 121 | 2,076 / 115 (intro) |
| 학습 방식 / 과거 이력 길이 | Full Batch / 32 | 동일 |
| Seed / 최대 Epoch | 42 / 500 | 동일 |
| Optimizer | Adam(lr 0.001, weight_decay 0.001) | 동일 |
| Train 손실 | BCEWithLogitsLoss | BCEWithLogitsLoss(weight=sample_weights) |
| 오답 / 정답 가중치 | 1.0 / 1.0 | 3.0 / 1.0 |
| Validation 손실 | 가중치 없는 BCEWithLogitsLoss | 동일 |
| Early Stopping patience | 20 | 50 |
| 실행 환경 | Google Colab / Tesla T4 / cuda | 동일 |
| PyTorch | 2.14.1+cu130 | 동일 |
| 파라미터 수 (SmallLSTM / TimeGapLSTM) | 27,097 / 27,099 | 동일 구조 |

Colab에서 브랜치 `model/kimjs85529-a11y-intro-training`의 커밋 `26f525f`를 복제하고 공통 채점기를 적용한 `train_compare_intro.py` 수정본을 별도로 업로드하여 실행했다. 따라서 당시 실행 기준은 해당 커밋과 업로드한 수정본의 조합이다.

Windows에서 압축한 데이터의 역슬래시 경로가 Linux에서 파일명으로 처리되어 최초 경로 확인에서 AssertionError가 발생했다. Colab에서 경로 구분자를 복구한 후 필수 파일 7개의 존재 여부와 모델 경로 일치를 검증했다. 데이터 내용이나 모델 설정을 변경하기 위한 작업은 아니었다.

실제 실행 명령은 다음과 같다(Colab 셀에서는 앞에 `!`를 붙여 실행).

```bash
cd /content/programming-study
python -u -m experiments.kimjs85529_a11y.train_compare
python -u -m experiments.kimjs85529_a11y.train_compare_intro
```

#### 14-3. 공통 채점기 인자 및 경로 검증

다음 Python 코드로 공통 채점기의 함수 시그니처를 확인했다.

```python
import inspect
from learning_server.score import score_validation

print(inspect.signature(score_validation))
```

실제 출력:

```text
(*, dataset_path, track, event_ids, probabilities, model_name, output_root=None, course=None)
```

`output_root`와 `course`가 지원되는 것을 확인했다. 학습 환경 검증에서 실제 출력된 경로는 다음과 같다.

```text
DATASET_PATH: /content/study-data/common-input-f8-ai-addition-20261130/recorded
OUTPUT_DIR: /content/study-data/common-input-f8-ai-addition-20261130/comparison_results
PREDICTION_DIR: /content/study-data/common-input-f8-ai-addition-20261130/model-predictions
INTRO DATA: /content/study-data/common-input-f8-ai-addition-20261130/recorded
INTRO OLD: /content/study-data/common-input-f8-ai-addition-20261130/comparison_results
INTRO OUT: /content/study-data/common-input-f8-ai-addition-20261130/comparison_results_intro_weight3_patience50
환경 검증 PASS
```

#### 14-4. 전체 데이터 학습 및 공식 Validation 채점

| 항목 | SmallLSTM | TimeGapLSTM |
|---|---:|---:|
| 최적 Epoch | 54 | 53 |
| 종료 Epoch | 74 | 73 |
| 최적 Train Loss | 0.480801 | 0.476493 |
| 최적 Validation Loss | 0.620846 | 0.618260 |
| 최적 Train Accuracy | 0.876923 | 0.876923 |
| 최적 Validation Accuracy | 0.685950 | 0.685950 |

`train_compare.py`에서 공식 Validation 채점 지표가 두 모델 모두 출력됐다. 아래는 실제 출력 중 모델별 지표를 발췌한 결과이다.

```text
ai validation 구간: 121행, 오답 38행, 가명 3개 미만, 끼운 변형 4행 (자료 버전 8, 묶음 2feba60c601c)
```

| 모델 | Log Loss | Brier | ROC-AUC | Accuracy |
|---|---:|---:|---:|---:|
| small-lstm-retrained-v1 | 0.6208 | 0.2150 | 0.5566 | 0.6860 |
| timegap-lstm-v1 | 0.6183 | 0.2138 | 0.5823 | 0.6860 |

실제 마지막 출력:

```text
===== 공통 Validation 채점 완료 =====
Validation은 최적 Epoch 선택에 사용한 구간이며 독립적인 Test 평가가 아닙니다.
```

이번 `train_compare.py` 실행으로 생성한 최적 가중치를 개론 비교의 기존 모델로 사용했다. 이전 실험의 최적 Epoch 54 / 53과 종료 Epoch 74 / 73이 재현됐다. 이전 실험 당시 가중치 파일의 정확한 생성 이력이나 파일 단위 동일성은 확인하지 못했으므로, 이번 실행에서 새로 생성한 가중치를 기준으로 비교했다.

#### 14-5. 개론 재학습 및 공통 채점 결과

전체 Train 2,080건 중 개론 2,076건, 전체 Validation 121건 중 개론 115건을 선택했다. 학습에서는 오답 가중치를 3.0으로 설정하고 Validation에서는 가중치 없는 손실로 최적 Epoch를 선택했다.

```python
sample_weights = torch.where(train_targets == 0, 3.0, 1.0)
train_criterion = nn.BCEWithLogitsLoss(weight=sample_weights)
criterion = nn.BCEWithLogitsLoss()
```

기존 모델과 재학습 모델의 정답 확률 및 대응하는 `event_ids`를 공통 채점기에 전달하고 `course="intro"`를 지정했다. ROC-AUC는 별도로 직접 계산하지 않고 공통 채점 결과에서 가져왔다.

| 모델 | 기존 최적 Epoch | 재학습 최적 Epoch | 변화량 | 기존 종료 Epoch | 재학습 종료 Epoch |
|---|---:|---:|---:|---:|---:|
| SmallLSTM | 54 | 128 | +74 | 74 | 178 |
| TimeGapLSTM | 53 | 125 | +72 | 73 | 175 |

동일한 개론 Validation 115건에 대한 공식 채점 결과:

| 모델 | Log Loss | Brier | ROC-AUC | Accuracy |
|---|---:|---:|---:|---:|
| small-lstm-original-intro-v1 | 0.6085 | 0.2090 | 0.535403 | 0.7043 |
| small-lstm-retrained-intro-v1 | 0.5769 | 0.1956 | 0.659223 | 0.7043 |
| timegap-lstm-original-intro-v1 | 0.6066 | 0.2082 | 0.557553 | 0.7043 |
| timegap-lstm-retrained-intro-v1 | 0.5769 | 0.1954 | 0.654866 | 0.7043 |

| 모델 | 기존 ROC-AUC | 재학습 ROC-AUC | 증가량 |
|---|---:|---:|---:|
| SmallLSTM | 0.535403 | 0.659223 | +0.123820 |
| TimeGapLSTM | 0.557553 | 0.654866 | +0.097313 |

기존 직접 계산 방식의 최적 Epoch 및 ROC-AUC가 표시된 정밀도(소수점 6자리)에서 동일하게 재현됐다. 두 모델 모두 개론 Validation에서 Log Loss와 Brier가 감소하고 ROC-AUC가 증가했으나 정확도는 동일했다. 전체 Validation 121건의 점수와 개론 Validation 115건의 점수는 평가 범위가 다르므로 직접 비교하지 않는다.

#### 14-6. 결과 파일 생성 및 다운로드 검증

`output_root`로 지정한 `/content/study-data/common-input-f8-ai-addition-20261130/model-predictions` 아래에 다음 여섯 폴더가 생성됐으며, 각 폴더에 `predictions.csv`와 `score.json`이 존재하는 것을 확인했다.

```text
model-predictions/
    small-lstm-retrained-v1/
    timegap-lstm-v1/
    small-lstm-original-intro-v1/
    small-lstm-retrained-intro-v1/
    timegap-lstm-original-intro-v1/
    timegap-lstm-retrained-intro-v1/
```

두 학습 결과 폴더에는 각각 두 모델의 `*_best.pt`, `*_history.csv`가 생성됐으며, 전체 학습의 `validation_loss_comparison.png`와 개론 재학습의 `learning_curves.png`도 생성됐다.

다운로드한 `lstm_results.zip`의 파일 22개에 대해 압축 무결성 검사 및 학습 이력 CSV의 최적·종료 Epoch, 공식 채점 JSON의 ROC-AUC를 확인했다. 개별 예측 CSV 및 공식 채점 JSON은 공개 PR에 포함하지 않는다.

#### 14-7. 검증 범위와 한계

- 전체 Validation은 121행·오답 38행·가명 3개 미만이며, 개론 Validation은 115행·오답 34행·가명 3개 미만이다. 공식 채점기가 모델 비교 근거로 쓰기 어렵다고 경고했으며 가명 묶음 표준오차는 계산되지 않았다.
- 개론 재학습에서는 데이터 범위, 오답 가중치, patience를 함께 변경했다. 따라서 ROC-AUC 개선이나 최적 Epoch 증가를 특정 조건 하나의 효과로 단정할 수 없다.
- Validation은 최적 Epoch 선택에도 사용됐으며, 이번 실험에서는 독립적인 Test 평가 및 새로운 학습자에 대한 일반화 검증을 수행하지 않았다.
- CUDA RNN 가중치 메모리 배치에 관한 UserWarning이 출력됐지만 두 학습 및 모든 공식 채점은 정상 완료됐다. 해당 경고에 대한 별도 코드 수정은 수행하지 않았다.
- 이번 실행으로 두 학습 스크립트의 공식 채점 호출, 인자 지원 및 결과 저장을 검증했다. 경로를 수정한 별도 평가·예측 비교 스크립트는 경로 일치 확인까지만 수행했다.

### 15. 신규 데이터 및 공통 학습·채점 코드 적용 (2026-12-07)

#### 15-1. 작업 목적 및 변경 사항

세 모델의 데이터 처리, 난수 설정, 학습 조건 및 채점 절차를 동일하게 유지하기 위해 운영자가 분리한 `experiments/common`을 수정 없이 사용했다. 신규 데이터 묶음으로 전환하고 Seed 42·43·44에서 두 LSTM 모델의 성능 및 시간 특성의 영향을 비교했다.

| 파일 | 이번 작업 |
|---|---|
| `inspect_gaps.py` | 기존 자료 경로를 12월 3일 묶음으로 변경 |
| `model.py` | 데이터 경로 변경, 모델 구조 및 시간 입력 변환 유지 |
| `test_gaps.py` | 실제 데이터 검증 경로 변경 |
| `analyze_time_features.py` | 기존 시간 입력을 재사용하여 시간 확인 비율과 간격 통계 계산 |
| `train_compare_intro.py` | 운영자가 공통 코드와 연동한 최신 main 버전을 그대로 사용 |
| `experiments/common/` | 운영자 관리 영역으로 수정하지 않음 |
| `README.md` | 실행 과정 및 실험 결과 기록 |

공통 파일의 역할은 다음과 같다.

| 공통 파일 | 사용 기능 |
|---|---|
| `conditions.py` | `Conditions`, 공통 실행 옵션 및 기본값 |
| `data.py` | `load_split()`: 개론 필터링, Train의 문제 번호 가리기, 입력·정답 분리 |
| `training.py` | `get_device()`, `set_seed()`, `fit()`: Full Batch 학습, 오답 가중치, Early Stopping, 최적 가중치 복원 |
| `scoring.py` | `predict()`, `score()`, `threshold_rows()`: sigmoid 확률, 공식 채점, 기준 확률별 집계 |
| `run.py` | 모델 생성 및 입력 변환 함수를 받아 공통 학습·채점 순서 실행 |
| `test_common.py` | 공통 기능 단위 테스트 (별도 실행) |

모델 클래스와 `make_model_inputs()`는 담당 모델 코드에 유지한다. 공통 코드의 상세 사용 방법은 [공통 README](../common/README.md)를 참고한다.

#### 15-2. 데이터 준비 및 기능 검증

| 항목 | 결과 |
|---|---|
| 자료 버전 / 종류 | 8 / Recorded (`synthetic=false`) |
| 데이터 묶음 | `common-input-f8-ai-20261203` |
| 전체 AI Train / Validation / Test | 3,651 / 902 / 634 |
| 개론 Train / Validation | 3,647 / 646 |
| 개론 Validation 정답 / 오답 | 509 / 137 |
| 처음 보는 문제 | 250문항, 576행 (오답 122행) |
| 데이터 검증 | Windows 및 Colab 모두 `verified` |

Windows CPU에서 `inspect_gaps.py`는 무작위 4건의 `(4, 2)` float32 시간 특성 및 개별·배치 일치를 확인했다. `test_gaps.py`의 테스트 1~10이 모두 통과했으며, 전체 AI Train 3,651건 중 시간 확인 3,122건, 미확인 529건, 빈 이력 8건을 확인했다. 10,000건 대량 배치 테스트도 통과했다. `test_data_model.py`에서 초기 출력 일치, Dropout, 빈 이력·패딩, 시간 미확인·0초 구분, 시간 특성 반영, 역전파 및 가중치 갱신, 실제 데이터 3,651건 Full Batch 순전파, 저장·복원을 모두 확인했다.

`python -m unittest experiments.common.test_common -v` 실행 결과는 `Ran 8 tests in 5.390s`, `OK`였다. 공통 옵션, Seed 재현성, Train에만 적용되는 문제 번호 가리기, Hide Rate 범위 검사, 오답 가중치 적용 범위, Early Stopping과 가중치 복원, Threshold 집계 및 경로 출력 형식을 검증했다.

Colab 초기 CPU 런타임에서는 CUDA 검증이 실패하여 T4 GPU 런타임으로 전환했다. 데이터 건수 확인 셀에서 `len(inputs)`가 입력 딕셔너리의 키 15개를 세는 문제가 있어 `len(targets)`로 수정했다. 프로젝트 공통 코드나 데이터 오류는 아니었다. 최종 GPU 및 데이터 경로 검증을 통과했고 시간 특성 Shape `(3647, 2)`, `(646, 2)`와 유한성을 확인했다.

#### 15-3. 공통 학습 조건

| 항목 | 값 |
|---|---|
| 장치 / PyTorch | Google Colab Tesla T4 / 2.14.1+cu130 |
| Track / Course | ai / intro |
| Seed | 42, 43, 44 |
| 학습 방식 / 과거 이력 길이 | Full Batch / 32 |
| Optimizer | Adam (lr 0.001, weight_decay 0.001) |
| 학습 손실 | BCEWithLogitsLoss (오답 3.0, 정답 1.0) |
| 검증 손실 | 가중치 없는 BCEWithLogitsLoss |
| Patience / 최대 Epoch | 50 / 500 |
| Dropout / Hide Rate | 0.2 / 0.3 |

공통 코드의 Hide Rate는 학습 번호표에서 선택된 문항의 문제 ID를 현재 문제와 이력 양쪽에서 `<UNK>`로 바꾸며, 개념과 정오답 이력은 유지한다. 검증·평가에는 이 가리기를 적용하지 않는다. 개론 Validation 646행 중 576행(약 89.16%)이 학습 번호표에 없는 문제이므로 학습에서도 문제 번호가 없는 입력을 경험하도록 한 설정이다. 이번에는 공통 기본값 0.3만 사용했으며, 가리기 비율별 효과는 별도 비교하지 않았다.

#### 15-4. Seed별 공식 Validation 채점 결과

| Seed | 모델 | 최적 Epoch | 종료 Epoch | Log Loss | Brier | ROC-AUC | Accuracy | 처음 보는 문제 ROC-AUC |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 42 | SmallLSTM | 79 | 129 | 0.524177 | 0.170636 | 0.566410 | 0.787926 | 0.576903 |
| 42 | TimeGapLSTM | 77 | 127 | 0.527502 | 0.171818 | 0.558322 | 0.787926 | 0.564987 |
| 43 | SmallLSTM | 140 | 190 | 0.507710 | 0.164629 | 0.661057 | 0.784830 | 0.677195 |
| 43 | TimeGapLSTM | 135 | 185 | 0.512359 | 0.166308 | 0.648208 | 0.784830 | 0.659737 |
| 44 | SmallLSTM | 75 | 125 | 0.521017 | 0.169265 | 0.566296 | 0.787926 | 0.584287 |
| 44 | TimeGapLSTM | 74 | 124 | 0.523401 | 0.170034 | 0.549360 | 0.787926 | 0.561033 |

Log Loss, Brier, ROC-AUC, Accuracy 및 처음 보는 문제 ROC-AUC는 공식 `score.json` 값이며, 최적·종료 Epoch는 학습 이력 CSV를 기준으로 확인했다. 모든 실행에서 최적 Epoch 이후 50 Epoch에 종료했다.

| Seed | SmallLSTM ROC-AUC | TimeGapLSTM ROC-AUC | 차이 (TimeGap - Small) |
|---:|---:|---:|---:|
| 42 | 0.566410 | 0.558322 | -0.008088 |
| 43 | 0.661057 | 0.648208 | -0.012849 |
| 44 | 0.566296 | 0.549360 | -0.016936 |
| 평균 | 0.597921 | 0.585297 | -0.012624 |

두 모델 모두 모든 Seed에서 `past-concept-ratio-v1` 기준선 ROC-AUC(약 0.5488)를 수치상 상회했다. 다만 이는 기준선보다 우수함을 입증한 결과가 아니다. SmallLSTM은 세 Seed 모두 TimeGapLSTM보다 Log Loss와 Brier가 낮고 ROC-AUC가 높았다. 정확도는 같은 Seed에서 두 모델이 동일하며 다수 클래스 기준선(약 0.7879)을 넘지 않았다.

공식 `score.json` 6개의 전체 개론 Validation `roc_auc.value`, `se_row`(행 독립 표준오차), `se_group`(가명 묶음 표준오차)을 확인했다. 기준선의 정확한 ROC-AUC는 0.548814765이며, 리뷰 요청에 따라 아래 차이는 반올림한 기준선 0.5488을 빼서 계산했다. 기준선 자체의 행 독립 표준오차는 0.027120, 가명 묶음 표준오차는 0.067816이다.

| Seed | 모델 | ROC-AUC − 0.5488 | 행 독립 표준오차 | 가명 묶음 표준오차 | 차이와 행 독립 표준오차 비교 |
|---:|---|---:|---:|---:|---|
| 42 | SmallLSTM | +0.017610 | 0.026792 | 0.040279 | 차이가 표준오차보다 작음 |
| 42 | TimeGapLSTM | +0.009522 | 0.026948 | 0.035627 | 차이가 표준오차보다 작음 |
| 43 | SmallLSTM | +0.112257 | 0.024296 | 0.057342 | 차이가 표준오차보다 큼 |
| 43 | TimeGapLSTM | +0.099408 | 0.024708 | 0.048822 | 차이가 표준오차보다 큼 |
| 44 | SmallLSTM | +0.017496 | 0.026795 | 0.031325 | 차이가 표준오차보다 작음 |
| 44 | TimeGapLSTM | +0.000560 | 0.027111 | 0.039599 | 차이가 표준오차보다 작음 |

Seed 42·44의 두 모델은 모두 기준선과의 차이가 각 모델의 행 독립 표준오차보다 작았다. 특히 Seed 44 TimeGapLSTM의 차이는 0.000560으로 행 독립 표준오차 0.027111보다 작다. Seed 43은 두 모델 모두 차이가 각 표준오차보다 컸지만, 이는 동일 Validation에서 측정한 개별 ROC-AUC의 표준오차와 비교한 것으로 모델과 기준선 간 차이의 표준오차나 유의성 검정 결과가 아니다. 따라서 이번 결과만으로 기준선보다 우수하다고 결론 내리지 않는다.

#### 15-5. 기준 확률별 오답 판별 결과

정답 확률이 기준보다 낮은 경우 오답으로 분류한다. 실제 오답은 137건, 실제 정답은 509건이다. 아래 집계는 학습 실행 시 공통 `threshold_rows()`가 출력한 값이다.

| Seed | 기준 확률 | SmallLSTM 오답 검출 / 137 | SmallLSTM 정답 오검출 / 509 | TimeGapLSTM 오답 검출 / 137 | TimeGapLSTM 정답 오검출 / 509 |
|---:|---:|---:|---:|---:|---:|
| 42 | 0.60 | 8 | 30 | 8 | 32 |
| 42 | 0.65 | 11 | 54 | 11 | 57 |
| 42 | 0.70 | 21 | 73 | 20 | 73 |
| 42 | 0.75 | 63 | 170 | 62 | 171 |
| 43 | 0.60 | 9 | 41 | 9 | 43 |
| 43 | 0.65 | 38 | 69 | 36 | 67 |
| 43 | 0.70 | 54 | 123 | 48 | 114 |
| 43 | 0.75 | 87 | 185 | 81 | 180 |
| 44 | 0.60 | 0 | 4 | 0 | 3 |
| 44 | 0.65 | 9 | 45 | 9 | 47 |
| 44 | 0.70 | 21 | 84 | 19 | 80 |
| 44 | 0.75 | 48 | 117 | 46 | 115 |

기준 확률을 높이면 실제 오답 검출이 늘어나지만 실제 정답의 오검출도 증가한다. 별도 Test 평가와 오답 검출 비용 기준 없이 특정 기준 확률을 최적값으로 확정하지 않는다.

#### 15-6. 개인 미션: 시간 특성 분포 분석

`analyze_time_features.py`는 `Conditions(seed=42, course="intro", hide_rate=0.0)`과 `load_split()`으로 원래 데이터를 읽고 기존 `make_model_inputs()`의 `time_features`를 사용한다. 시간 특성 생성 로직을 다시 구현하지 않고 `gap_known=1` 비율과 확인된 데이터의 `gap_log` 중앙값·최댓값을 계산한다. 실제 학습의 Hide Rate는 0.3으로 유지했다.

| 항목 | Train | Validation |
|---|---:|---:|
| 전체 행 | 3,647 | 646 |
| 시간 확인 | 3,120 | 115 |
| 모델 시간 특성 미확인 (gap_known=0) | 527 | 531 |
| └ 관련 개념 시간 정보 미확인 | 527 | 455 |
| └ UNK 개념에만 시간이 있어 제외 | 0 | 76 |
| gap_known=1 비율 | 85.549767% | 17.801858% |
| gap_log 중앙값 | 0.018174093 | 0.058368251 |
| gap_log 최댓값 | 2.295108318 | 2.865505457 |
| 풀이 간격 중앙값(초) | 1584.597266 | 5193.098645 |
| 풀이 간격 최댓값(초) | 771164.156347 | 1430604.783694 |

중앙값과 최댓값은 시간이 확인된 행에 대해서만 계산했으며 초 단위 값은 `expm1(gap_log) * 86400`으로 복원했다. 모델 시간 확인 비율 차이는 약 67.75%p이다.

리뷰 대응으로 `analyze_time_features.py`에서 `raw["query_gap_known"]`의 등록 개념 칸(인덱스 2 이상), UNK 칸(1), PAD 칸(0)을 별도로 집계했다. 현재 문제의 개념 마스크와 결합하여 실제 모델의 `gap_known`과 일치하는지 확인했고, 미확인 행의 두 원인 합계가 Train 527건, Validation 531건과 일치했다. PAD 칸에 True인 행은 두 구간 모두 0건이었다. Validation 미확인 531건 중 455건(85.687382%)은 공통 입력에서 관련 개념 시간이 확인되지 않았고, 76건(14.312618%)은 UNK 개념에만 시간이 확인되어 기존 선택 정책에 의해 제외되었다. UNK까지 포함하면 Validation 191/646건(29.57%)에서 관련 개념의 시간이 확인되지만 모델이 사용하는 등록 개념 시간은 115/646건(17.80%)이다. 이 집계는 원본 타임스탬프의 존재 여부를 독립적으로 확인한 것은 아니다. 기존 gap_log 통계와 모델 시간 확인 비율은 변경되지 않았다.

Seed 42·43·44 모두 TimeGapLSTM의 ROC-AUC가 SmallLSTM보다 낮았으며 평균 차이는 약 -0.012624로, 운영자의 Mac 실험과 같은 방향이었다. Train과 Validation의 모델 시간 확인 비율은 각각 85.55%, 17.80%였고, Validation 미확인 531건은 관련 개념 시간 정보 미확인 455건과 UNK 개념 시간 제외 76건으로 나뉘며 확인된 간격의 중앙값도 Validation에서 더 길었다. 이러한 시간 정보의 가용성·분포 차이와 UNK 제외 정책이 시간 특성 활용을 제한했을 가능성이 있으나, 이번 비교만으로 성능 저하의 원인을 확정할 수는 없다.

#### 15-7. 결과 저장 및 검증

학습 결과는 자료 묶음의 `comparison_results_common/seed-42`, `seed-43`, `seed-44`에 각각 최적 가중치 2개, 학습 이력 CSV 2개, `learning_curves.png` 1개씩 저장했다. 공식 채점 결과는 `.local/validation-results/2026-12-07/`에 모델별 `small-lstm-retrained-intro-2026-12-07-v1` 및 `timegap-lstm-retrained-intro-2026-12-07-v1` 형식으로 저장했다(이번 실행의 v1/v2/v3은 Seed 42/43/44에 대응).

`lstm_common_results_20261207.zip`의 실제 파일 27개(가중치 6, 학습 이력 6, 그래프 3, 예측 CSV 6, 채점 JSON 6)에 대해 압축 CRC 검사를 통과했다. 학습 이력의 최저 검증 손실과 종료 Epoch, 공식 JSON 지표, 모델 식별자, 각 예측 CSV 646행 및 고유 풀이 ID 646개, 여섯 CSV의 풀이 ID 집합 일치, JSON에 기록된 예측 파일 SHA-256 일치 및 데이터 묶음 해시 일치를 확인했다. 체크포인트 재추론 및 원본 정답을 이용한 독립적인 Threshold 재집계는 수행하지 않았다. 원자료와 결과 파일은 비공개 보관하고 공개 PR에 포함하지 않는다.

#### 15-8. 검증 범위와 한계

- 동일 Validation으로 최적 Epoch를 선택하고 성능을 측정했으며 신규 Test 평가와 새로운 학습자에 대한 일반화 검증은 수행하지 않았다.
- 세 Seed의 일관된 모델 간 차이와 기준선 대비 ROC-AUC 증가량은 관찰 결과이며 통계적 유의성 검정이 아니다. 개별 ROC-AUC 표준오차는 동일 평가 자료에서 계산한 모델 간 또는 기준선과의 차이 자체의 표준오차가 아니다. 시간 정보 가용성 차이, Dropout에 의한 시간 특성 교란 등 가능한 원인을 분리한 추가 실험은 수행하지 않았다.
- 시간 특성 분석은 `hide_rate=0.0` 조건에서 실시했으며 학습은 `hide_rate=0.3` 조건이다. 이전 데이터 묶음과 이번 묶음의 점수는 평가 행과 학습 조건이 달라 직접적인 성능 증감으로 해석하지 않는다.
- 최신 `train_compare_intro.py`의 실행은 검증했다. 기존 `test_compare.py --analyze-overfitting`은 12월 3일 묶음의 `comparison_results/SmallLSTM_history.csv`가 없어 중단되는 것을 확인했다(실행 방법 10절 참고). 기존 스크립트의 Seed별 결과 호환성은 수정하지 않았으며, 신규 가중치의 독립적인 재추론은 수행하지 않았다.

## Validation 예측 비교 방법

2026-12-04에 기존 데이터 묶음(`common-input-f8-20261118`)의 두 모델 예측 CSV와 원본 Validation 데이터 299건을 `event_id` 기준으로 1:1 연결했다. 풀이별로 두 정답 확률의 절대 차이를 계산하고, 최댓값에 해당하는 모든 풀이를 선택한다.

선택한 풀이에 포함된 모든 등록 개념의 이름과 간격 확인 여부를 출력한다. 간격이 확인된 개념은 초 단위 값을 함께 표시하고, 그중 가장 짧은 간격을 가진 개념을 표시한다. 모델 시간 입력 `[gap_log, gap_known]`은 `make_model_inputs()`가 생성한 `time_features`에서 직접 읽는다. 두 모델의 정답 확률과 실제 정오답 사이의 절대오차를 비교하며, 개별 풀이의 상세 결과는 비공개로 공유한다.

로컬 비교 스크립트는 저장된 예측 CSV와 원본 Validation 데이터를 읽는다. 저장소 루트에서 다음 명령으로 결과를 재현할 수 있다.

```powershell
python -m experiments.kimjs85529_a11y.compare_prediction_example
```


## 입력 처리부터 학습·예측까지 내 코드 설명

아래 1~13절은 이전 실험의 구현 및 실행 기록이며, 최신 공통 학습 방식은 14절을 참고한다.

### 1. 공통 데이터 입력

`learning_server.input_example`의 `load()`와 `batch()`를 사용하여 실제 v8 AI Train 데이터를 읽는다.

모델 입력에는 과거 문제 ID, 개념, 정오답, 현재 문제 정보 및 시간 특성을 사용한다.

현재 문제의 정답은 모델 입력과 분리한다.

### 2. 시간 특성 전처리

현재 문제의 `query_concepts`, `query_gap_seconds`, `query_gap_known`을 이용하여 등록 개념의 확인된 최단 풀이 간격을 계산한다.

선택된 시간은 `[gap_log, gap_known]`으로 변환한다.

### 3. 모델 입력 생성

`make_model_inputs()`에서 기존 LSTM 입력과 시간 특성을 PyTorch 텐서로 변환한다.

### 4. TimeGapLSTM 순전파

기본 LSTM의 이력 인코더를 유지하고, 최종 Linear 계층에 시간 특성 두 개를 추가한다.

모델은 Logit을 반환하며, 정답 확률이 필요한 경우 sigmoid를 적용한다.

### 5. 기본 모델과 비교

`copy_baseline_weights()`로 공통 가중치를 복사하고 추가 시간 가중치를 0으로 초기화하여 초기 Logit이 일치하는지 확인한다.

### 6. 역전파 및 가중치 갱신

인공 입력에 대해 `BCEWithLogitsLoss()`를 계산하고 역전파를 수행한다.

SGD 1회 갱신 전후 시간 특성 가중치가 변경되는지 확인한다.

이는 학습 가능성을 확인하는 테스트이며 실제 데이터 학습은 아니다.

### 7. 실제 데이터 순전파

실제 AI Train 데이터 953건에 대해 Full Batch 방식으로 순전파를 수행한다.

출력 형상과 유한성을 검사하고 전체 기록 수가 일치하는지 확인한다.

### 8. 모델 저장·복원

`state_dict`를 임시 파일에 저장하고 새 모델 객체에 복원한 뒤 동일한 입력의 Logit이 일치하는지 확인한다.

### 9. 실제 데이터 학습·Early Stopping

`train_compare.py`에서 Seed 42, 동일 Full Batch, Adam(lr 0.001, weight_decay 0.001), Dropout 0.2, patience 20 조건으로 두 모델을 학습했다. 손실은 `BCEWithLogitsLoss`를 사용하고 최저 Validation Loss의 가중치를 저장했다.

### 10. 저장 가중치로 Validation·Test 예측

`test_compare.py`에서 최적 가중치를 복원한 뒤 `model.eval()`과 `torch.no_grad()`로 평가했다. 평가 Loss·Accuracy·Precision·Recall·F1·혼동행렬을 출력하고, 필요하면 Sigmoid 확률과 원본 `event_id`를 공식 채점용 CSV로 내보낸다.

### 11. 과적합 분석 및 공식 채점

학습 History CSV를 읽어 최적 Epoch 및 Train/Validation 격차를 비교하고 모델별 Loss·Accuracy 그래프를 생성한다. `learning_server.score`에 Validation 예측 CSV를 전달해 여섯 기준선과 비교하고, 표준오차·처음 보는 문제 평가 및 경고를 기록한다. 이 과정은 재학습하지 않는다.

### 12. 공통 Validation 채점 및 자동 저장

`train_compare.py`의 `score_model_validation()`은 최적 모델의 Validation Logit을 sigmoid 확률로 변환하고 `batch()`에서 반환된 `event_ids` 및 정답 개수와 일치하는지 확인한다. 두 모델에 각각 `score_validation()`을 호출하여 공식 점수와 예측 CSV를 자동 저장하고 `render()`로 결과를 출력한다. 기존 `test_compare.py`의 별도 평가·예측 기능은 유지한다.

### 13. 개론 재학습 및 공통 채점

`train_compare_intro.py`는 전체 데이터에서 학습한 기존 가중치를 불러와 개론 Validation에서 평가하고, 개론 Train으로 별도 재학습한 모델을 동일한 개론 Validation에서 평가한다. 오답 가중치 3.0을 학습 손실에만 적용하고, 가중치 없는 Validation Loss로 최적 Epoch를 선택한다. `score_validation()`에 개론 행의 `event_ids`, sigmoid 확률, `course="intro"`, `output_root`를 전달하고 `render()`로 공식 지표를 출력한다. 기존 모델과 재학습 모델의 점수는 서로 다른 모델 식별자로 저장한다.

### 14. 공통 학습 코드 활용 및 시간 특성 분석

최신 `train_compare_intro.py`는 공통 `run()`에 모델 생성 및 입력 변환 함수를 전달하여 두 모델을 학습·채점한다. 공통 코드가 데이터 로딩, Seed 설정, 학습, 최적 가중치 복원, 공식 채점과 Threshold 집계를 담당하고, 담당 모델 코드는 모델 구조 및 입력 변환과 결과 저장을 담당한다. `analyze_time_features.py`는 공통 `load_split()`과 기존 `make_model_inputs()`를 호출해 시간 특성의 집계 통계를 출력한다.

## 질문을 받고 바꾼 부분

| 확인 항목 | 구현 및 검증 방법 | 확인 결과 |
|---|---|---|
| 기본 모델 기준 불명확 | `SmallLSTM` 원본 커밋 SHA 기록 | 실제 Git 명령으로 확인 |
| 실행 조건 미기재 | 작업 기준 main SHA, Python·PyTorch 버전 기록 | 실제 실행 환경 확인 |
| 모델 파라미터 수 재확인 | AI Train Vocabulary 기준 19,884 / 19,886개 기록 | 파라미터 증가량 2개 확인 |
| 이전 테스트 결과의 재현성 | 커밋 `187d7ba`와 파일 차이 확인 후 테스트 재실행 | 테스트 1~10 통과 |
| 시간 미확인과 실제 0초 구분 | `[gap_log, gap_known]` 두 값 사용 | 전처리 및 모델 검증 통과 |
| 여러 개념의 시간 선택 | 등록 개념의 확인된 최단 간격 사용 | 전처리 테스트 통과 |
| UNK 시간 혼합 문제 | PAD·UNK 제외 정책 적용 | 테스트 7 통과 |
| UNK 제외에 따른 모델 입력 한계 | UNK만 시간이 확인된 경우에도 `[0.0, 0.0]`이 될 수 있음을 명시 | Train 0건, Validation 6건, Test 6건 확인 |
| 시간 특성 자료형 | Python float와 PyTorch float32 사용 | 테스트 통과 |
| 대량 입력 처리 | PyTorch 배치 연산 구현 | 10,000건 처리 테스트 통과 |
| 기존 모델 구조 유지 | `SmallLSTM` 상속 및 공통 가중치 복사 | 초기 Logit 일치 |
| 실제 데이터 처리 | AI Train 953건 순전파 검증 | 통과 |
| 저장·복원 검증 | 초기 모델 가중치 저장 및 복원 | 출력 일치 |
| 모델 테스트 간소화 | 주요 기능 검증 중심으로 정리 | 간소화 코드 실행 통과 |
| 기본 모델 설정 | 팀원 참고 SHA `ae1d76a9834b8a43bdcd9632a515275f25d61fc6` 및 Dropout 0.2 사용 | Dropout 호출 테스트 통과 |
| Dropout 적용 범위 | LSTM·현재 문제·시간 특성 결합 벡터 전체에 적용 | 학습 시 시간 특성 교란 가능성 및 평가 시 비활성화 명시 |
| 실제 학습 비교 | `train_compare.py`로 동일 조건에서 모델 2개 학습 | 최적 Epoch 360 / 336 기록 |
| 과적합 분석 파일 통합 | `analyze_overfitting.py` 기능을 `test_compare.py`에 통합 | 분석표·PNG 2개 저장 확인 |
| VSCode 직접 실행 오류 | `test_compare.py`의 `sys.path`에 저장소 루트 추가 | `learning_server` import 문제 대응; 모듈 방식 실행 성공 |
| 공식 Validation 채점 기록 | `learning_server.score` 결과와 기준선 6개, 표준오차·UNK 구간 경고 기록 | 두 모델 공식 Validation 실행 완료 |
| 최신 공통 main 기준 | `main`, `origin/main` SHA를 `1b896bb4f25899daf07eb9d277c19b9fa3481642`로 확인 | 2026-11-24 Git 명령 결과 |
| 실행 재검증 | 전처리·모델 테스트·Test 비교·과적합 통합 실행 | 세 명령 모두 정상 종료 |
| 재학습 SmallLSTM 모델 식별자 중복 | `small-lstm-retrained-v1`으로 변경 | 예측 CSV 내부 식별자 299건 확인 |
| Dropout에 따른 초기 출력 차이 | 별도 로컬 검증 코드에서 두 모델의 Dropout 비활성화 | 학습 모드 초기 Logit 일치, 최대 차이 0.0 |
| Validation 기준선 비교의 한계 | Validation에서 최적 Epoch 선택 후 동일 구간에서 평가했음을 명시 | 공식 채점 비교·해석 문단에 반영 |
| 기본 평가 구간 변경 | `--split` 기본값을 `validation`으로 변경 | 기본 Validation 299건, 명시적 Test 260건 평가 확인 |
| 공통 Validation 채점 적용 | `train_compare.py`에서 `score_validation()` 호출 및 모델별 식별자 구분 | 공식 채점 및 CSV·JSON 자동 저장 확인 |
| 기존 학습 결과 재현성 | 재학습 전후 가중치·학습 이력·그래프 SHA-256 비교 | 비교 대상 5개 파일 모두 일치 |
| 채점 호출 들여쓰기 오류 | 예측 개수 검증 조건문 밖으로 `score_validation()` 호출 이동 | 전체 모델 2개 공식 채점 및 완료 메시지 확인 |
| 결과·예측 폴더 경로 불일치 | 학습·평가·예측 비교 경로를 데이터 묶음 폴더 기준으로 통일 | 경로 일치 확인 및 학습 결과 저장 확인 |
| `output_root` 인자 지원 여부 | `inspect.signature(score_validation)` 확인 | `output_root=None`, `course=None` 지원 확인 |
| 개론 비교의 공통 채점기 사용 | `train_compare_intro.py`에서 공통 채점 및 `course="intro"` 적용 | 기존·재학습 모델 4개 공식 채점 완료 |
| 추가 실험 재현 및 결과 저장 | 전체 학습 후 개론 재학습 실행 | 최적 Epoch 및 ROC-AUC 재현, 공식 결과 폴더 6개 생성 확인 |
| 신규 공통 학습 요구 | 공통 코드 수정 없이 Seed 42·43·44 학습 | 두 모델 총 6회 공식 채점 완료 |
| 신규 자료 경로 적용 | 담당 파일 3개 경로 변경 및 기능 테스트 | 전체 AI Train 3,651건 검증 |
| 시간 특성 분포 확인 | `analyze_time_features.py` 추가 | Train 85.55%, Validation 17.80% 시간 확인 |
| 기준 확률별 오답 비교 | 공통 Threshold 출력 사용 | 24개 모델·Seed·Threshold 조합 확인 |
| 공통 코드 기능 검증 | `python -m unittest experiments.common.test_common -v` | 8개 모두 통과 |
| 시간 미확인 원인 구분 | `analyze_time_features.py`에서 등록 개념 및 UNK 시간 확인 여부 집계 | Validation 미확인 531건 = 455건 + UNK 제외 76건, 분류 검증 PASS |
| 기존 스크립트 경로 변경 영향 | `test_compare.py --analyze-overfitting` 실행 및 README 경로 명시 | 신규 자료의 기존 `comparison_results/SmallLSTM_history.csv` 부재 확인 |
| 기준선 대비 ROC-AUC 해석 | 공식 채점 JSON 6개의 기준선 대비 차이 및 두 종류 표준오차 비교 | Seed 42·44 모두 차이가 행 독립 표준오차보다 작으며 기준선 우수성은 확정하지 않음 |

담당 폴더의 기존 실험 파일 9개와 신규 분석 파일 1개는 다음과 같다.

- `inspect_gaps.py`
- `test_gaps.py`
- `model.py`
- `test_data_model.py`
- `train_compare.py`
- `test_compare.py`
- `README.md`
- `compare_prediction_example.py`
- `train_compare_intro.py`
- `analyze_time_features.py`

모델 구현 및 기능 검증, 실제 Recorded AI 데이터 학습, Validation·Test 자체 평가, 과적합 분석, 공식 Validation 채점을 완료했다. 이전 공개 PR에는 전처리·모델·학습·평가 코드와 실험 기록 README만 포함했다. 이번 공통 학습 실험도 실제 학습 데이터, 모델 가중치, 학습 이력 CSV, 그래프 이미지, 개별 예측 CSV 및 공식 채점 JSON을 공개 PR에 포함하지 않는다.

## 난이도 특성 추가 및 같은 사람 ROC-AUC 비교 (2026-12-09)

### 1. 작업 목적 및 변경 파일

기존 담당 모델인 `TimeGapLSTM`에 현재 문제의 난이도를 추가하여 정답 확률 예측 성능을 비교한다. 12월 9일 Slack 미션 안내(오후 2:59)에 따라 전체 ROC-AUC는 맞힌 비율 기준선 0.647과 비교하고, 같은 사람 ROC-AUC는 문제 추천 관점의 최소 기준인 0.5 초과 여부를 확인한다. 공통 안내의 같은 사람 맞힌 비율 기준선 0.590과도 별도로 비교한다. 기존 두 모델과 공통 학습·채점 코드는 변경하지 않는다.

| 비교 기준 | 값 | 출처 및 의미 |
|---|---:|---|
| 전체 ROC-AUC 기준선 | 0.647 | [공통 미션 안내](../../docs/LEARNING_MISSIONS.md), 최근 32개 풀이의 맞힌 비율 |
| 같은 사람 ROC-AUC 최소 기준 | 0.500 | 12월 9일 Slack 미션 안내, 무작위 순위 예측 수준 초과 |
| 같은 사람 ROC-AUC 기준선 | 0.590 | [공통 미션 안내](../../docs/LEARNING_MISSIONS.md), 최근 32개 풀이의 맞힌 비율 |

| 신규 파일 | 역할 |
|---|---|
| `difficulty_model.py` | 현재 난이도 전처리, `TimeGapDifficultyLSTM` 구현 및 초기 가중치 복사 |
| `test_difficulty_model.py` | 난이도 전처리, 순전파, 역전파, 실제 데이터 및 저장·복원 검증 |
| `difficulty_scoring.py` | 공통 지표 계산 함수 재사용 및 참가자별 ROC-AUC의 풀이 수 가중 평균 |
| `train_compare_difficulty.py` | 기존 공통 학습 함수로 세 모델 학습·채점 및 집계 결과 저장 |

### 2. 난이도 입력 및 모델 구조

공통 입력의 `query_difficulty`, `query_difficulty_known`을 사용한다. 현재 난이도 1, 2, 3은 `(difficulty - 1) / 2`로 정규화한다. 난이도 미확인 값은 `[0, 0]`으로 처리하여 난이도 1의 `[0, 1]`과 구분한다. 과거 문제의 난이도는 공통 입력에 존재하지만 이번 모델에는 추가하지 않았다.

| 난이도 | 정규화 값 | 확인 여부 |
|---|---:|---:|
| 1 | 0.0 | 1.0 |
| 2 | 0.5 | 1.0 |
| 3 | 1.0 | 1.0 |
| 미확인 | 0.0 | 0.0 |

`TimeGapDifficultyLSTM`은 `TimeGapLSTM`을 상속하고 기존 과거 풀이 상태, 현재 문제 임베딩·개념, 시간 특성에 난이도 특성 두 개를 결합한다. 결합 벡터에 기존 Dropout 0.2와 확장된 Linear 계층을 적용하여 Logit을 출력한다. 공통 초기 가중치를 복사하고 난이도 가중치 두 개를 0으로 초기화한다.

| 모델 | 최종 Linear 입력 차원 | 파라미터 수 |
|---|---:|---:|
| SmallLSTM | 383 | 32,128 |
| TimeGapLSTM | 385 | 32,130 |
| TimeGapDifficultyLSTM | 387 | 32,132 |

실제 Validation 646건의 초기 출력 검증에서 SmallLSTM과 TimeGapLSTM의 최대 차이는 `1.862645149230957e-09`, TimeGapLSTM과 신규 모델의 최대 차이는 0.0이었다.

### 3. 공통 학습 조건 및 실행 방법

Windows CPU 환경에서 기존 공통 조건을 유지하였다. 이전 GPU 실행 결과와 혼합하지 않고 이번 CPU 환경에서 학습한 세 모델끼리 비교한다.

| 항목 | 값 |
|---|---|
| 데이터 묶음 | `common-input-f8-ai-20261203` |
| Track / Course | `ai` / `intro` (개론) |
| Train / Validation | 3,647 / 646행 |
| Seed | 42, 43, 44 |
| History Length | 32 |
| Hide Rate | 0.3 (Train에 적용) |
| 정답 / 오답 가중치 | 1.0 / 3.0 (Train에 적용) |
| Optimizer | Adam |
| Learning Rate / Weight Decay | 0.001 / 0.001 |
| 최대 Epoch / Patience | 500 / 50 |
| Dropout | 0.2 |
| Embedding / Hidden | 16 / 16 |
| 학습 방식 | Full Batch |
| 최적 모델 선택 | 최저 Validation Loss (가중치 미적용) |

저장소 루트에서 다음 명령을 실행한다.

```powershell
python -m py_compile experiments/kimjs85529_a11y/difficulty_model.py
python -m py_compile experiments/kimjs85529_a11y/test_difficulty_model.py
python -m py_compile experiments/kimjs85529_a11y/difficulty_scoring.py
python -m py_compile experiments/kimjs85529_a11y/train_compare_difficulty.py
python -m experiments.kimjs85529_a11y.test_difficulty_model
python -m experiments.kimjs85529_a11y.train_compare_difficulty --help
python -u -m experiments.kimjs85529_a11y.train_compare_difficulty --seed 42
python -u -m experiments.kimjs85529_a11y.train_compare_difficulty --seed 43
python -u -m experiments.kimjs85529_a11y.train_compare_difficulty --seed 44
```

기본 데이터 경로가 다른 환경에서는 공통 `--dataset` 옵션으로 recorded 경로를 지정한다. `train_compare_difficulty.py`는 기존 `train_compare_intro.py`의 모델 생성 및 저장 함수와 `experiments.common.run`을 재사용한다.

### 4. 기능 및 실제 데이터 검증

| 테스트 | 결과 |
|---|---|
| 난이도 정규화 | PASS |
| 난이도 미확인 구분 | PASS |
| 잘못된 입력 8가지 검출 | PASS |
| 초기 출력 일치 및 파라미터 증가량 | PASS |
| 난이도 값의 Logit 반영 | PASS |
| 난이도 확인 여부의 Logit 반영 | PASS |
| UNK 문제의 난이도 반영 | PASS |
| 역전파 및 난이도 가중치 갱신 | PASS |
| 실제 Train·Validation Full Batch | PASS |
| 저장 및 복원 | PASS |

Seed 42, Hide Rate 0.3의 실제 데이터 검증에서 Train 난이도 특성 Shape는 `(3647, 2)`, Validation은 `(646, 2)`이며 모든 행의 난이도가 확인되었다. Train UNK 1,133행 및 Validation UNK 576행 모두 난이도 확인이 가능했다. 저장·복원 출력의 최대 차이는 0.0이었다. 인공 입력 역전파 검증의 가중치 갱신은 기능 확인이며 실제 학습 성능을 의미하지 않는다.

### 5. 같은 사람 ROC-AUC 평가 방법

전체 ROC-AUC, Log Loss, Brier, Accuracy 및 처음 보는 문제 ROC-AUC는 공식 채점 결과에서만 가져온다. 같은 사람 ROC-AUC는 공통 `starter.metrics()`를 참가자별로 호출하고 가중 평균만 추가로 계산한다. 공통 Validation의 `event_ids`와 원본 행을 연결하여 정답·Vocabulary·행 일치를 검증한다. 참가자별 ROC-AUC를 구하고 평가 가능한 참가자의 풀이 수로 가중 평균한다. 정답 또는 오답만 있는 참가자는 제외하며, 이번 평가에서는 제외된 행 없이 646행 모두 포함되었다. 참가자 정보는 평가에만 사용하고 개별 가명 및 Event ID를 출력하지 않는다.

전체 ROC-AUC 0.647과 같은 사람 ROC-AUC 0.590은 공통 안내에 명시된 맞힌 비율 기준선으로 사용하며 별도로 재계산하지 않는다. 같은 사람 ROC-AUC 0.5는 Slack 미션 안내의 최소 기준이며, 0.5 초과가 공통 기준선 0.590 초과를 의미하지는 않는다. 기존 학습 실행에서는 전체 ROC-AUC 일치 검증과 참고 기준선 계산도 수행했으나 최종 제출 코드에서는 해당 기능을 제거하였다. 아래 수치는 기존 실행에서 얻은 결과이다.

### 6. Seed별 공식 Validation 및 추가 평가 결과

| Seed | 모델 | Best Epoch | Stop Epoch | Log Loss | 전체 ROC-AUC | 같은 사람 ROC-AUC | 처음 보는 문제 ROC-AUC |
|---:|---|---:|---:|---:|---:|---:|---:|
| 42 | SmallLSTM | 79 | 129 | 0.524397 | 0.566038 | 0.522620 | 0.576524 |
| 42 | TimeGapLSTM | 77 | 127 | 0.527547 | 0.554479 | 0.508426 | 0.560166 |
| 42 | TimeGapDifficultyLSTM | 76 | 126 | 0.527241 | 0.518958 | 0.461914 | 0.514236 |
| 43 | SmallLSTM | 137 | 187 | 0.509189 | 0.655034 | 0.614766 | 0.671490 |
| 43 | TimeGapLSTM | 135 | 185 | 0.512882 | 0.645455 | 0.603752 | 0.659484 |
| 43 | TimeGapDifficultyLSTM | 132 | 182 | 0.512526 | 0.641239 | 0.598478 | 0.655295 |
| 44 | SmallLSTM | 75 | 125 | 0.520899 | 0.566425 | 0.501147 | 0.584071 |
| 44 | TimeGapLSTM | 74 | 124 | 0.523309 | 0.548729 | 0.477013 | 0.561322 |
| 44 | TimeGapDifficultyLSTM | 74 | 124 | 0.523540 | 0.509967 | 0.432875 | 0.512557 |

세 Seed의 산술 평균(출력된 소수점 여섯 자리 기준)은 다음과 같다.

| 모델 | Log Loss | 전체 ROC-AUC | 같은 사람 ROC-AUC | 처음 보는 문제 ROC-AUC | 전체 0.647 초과 (기준선) | 같은 사람 0.5 초과 (최소 기준) | 같은 사람 0.590 초과 (기준선) |
|---|---:|---:|---:|---:|---:|---:|---:|
| SmallLSTM | 0.518162 | 0.595832 | 0.546178 | 0.610695 | 1/3 | 3/3 | 1/3 |
| TimeGapLSTM | 0.521246 | 0.582888 | 0.529730 | 0.593657 | 0/3 | 2/3 | 1/3 |
| TimeGapDifficultyLSTM | 0.521102 | 0.556721 | 0.497756 | 0.560696 | 0/3 | 1/3 | 1/3 |

| 모델 | 같은 사람 ROC-AUC 평균 | 최소 기준 0.5 대비 차이 | 공통 기준선 0.590 대비 차이 |
|---|---:|---:|---:|
| SmallLSTM | 0.546178 | +0.046178 | -0.043822 |
| TimeGapLSTM | 0.529730 | +0.029730 | -0.060270 |
| TimeGapDifficultyLSTM | 0.497756 | -0.002244 | -0.092244 |

세 모델 모두 Seed 43에서만 같은 사람 공통 기준선 0.590을 초과했다. SmallLSTM과 TimeGapLSTM의 평균은 최소 기준 0.5를 초과했으나 공통 기준선에는 미달했다. 신규 모델의 평균은 두 기준 모두 미달했다. 이 비교는 기존 학습 결과를 사용하며 재학습하지 않는다.

난이도를 추가한 모델은 기존 TimeGapLSTM보다 평균 Log Loss가 약 0.000144 감소했지만 전체 ROC-AUC는 약 0.026166, 같은 사람 ROC-AUC는 약 0.031975, 처음 보는 문제 ROC-AUC는 약 0.032961 감소했다. 세 Seed 모두 난이도 추가 후 ROC-AUC가 감소했고, 신규 모델은 평균 기준 전체 기준선 0.647, 같은 사람 최소 기준 0.5 및 공통 기준선 0.590을 모두 초과하지 못했다.

| Seed | 신규 모델 전체 ROC-AUC | 0.647 대비 차이 | 행 독립 표준오차 | 가명 묶음 표준오차 |
|---:|---:|---:|---:|---:|
| 42 | 0.518958 | -0.128042 | 0.027579 | 0.053974 |
| 43 | 0.641239 | -0.005761 | 0.024922 | 0.050964 |
| 44 | 0.509967 | -0.137033 | 0.027693 | 0.068329 |

위 비교는 관측된 점수 차이의 기술적 비교이며, 표준오차만으로 모델 간 차이의 통계적 유의성을 판단하지 않는다.

### 7. 난이도 가중치 및 분포 분석

| 난이도 | Train 전체 / 정답 | Train 정답률 | Validation 전체 / 정답 | Validation 정답률 |
|---|---|---:|---|---:|
| 1 | 1,271 / 1,129 | 88.83% | 356 / 296 | 83.15% |
| 2 | 1,879 / 1,656 | 88.13% | 243 / 185 | 76.13% |
| 3 | 497 / 446 | 89.74% | 47 / 28 | 59.57% |

저장된 신규 모델의 최적 가중치에서 난이도에 해당하는 Linear 가중치를 확인하였다.

| Seed | 난이도 값 가중치 | 난이도 확인 여부 가중치 |
|---:|---:|---:|
| 42 | +0.05553773 | +0.05570699 |
| 43 | +0.05328957 | +0.05508577 |
| 44 | +0.05494116 | +0.05485878 |

세 Seed 모두 난이도 값 가중치가 양수였다. 평가 모드에서 다른 입력과 난이도 확인 여부가 같을 때 난이도 1에서 3으로 변경하면 해당 가중치만큼 Logit이 증가한다. Train에서는 난이도별 정답률이 유사하고 난이도 3의 정답률이 가장 높은 반면 Validation에서는 난이도가 높을수록 정답률이 감소한다. 이러한 분포 차이가 성능 저하에 영향을 미쳤을 가능성이 있으나, 다른 입력과 학습 과정의 영향도 있으므로 이를 유일한 원인으로 확정하지 않는다.

### 8. 결과 저장 및 검증 범위

결과는 데이터 묶음 폴더의 `comparison_results_difficulty/seed-42`, `seed-43`, `seed-44`에 저장된다. 각 Seed에는 최적 가중치 3개, 학습 이력 CSV 3개, 추가 평가 JSON 3개, `conditions.json`, `model_comparison.csv`, `model_comparison.json`, `threshold_comparison.csv`, `learning_curves.png`가 생성되었다. PowerShell 파일 목록에서 총 42개 파일의 존재 및 0보다 큰 파일 크기를 확인하였다. 공식 채점 로그에는 `.local/validation-results/2026-12-09/` 아래 모델별 결과 저장 경로가 출력되었다.

이번 실험은 개론 Validation 646행(오답 137행, 가명 5개)을 대상으로 하며, 처음 보는 문제는 전체 학습 번호표 기준 250개·576행이다. Validation Loss로 최적 Epoch를 선택하고 동일 Validation에서 평가했으므로 독립적인 일반화 성능을 확정할 수 없다. 독립 Test 및 AI 응용 256건 평가는 수행하지 않았다. 같은 사람 ROC-AUC의 별도 표준오차나 모델 간 유의성 검정은 수행하지 않았다. 현재 난이도를 최종 Linear에 추가하는 실험까지만 수행하였으며 추가 모델 구조 변경이나 재학습은 하지 않았다.

공개 PR에는 이번 신규 Python 파일 4개와 README만 포함한다. 실제 학습 데이터, 개별 풀이 기록, 모델 가중치, 예측 CSV, 공식 채점 JSON, 학습 이력 및 그래프는 공개 PR에 포함하지 않는다.

## 같은 난이도 정답 비율 특성 추가 및 비교 (2026-12-10)

### 1. 작업 목적 및 변경 파일

12월 10일 피드백에 따라 현재 문제의 난이도 자체 대신 같은 난이도의 과거 풀이 정답 비율(`same_difficulty_ratio`)을 SmallLSTM과 TimeGapLSTM의 최종 Linear 입력에 각각 추가한다. 입력 자체의 ROC-AUC를 확인하고 Seed 42·43·44에서 추가 전후를 비교한다. 이전 단순 난이도 실험은 위 기록으로 유지한다.

| 파일 | 역할 |
|---|---|
| `same_difficulty_model.py` | 공통 입력 특성 호출, 확장 모델 두 개 구현 및 초기 가중치 복사 |
| `train_compare_same_difficulty.py` | 공통 입력 평가, 네 모델 학습·채점 및 비교 결과 저장 |
| `README.md` | 실행 방법 및 결과 기록 |

공통 `experiments/common/`과 기존 담당 Python 파일은 수정 대상에서 제외한다.

### 2. 입력 특성 및 모델 구조

`experiments.common.input_signal.same_difficulty_ratio()`를 import하여 사용한다. 계산식을 다시 구현하지 않는다. 과거 풀이 중 현재 문제와 난이도가 같고 난이도가 확인된 풀이의 정답 수와 풀이 수를 이용하여 `(정답 수 + 0.8) / (풀이 수 + 1)`을 계산한다. 해당 이력이 없으면 0.8을 반환한다. 현재 문제의 정오답은 입력하지 않는다.

`to_inputs(raw, device)`에서 기존 `make_model_inputs()`의 결과에 공통 함수의 반환값을 `(batch_size, 1)` 형태의 float32 텐서로 추가하고 크기, 유한성 및 0~1 범위를 검증한다.

| 모델 | 최종 Linear 입력 |
|---|---|
| SmallLSTM | 기존 이력 상태 및 현재 문제 정보 |
| SmallSameDifficultyLSTM | SmallLSTM 입력 + 같은 난이도 정답 비율 |
| TimeGapLSTM | 기존 이력 상태 및 현재 문제 정보 + 시간 특성 두 개 |
| TimeGapSameDifficultyLSTM | TimeGapLSTM 입력 + 같은 난이도 정답 비율 |

확장 모델은 각각 기존 모델을 상속하고 공통 가중치와 FC 편향을 복사하며 신규 FC 가중치 한 개를 0으로 초기화한다. 기존 결합 벡터 전체에 적용하는 Dropout 위치를 유지한다. 평가 모드에서 초기 출력 일치를 검사하며 학습 모드에서는 입력 차원 증가에 따라 Dropout 마스크가 달라질 수 있다.

### 3. 공통 학습 조건 및 실행 방법

| 항목 | 값 |
|---|---|
| 데이터 묶음 | `common-input-f8-ai-20261203` |
| Track / Course | ai / intro |
| Train / Validation 개론 / Validation 응용 | 3,647 / 646 / 256행 |
| Seed | 42, 43, 44 |
| History Length | 32 |
| Hide Rate | 0.3 (Train에 적용) |
| 정답 / 오답 가중치 | 1.0 / 3.0 (Train에 적용) |
| Learning Rate / Weight Decay | 0.001 / 0.001 |
| 최대 Epoch / Patience | 500 / 50 |
| Dropout | 0.2 |
| 실행 환경 | Windows / CPU |

공통 `conditions.py`의 기본값을 사용하고 Seed만 실행 옵션으로 변경한다. 저장소 루트에서 다음 명령을 실행했다.

```powershell
python -m experiments.common.input_signal --dataset "C:\study-data\common-input-f8-ai-20261203\recorded" --track ai --length 32 --signals past_ratio easy_score same_difficulty_ratio
python -m py_compile experiments/kimjs85529_a11y/same_difficulty_model.py
python -m py_compile experiments/kimjs85529_a11y/train_compare_same_difficulty.py
python -m experiments.kimjs85529_a11y.train_compare_same_difficulty --help
python -c "from experiments.common.conditions import Conditions, describe; print(describe(Conditions()))"
python -u -m experiments.kimjs85529_a11y.train_compare_same_difficulty --seed 42
python -u -m experiments.kimjs85529_a11y.train_compare_same_difficulty --seed 43
python -u -m experiments.kimjs85529_a11y.train_compare_same_difficulty --seed 44
```

각 학습 명령은 네 모델을 차례로 학습한다. `measure()`로 입력 자체의 ROC-AUC를 가져오며, 모델 및 맞힌 비율 기준선의 전체·같은 사람 ROC-AUC는 공통 `run()`의 `compared` 반환값을 사용한다. 평가 기준값을 코드에 직접 선언하지 않고 기준값과 모델 점수의 차이만 계산한다. 공통 학습은 개론 Validation으로 최적 모델을 선택하고 같은 모델로 응용 Validation도 평가한다. 입력 자체의 평가에서는 공통 `measure()`가 Hide Rate를 0으로 설정한다.

### 4. 입력 자체의 ROC-AUC 측정

| 입력 | 구간 | 행 수 | 전체 ROC-AUC | 같은 사람 ROC-AUC |
|---|---|---:|---:|---:|
| past_ratio | train intro | 3647 | 0.670495 | 0.591246 |
| easy_score | train intro | 3647 | 0.498460 | 0.492449 |
| same_difficulty_ratio | train intro | 3647 | 0.634808 | 0.563580 |
| past_ratio | validation intro | 646 | 0.646968 | 0.590193 |
| easy_score | validation intro | 646 | 0.585347 | 0.605461 |
| same_difficulty_ratio | validation intro | 646 | 0.625823 | 0.596879 |
| past_ratio | validation app | 256 | 0.664424 | 0.595601 |
| easy_score | validation app | 256 | 0.585810 | 0.646142 |
| same_difficulty_ratio | validation app | 256 | 0.640371 | 0.598793 |

스터디장이 전달한 `easy_score`, `same_difficulty_ratio`의 12개 수치가 소수점 셋째 자리까지 일치했고 세 Seed의 입력 평가 결과도 동일했다. Train에서 `easy_score`는 무작위 순위 예측 수준에 가까웠지만 `same_difficulty_ratio`는 전체 0.634808, 같은 사람 0.563580으로 정오답을 구분하는 신호가 관찰됐다.

### 5. 기능 및 실행 검증

| Seed | SmallLSTM 추가 전후 초기 Logit 최대 차이 | TimeGapLSTM 추가 전후 초기 Logit 최대 차이 | 각각 추가된 파라미터 |
|---:|---:|---:|---:|
| 42 | 1.86264514923e-09 | 0 | 1 |
| 43 | 0 | 0 | 1 |
| 44 | 0 | 0 | 1 |

문법 검사와 실행 옵션 확인을 통과했다. 실제 개론 Validation의 초기 출력 비교 6건에서 `torch.testing.assert_close(atol=1e-6, rtol=1e-6)` 및 신규 가중치 0 초기화, 파라미터 증가량 검증을 통과했다.

### 6. Seed별 개론 Validation 결과

| Seed | 모델 | Best Epoch | Stop Epoch | Validation Loss | 전체 ROC-AUC | 같은 사람 ROC-AUC |
|---:|---|---:|---:|---:|---:|---:|
| 42 | SmallLSTM | 79 | 129 | 0.524397 | 0.566038 | 0.522620 |
| 42 | SmallSameDifficultyLSTM | 78 | 128 | 0.522944 | 0.562180 | 0.522676 |
| 42 | TimeGapLSTM | 77 | 127 | 0.527547 | 0.554479 | 0.508426 |
| 42 | TimeGapSameDifficultyLSTM | 76 | 126 | 0.526128 | 0.555641 | 0.510716 |
| 43 | SmallLSTM | 137 | 187 | 0.509189 | 0.655034 | 0.614766 |
| 43 | SmallSameDifficultyLSTM | 137 | 187 | 0.506307 | 0.661688 | 0.621255 |
| 43 | TimeGapLSTM | 135 | 185 | 0.512882 | 0.645455 | 0.603752 |
| 43 | TimeGapSameDifficultyLSTM | 133 | 183 | 0.511351 | 0.649657 | 0.604427 |
| 44 | SmallLSTM | 75 | 125 | 0.520899 | 0.566425 | 0.501147 |
| 44 | SmallSameDifficultyLSTM | 75 | 125 | 0.519738 | 0.570820 | 0.517966 |
| 44 | TimeGapLSTM | 74 | 124 | 0.523309 | 0.548729 | 0.477013 |
| 44 | TimeGapSameDifficultyLSTM | 74 | 124 | 0.522229 | 0.552443 | 0.488886 |

Validation Loss 및 Epoch는 학습 로그, ROC-AUC는 공통 비교 결과의 출력값을 사용했다.

| Seed | 모델 | 전체 ROC-AUC 변화 (추가 후 - 전) | 같은 사람 ROC-AUC 변화 (추가 후 - 전) |
|---:|---|---:|---:|
| 42 | SmallLSTM | -0.003858 | +0.000056 |
| 42 | TimeGapLSTM | +0.001162 | +0.002290 |
| 43 | SmallLSTM | +0.006654 | +0.006489 |
| 43 | TimeGapLSTM | +0.004202 | +0.000675 |
| 44 | SmallLSTM | +0.004395 | +0.016819 |
| 44 | TimeGapLSTM | +0.003714 | +0.011873 |

차이는 표시된 소수점 여섯 자리 값을 기준으로 계산했으므로 공통 로그의 차이와 마지막 자리에서 다를 수 있다.

세 Seed의 산술 평균은 다음과 같다.

| 모델 | 평균 전체 ROC-AUC | 평균 같은 사람 ROC-AUC |
|---|---:|---:|
| SmallLSTM | 0.595832 | 0.546178 |
| SmallSameDifficultyLSTM | 0.598229 | 0.553966 |
| TimeGapLSTM | 0.582888 | 0.529730 |
| TimeGapSameDifficultyLSTM | 0.585914 | 0.534676 |

SmallLSTM은 전체 ROC-AUC 2/3, 같은 사람 ROC-AUC 3/3에서 상승했고 TimeGapLSTM은 두 지표 모두 3/3에서 상승했다. 평균 변화는 SmallLSTM 전체 +0.002397 / 같은 사람 +0.007788, TimeGapLSTM 전체 +0.003026 / 같은 사람 +0.004946이다.

### 7. 입력 기준선과 모델 비교

개론 Validation의 공통 평가 결과를 비교 기준으로 사용한다.

| 기준 | 전체 ROC-AUC | 같은 사람 ROC-AUC |
|---|---:|---:|
| past_ratio (맞힌 비율 기준선) | 0.646968 | 0.590193 |
| easy_score | 0.585347 | 0.605461 |
| same_difficulty_ratio | 0.625823 | 0.596879 |

| 모델 | 전체 past_ratio 초과 | 같은 사람 past_ratio 초과 | 전체 easy_score 초과 | 같은 사람 easy_score 초과 |
|---|---:|---:|---:|---:|
| SmallLSTM | 1/3 | 1/3 | 1/3 | 1/3 |
| SmallSameDifficultyLSTM | 1/3 | 1/3 | 1/3 | 1/3 |
| TimeGapLSTM | 0/3 | 1/3 | 1/3 | 0/3 |
| TimeGapSameDifficultyLSTM | 1/3 | 1/3 | 1/3 | 0/3 |

신규 두 모델은 Seed 43에서 전체 맞힌 비율 기준선(약 0.647)을 초과했다. 평균 전체 ROC-AUC는 두 신규 모델 모두 `easy_score`보다 높지만 맞힌 비율 기준선과 `same_difficulty_ratio` 단독 점수보다 낮았다. 평균 같은 사람 ROC-AUC는 세 입력 기준 모두에 미달했다. Seed 43의 SmallSameDifficultyLSTM은 전체 0.661688, 같은 사람 0.621255로 두 지표에서 세 입력 기준을 모두 초과했다. TimeGapSameDifficultyLSTM은 Seed 43에서 같은 사람 `easy_score` 기준에는 미달했다.

### 8. 응용 Validation 결과

개론에서 학습한 최적 모델을 응용 Validation 256행에 적용한 공통 평가 결과이다.

| Seed | 모델 | 전체 ROC-AUC | 같은 사람 ROC-AUC |
|---:|---|---:|---:|
| 42 | SmallLSTM | 0.659496 | 0.646260 |
| 42 | SmallSameDifficultyLSTM | 0.651713 | 0.630964 |
| 42 | TimeGapLSTM | 0.653942 | 0.641312 |
| 42 | TimeGapSameDifficultyLSTM | 0.646785 | 0.626329 |
| 43 | SmallLSTM | 0.690472 | 0.665256 |
| 43 | SmallSameDifficultyLSTM | 0.687148 | 0.659381 |
| 43 | TimeGapLSTM | 0.693914 | 0.668065 |
| 43 | TimeGapSameDifficultyLSTM | 0.692154 | 0.658912 |
| 44 | SmallLSTM | 0.694149 | 0.648656 |
| 44 | SmallSameDifficultyLSTM | 0.670721 | 0.638875 |
| 44 | TimeGapLSTM | 0.685544 | 0.646569 |
| 44 | TimeGapSameDifficultyLSTM | 0.666184 | 0.633563 |

| 모델 | 평균 전체 ROC-AUC | 평균 같은 사람 ROC-AUC |
|---|---:|---:|
| SmallLSTM | 0.681372 | 0.653391 |
| SmallSameDifficultyLSTM | 0.669861 | 0.643073 |
| TimeGapLSTM | 0.677800 | 0.651982 |
| TimeGapSameDifficultyLSTM | 0.668374 | 0.639601 |

응용 Validation에서는 두 모델 모두 세 Seed에서 특성 추가 후 전체 및 같은 사람 ROC-AUC가 감소했다. 개론에서 관찰한 개선이 응용으로 이어지지 않았다.

### 9. 결과 저장 및 검증 범위

결과는 데이터 묶음 폴더의 `comparison_results_same_difficulty/seed-42`, `seed-43`, `seed-44`에 저장했다. 각 Seed에는 `input_signal_comparison.csv`, `model_comparison.csv`, 네 모델의 `*_best.pt`와 `*_history.csv`가 생성됐다. PowerShell로 Seed별 10개, 총 30개 파일의 존재와 빈 파일 0개를 확인했다. 공식 채점 로그에서 `.local/validation-results/2026-12-10/` 아래 12개 모델별 저장 경로를 확인했다. 같은 Seed로 재실행하면 Seed별 비교 결과 및 가중치를 덮어쓸 수 있다.

개론 Validation에서 특성 추가 후 두 모델의 평균 ROC-AUC와 같은 사람 ROC-AUC가 소폭 증가했다. 그러나 평균 맞힌 비율 기준선을 넘지 못했고 응용 Validation에서는 감소했다. 개론 Validation은 최적 Epoch 선택과 평가에 함께 사용했으며, 독립 Test 평가, 새로운 학습자에 대한 일반화 검증, 저장된 가중치의 독립적인 재추론 및 모델 간 통계적 유의성 검정은 수행하지 않았다. 기존 단순 난이도 모델의 가중치 제거 재채점은 이번 실험에서 별도로 재현하지 않았다.

공개 PR에는 신규 Python 파일 두 개와 README만 포함한다. 실제 학습 데이터, 개별 풀이 기록, 모델 가중치, 예측 CSV, 공식 채점 JSON 및 학습 이력은 공개 PR에 포함하지 않는다.
