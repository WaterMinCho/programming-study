# wamangdoo - Transformer 실험 기록

> **2026-12-07 안내**: `train.py`의 전체 학습·검증과 채점은 세 모델이 같이 쓰는 [공통 코드](../common/README.md)로 합니다. 기본 자료는 12월 3일 묶음(`common-input-f8-ai-20261203`)이고, 학습 구간의 문제 번호를 30% 가립니다. 옵션은 공통 코드의 이름을 따릅니다. `--epochs`는 `--max-epochs`로 바뀌었고, 학습은 전체 배치로만 하므로 `--batch-size`는 없어졌습니다. 소량 과적합 확인과 저장·불러오기 확인은 이 폴더의 `train.py`에 남아 있고, 소량 확인은 문제 번호를 가리지 않은 학습 구간 앞 32건으로 합니다. 아래 기록의 수치는 11월 30일 묶음이나 그 전 자료로 낸 값입니다. 11월 30일 묶음의 값을 다시 내려면 `--dataset`에 그 묶음의 `recorded` 경로를 주고 `--hide-rate 0`을 붙입니다.

- 담당 모델: Transformer
- 담당 이슈: https://github.com/WaterMinCho/programming-study/issues/120
- 이전 입력 확인 PR: https://github.com/WaterMinCho/programming-study/pull/189
- 모델·학습 구현 PR: https://github.com/WaterMinCho/programming-study/pull/320 (머지 완료), https://github.com/WaterMinCho/programming-study/pull/353 (머지 완료)
- 개인 모델 저장소 주소: https://github.com/wamangdoo/learning-transformer
- README 고정 주소: https://github.com/wamangdoo/learning-transformer/blob/f601a2541c141995a0f29ff23cbf6b6e51876d41/README.md
- 현재 단계: 경량 Transformer(`model.py`), 학습 전 예측(`run.py`), 모델 단위 테스트(`test_model.py`, 12건 통과), 공통 코드(`experiments/common`) 연동 학습·검증(`train.py`) 구현 완료, **12월 3일 묶음(`common-input-f8-ai-20261203`) `input_signal.py` 개념 신호 측정 및 `same_concept_rate` + `seen_concept` 2칸 `fc` 결합(`0` 초기화 · `<PAD>`/`<UNK>` 제외) 3-seed 검증 완료**

## 모델 구현, 예측 확인 및 학습·저장·불러오기 (`model.py` / `run.py` / `test_model.py` / `train.py`)

### 1. 파일 구성 및 직접 구현한 부분
- **직접 구현한 코드 (`experiments/wamangdoo/`)**
  - `model.py`: `SmallTransformer` 모델 본체 (과거 풀이 인코딩 + 이번 문제 결합 후 `logits` 반환)
  - `run.py`: 합성 자료(`learning-demo-f8`)에서 핵심 6개 입력을 골라 `set_seed(42)`와 `get_device()`(`cuda` / `mps` / `cpu`) 적용 후 배치 단위로 `.to(device)` 이동해 학습 전 예측 확률 출력
  - `test_model.py`: 일부/전원 빈 이력, 평가 모드 패딩 변경 불변성, 과거 풀이 순서(위치 정보) 반영 및 `train.py` 3개 함수 빈 입력(`rows=[]`) `ValueError` 방어 검증 (`unittest`)
  - `train.py`: 합성 자료(`learning-demo-f8`, CLI `--dataset`/`--track`으로 전환 가능)의 `train` / `validation` 구간으로 소량 과적합 확인(`evaluate_one_epoch` 재측정 포함), 풀배치 기본값(`--batch-size 0`, 1 epoch = 1 step) 학습·검증 및 Early Stopping(`--patience 50`), 학습 오답 가중치(`3.0`), AI 개론(`course == "intro"`) 필터, CPU·평가 모드 저장·불러오기(`torch.save` / `torch.load`) 최대 오차 확인, 공통 검증 채점기(`score_validation`) 호출 및 결과 자동 저장
- **참고·사용한 공통 코드**
  - 공통 데이터 로딩 및 배치 생성: `learning_server.input_example` (`load`, `batch`)
  - 공통 검증 채점 및 결과 저장: `learning_server.score` (`score_validation`, `render`)
  - 비교 기준 입력 차원(`embed_num=16`, `hidden_num=16`) 및 학습 설정 기준: `experiments/michae18/model.py` (`SmallLSTM`), `experiments/michae18/train.py`, [PR #352](https://github.com/WaterMinCho/programming-study/pull/352)의 `experiments/michae18/constants.py` (`Modelconfig`, `Trainconfig`)

### 2. 실행 조건 및 환경
| 항목                         | 실제 사용한 값                                                                                                                                                                                |
| -------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 자료 묶음 및 구분                 | `..\learning-demo-f8` (합성 자료, `synthetic: true`, `features_version: 8`, `question_min_count: null`, 끼운 변형 행 없음)                                                                         |
| 묶음 `manifest.json` SHA-256 | `b00f5cfd0a1b35f123c4707e813210eddbb9bd286dcf15a7f31608e1bc572d31`                                                                                                                      |
| 과목 / 분할 / 건수 / 이력 길이       | `python` / `train` 8건 (`run.py`, `train.py`), `validation` 2건 (`train.py`) / `length=32`                                                                                                |
| 시드 / 장치 / 모드               | `set_seed(42)` (`random`/`numpy`/`torch`/`cuda`/`mps`), `get_device()`, 학습 `model.train()` / 검증·예측 `model.eval()` + `torch.no_grad()`                                                   |
| 모델 설정 및 파라미터 수             | `embed_num=16`, `hidden_num=16`, `nhead=4`, `num_layers=2`, `dim_feedforward=32`, `max_len=128`, `dropout=0.1` / 총 `6,916`개 (`learning-demo-f8` 기준 `num_questions=3`, `num_concepts=3`) |
| 학습 설정 (`train.py`)         | `nn.BCEWithLogitsLoss()` (학습 시 오답 가중치 `3.0` 적용 `weight=torch.where(train_targets == 0, 3.0, 1.0)`, 평가·검증은 가중치 미적용), `Adam(lr=1e-3, weight_decay=1e-3)`, 최대 `500` epoch, Early Stopping `patience=50`, `batch_size=0` (풀배치, 1 epoch = 1 step) |
| Python / PyTorch 버전        | 로컬: `Python 3.13.15` / `pytorch: 2.15.0+cu132`<br>Colab: `Python 3.13.16` / `torch.__version__: 2.14.1+cu130` |
| OS와 장비                     | 로컬: `Windows` / 학습·순전파 `GTX 1660 Ti` (`cuda`), 저장·불러오기 비교 `CPU`<br>Colab: `Linux` / `Tesla T4` (`cuda`) |

> `nn.TransformerEncoder`의 `enable_nested_tensor=False` 옵션은 PyTorch 버전에 따라 동작이나 패딩 오차 결과가 달라질 수 있어 실제 `torch.__version__` 출력값을 함께 기록했습니다.

### 3. 입력을 9개에서 6개로 변경한 이유
- `#189` README에서는 `courses`, `query_course`, `lengths`까지 포함한 9개 입력을 계획했으나, 이번 구현에서는 아래 두 가지 이유로 **6개(`questions`, `concepts`, `results`, `mask`, `query_question`, `query_concepts`)**만 사용했습니다.
  1. **`courses`, `query_course` 제외**: `michae18`님의 LSTM 모델과 동일한 정보 조건에서 모델 구조 차이(LSTM vs Transformer)만 비교하기 위해 과정 정보 2개를 기본 실험에서 뺐습니다.
  2. **`lengths` 제외**: LSTM은 `pack_padded_sequence`에 `lengths`가 필요하지만, Transformer는 `mask`(`True`/`False`)만으로 빈 이력 판별·패딩 가림·실제 개수 평균을 모두 처리할 수 있어 `lengths`를 제외했습니다.
- 이번 문제의 실제 정오답(`targets`)은 데이터 누수 방지를 위해 모델 입력에 포함하지 않았습니다.

### 4. 하이퍼파라미터 및 구조 선택 이유 (`model.py`)
- `embed_num=16`, `hidden_num=16`: `michae18`님 LSTM과 차원을 동일하게 맞췄습니다.
- `nhead=4`: `hidden_num=16`을 균등하게 나눌 수 있는 약수로 선택했습니다 (`16 ÷ 4 = 4`).
- `dim_feedforward=32` (`hidden_num * 2`), `num_layers=2`, `dropout=0.1`: 소규모 데이터에서 파라미터가 많아져 과적합되는 것을 줄이기 위해 기본 4배 대신 2배로 줄였습니다.
- `max_len=128`: 공통 입력의 최대 이력 보관 개수(`128`)에 맞췄습니다.
- `forward()` 반환값: 추후 학습 단계에서 `nn.BCEWithLogitsLoss`를 바로 연결할 수 있도록 시그모이드 전 로짓(`logits`)을 반환하고, 확률 확인(`run.py`, `test_model.py`, `predict_probabilities`)에서만 `torch.sigmoid()`를 적용했습니다.
- **입력 장치 이동 분리**: `encode_history()`와 `forward()` 안에서 매 호출마다 `torch.as_tensor(..., device=device)`를 실행하지 않고, 호출부(`run.py` 및 `train.py`)에서 모델과 배치를 한 번에 `.to(device)`로 옮기도록 분리해 CPU↔GPU(CUDA/MPS) 반복 복사 병목을 방지했습니다.

### 5. 다른 사람이 실행할 방법과 실제 출력

#### 학습 전 예측 및 모델 단위 테스트 (`run.py` / `test_model.py`)
> 아래 출력은 **로컬 환경 (`Windows` / `Python 3.13.15` / `pytorch: 2.15.0+cu132` / `GTX 1660 Ti (cuda)`)**에서 실행한 결과이며, **학습 전 초기 가중치 상태**의 순전파·구조 검증 결과입니다.

```powershell
python -m learning_server.starter --synthetic --out ..\learning-demo-f8
python -m experiments.wamangdoo.run
```
```text
예측 확률: [0.306706, 0.169384, 0.217735, 0.263737]
예측 확률: [0.306706, 0.169384, 0.205219, 0.260501]
```
- 배치 1(`rows[:4]`)과 배치 2(`rows[4:8]`) 모두 `NaN` 없이 `0 ~ 1` 사이 확률 4개씩 출력됨을 확인했습니다.

```powershell
python -m unittest experiments.wamangdoo.test_model -v
```
```text
test_all_empty_history (experiments.wamangdoo.test_model.TestSmallTransformer.test_all_empty_history) ... ok
test_evaluate_one_epoch_empty_rows_raises_value_error (experiments.wamangdoo.test_model.TestSmallTransformer.test_evaluate_one_epoch_empty_rows_raises_value_error) ... ok
test_mixed_empty_history (experiments.wamangdoo.test_model.TestSmallTransformer.test_mixed_empty_history) ... ok
test_padding_does_not_change_prediction (experiments.wamangdoo.test_model.TestSmallTransformer.test_padding_does_not_change_prediction) ... ok
test_position_order_changes_prediction (experiments.wamangdoo.test_model.TestSmallTransformer.test_position_order_changes_prediction) ... ok
test_predict_probabilities_empty_rows_raises_value_error (experiments.wamangdoo.test_model.TestSmallTransformer.test_predict_probabilities_empty_rows_raises_value_error) ... ok
test_train_one_epoch_empty_rows_raises_value_error (experiments.wamangdoo.test_model.TestSmallTransformer.test_train_one_epoch_empty_rows_raises_value_error) ... ok

----------------------------------------------------------------------
Ran 7 tests in 2.455s

OK

[2] 모든 과거 자리가 비어도 유효한 확률이 나오는지 확인: [0.46056756377220154, 0.509726345539093, 0.5697569251060486, 0.402774840593338]

[1] 합성 예제 4개에서 확률 4개 확인: [0.46056756377220154, 0.5378527641296387, 0.675672173500061, 0.5214458107948303]

[3] 평가 모드에서 패딩 변경 전: [0.46056756377220154, 0.5378527641296387, 0.675672173500061, 0.5214458107948303]
    평가 모드에서 패딩 변경 후: [0.46056756377220154, 0.5378527641296387, 0.675672173500061, 0.5214458107948303]

[4] 순서 A (1번O -> 2번X): 0.675672173500061
    순서 B (2번X -> 1번O): 0.6690245270729065
```
- `num_questions=5`(허용 번호 `0~4`) 축소 조건에서 모델 구조 4개 + `train.py` 빈 입력(`rows=[]`) `ValueError` 방어 3개, 총 7개 테스트 모두 통과했습니다.
  - `[1]` 일부 빈 이력 포함 4명 확률: `[0.460568, 0.537853, 0.675672, 0.521446]`
  - `[2]` 전원 빈 이력(`mask` 전부 `False`) 4명 확률: `[0.460568, 0.509726, 0.569757, 0.402775]` (`NaN` 없음)
  - `[3]` 평가 모드 패딩 변경 전/후 확률: 두 경우 일치 (오차 `<= 1e-6`)
  - `[4]` 위치 정보(과거 풀이 순서) 변경 결과: 순서 A(`1번O -> 2번X`) `0.675672` vs 순서 B(`2번X -> 1번O`) `0.669025` (순서 반영 확인)
  - `[5~7]` `train_one_epoch`, `evaluate_one_epoch`, `predict_probabilities`에 `rows=[]` 전달 시 `ZeroDivisionError` 대신 `ValueError` 발생 확인

#### 학습·검증, 저장·불러오기 및 공통 검증 채점 (`train.py`)
> 아래 출력은 **로컬 환경 (`Windows` / `Python 3.13.15` / `pytorch: 2.15.0+cu132` / `GTX 1660 Ti (cuda)`, `[3]` 저장·불러오기 비교는 `CPU`)**에서 **합성 자료(`learning-demo-f8`, `python`, `train` 8건 / `validation` 2건)**로 실행한 결과입니다.

```powershell
python -m experiments.wamangdoo.train --dataset ..\learning-demo-f8 --track python --patience 20 --wrong-weight 1.0 --course all
```
```text
[1] 소량(8건) 과적합 확인: epoch 1 손실 1.024027 -> epoch 200 학습 손실 0.210206
    학습 종료 후 평가 모드(eval) 손실: 0.191674 (acc=0.8750)

[2] 학습·검증 시작 (track=python, course=all, device=cuda, full-batch (1 epoch = 1 step), train=8건, validation=2건, lr=0.001, weight_decay=0.001, wrong_weight=1.0, dropout=0.1, patience=20)
  early stopping at epoch 29 (best_epoch=9, best_val_loss=0.694010)
  epoch   1 | w_train_loss: 1.118497 | train_loss: 1.044350 (acc=0.2500) | val_loss: 0.832043 (acc=0.5000)
  epoch   9 | w_train_loss: 0.803565 | train_loss: 0.765433 (acc=0.5000) | val_loss: 0.694010 (acc=0.5000)
  epoch  29 | w_train_loss: 0.707833 | train_loss: 0.696444 (acc=0.5000) | val_loss: 0.775701 (acc=0.5000)

[3] 저장·불러오기 확인 (CPU, eval 모드)
  저장 전 예측 확률 (앞 2건 / 전체 2건): [0.48335, 0.483669]
  불러온 뒤 예측 확률 (앞 2건 / 전체 2건): [0.48335, 0.483669]
  최대 절대 차이: 0.00000000 (기준 <= 0.000001)

[4] 공통 검증 채점 결과
python validation 구간: 2행, 오답 1행, 가명 2개, 끼운 변형 0행 (자료 버전 8, 묶음 b00f5cfd0a1b)
합성 자료입니다. 실행 확인용이며 모델 비교 근거로 쓰지 않습니다.
표의 값: 값 ± 행 독립 표준오차 / 가명 묶음 표준오차
이름 | 로그 손실 | Brier | ROC-AUC | 정확도
small-transformer-2026-12-07-v7 | 0.6940 ± 0.0330 / 0.0330 | 0.2504 ± 0.0165 / 0.0165 | 0.0000 ± 0.0000 / 계산할 수 없음 | 0.5000 ± 0.3536 / 0.5000
majority | - | 0.5000 ± 0.5000 / 0.5000 | - | 0.5000 ± 0.3536 / 0.5000
overall-mean | 0.8370 ± 0.5493 / 0.5493 | 0.3125 ± 0.2500 / 0.2500 | 0.5000 ± 0.5000 / 계산할 수 없음 | 0.5000 ± 0.3536 / 0.5000
per-question | 0.8370 ± 0.5493 / 0.5493 | 0.3125 ± 0.2500 / 0.2500 | 0.5000 ± 0.5000 / 계산할 수 없음 | 0.5000 ± 0.3536 / 0.5000
per-concept | 0.8370 ± 0.5493 / 0.5493 | 0.3125 ± 0.2500 / 0.2500 | 0.5000 ± 0.5000 / 계산할 수 없음 | 0.5000 ± 0.3536 / 0.5000
per-participant | 0.8370 ± 0.5493 / 0.5493 | 0.3125 ± 0.2500 / 0.2500 | 0.5000 ± 0.5000 / 계산할 수 없음 | 0.5000 ± 0.3536 / 0.5000
past-concept-ratio-v1 | 0.7520 ± 0.3466 / 0.3466 | 0.2778 ± 0.1667 / 0.1667 | 0.5000 ± 0.5000 / 계산할 수 없음 | 0.5000 ± 0.3536 / 0.5000
이 구간은 오답 1행, 가명 2개라 모델 비교 근거로 쓰기 어렵습니다.

처음 보는 문제(학습 번호표에 없는 문제) 0개: 0행, 오답 0행, 가명 0개, 끼운 변형 0행
처음 보는 문제 행이 없어 표를 내지 않습니다.
검증 결과 저장: .local\validation-results\2026-12-07\small-transformer-2026-12-07-v7
```

- **학습·검증 구현 선택 이유 및 에포크 루프 구조**:
  - `train.py`의 `main()`은 두 개의 독립된 에포크 루프로 구성되어 있습니다. 1단계에서는 임시 모델(`check_model`)로 소량(최대 32건)을 `lr=3e-3`으로 200 epoch 학습한 뒤 `evaluate_one_epoch_tensors`로 평가 모드 손실을 재측정해 학습 코드가 정상 수렴하는지 먼저 점검합니다(`--skip-overfit-check`로 생략 가능). 그다음 2단계에서는 `set_seed(42)`로 난수를 다시 고정하고 완전히 새로운 `model`을 생성해 `michae18`님 `main` 기준과 동일한 풀배치(1 epoch = 1 step, `--batch-size 0`), `Adam(lr=1e-3, weight_decay=1e-3)`, 최대 `500` epoch, Early Stopping(`--patience 50`), 학습 오답 가중치 `3.0`으로 학습·검증하고 최저 `val_loss` 시점의 가중치(`best_state`)를 복원합니다.
  - 매 에포크마다 `input_example.batch()`를 반복 호출하지 않고 `prepare_tensors()`로 학습·검증 행을 1회만 텐서화해 재사용하도록 개선했습니다. 기존 `train_one_epoch`, `evaluate_one_epoch`, `predict_probabilities` 함수와 빈 입력(`rows=[]`) `ValueError` 방어는 `test_model.py` 호환을 위해 그대로 유지했습니다.
  - `SmallTransformer`가 시그모이드 전 `logits`를 반환하므로 `nn.BCEWithLogitsLoss()`가 sigmoid와 손실 계산을 한 번에 처리해 줍니다. 그래서 실제 확률이 필요한 `predict_probabilities` 및 `[3]`/`[4]` 예측 단계에서만 시그모이드를 사용했습니다.
  - 이번 정답표(`targets`)는 모델 입력(`inputs`)에 절대 넣지 않고 손실 계산에만 사용했으며, 과거 이력용 `mask`를 `targets`에 곱하지 않았습니다.
  - `save_model`은 `model.state_dict()`와 모델 복원에 필요한 `num_questions`, `num_concepts`, `dropout`을 함께 저장하며, 저장소에 `.pt` 파일이 남지 않도록 Git 저장소 밖(`..\temp_small_transformer.pt`)에 임시 저장해 불러오기 확인 후 삭제했습니다.
  - `[4]` 단계에서 복원된 최적 모델의 검증 예측 확률과 `val_event_ids`를 `learning_server.score.score_validation()`에 전달해 기준선 6종 표를 출력하고, Git에서 제외되는 `.local/validation-results/<날짜>/`에 `predictions.csv`와 `score.json`을 자동 저장합니다.
- **출력 결과 해석 (관찰과 추정 구분)**:
  - `[1]` 소량 8건 과적합 확인: 기존 `lr=1e-2` 50 epoch에서 평가 모드 손실을 재측정했을 때는 `0.354550`으로 덜 수렴한 상태였습니다. 학습률과 에포크를 `lr=3e-3` 200 epoch로 조정한 뒤 `evaluate_one_epoch`로 Dropout을 끈 평가 모드 손실을 다시 재자 **`0.191674`**(`acc=0.8750`)까지 내려왔습니다. `learning-demo-f8`의 `python-train.jsonl` 8건 중 2번째·6번째 행은 입력이 완전히 같고 정답(`target`)만 반대(`1` vs `0`)여서, 그 한 쌍을 `0.5`로 예측할 때의 이론 하한(`0.693 × 2 / 8 ≈ 0.173`) 근처까지 정상 수렴함을 확인했습니다.
  - `[2]` **관찰:** 풀배치 기준 `train_loss`는 `1.044350 → 0.696444`로 감소했고, `val_loss`는 epoch 9(`0.694010`)에서 최저점을 기록한 뒤 20회 연속 개선이 없어 epoch 29에서 조기 종료(`best_epoch=9` 복원)되었습니다. **추정:** 합성 자료의 검증 행이 2건뿐이고 `best_epoch=9`의 `train_loss`(`0.765433`)도 아직 충분히 수렴하기 전 단계이므로, 이 구간 결과는 학습·조기종료 루프 동작 확인용일 뿐 일반화 성능 근거로 해석하지 않습니다.
  - `[3]` 같은 CPU·평가 모드(`model.eval()`)에서 저장 전 확률 `[0.48335, 0.483669]`과 불러온 뒤 확률 `[0.48335, 0.483669]`이 완전히 일치하여 **최대 절대 차이 `0.00000000` (`<= 0.000001`)**을 확인했습니다.
  - `[4]` `score_validation` 출력은 합성 자료(오답 1행, 가명 2개)이므로 채점기 경고 문구 그대로 모델 비교 근거로 쓰지 않으며, `event_id` 매칭·확률 범위 검증·`.local/validation-results/` 자동 저장 동작 확인 용도로 기록했습니다.

#### 실제 공통 자료(`common-input-f8-20261118/recorded`, `ai`) 공식 Validation 채점 및 동일 스텝 비교
> - 자료 묶음: `common-input-f8-20261118/recorded` (`features_version: 8`, `source: recorded`, `manifest.json` SHA-256 `40141519fa79d1f7050d8f5c65b7b7e38e41d9c86b6a98f01063a70b2a1d5be5`), `ai` 과목 (`train` 953건 / `validation` 299건)
> - 공통 조건: 풀배치(`--batch-size 0`, 1 epoch = 1 step), `Adam(lr=1e-3, weight_decay=1e-3)`, `max_epochs=500`, Early Stopping `patience=20`, `SEED=42`, `length=32`
> - 원자료, 체크포인트(`.pt`), 개별 예측 `predictions.csv`, 점수 `score.json` 파일 자체는 GitHub에 공개하지 않습니다.

```powershell
python -m experiments.wamangdoo.train --dataset ..\study-data\common-input-f8-20261118\recorded --track ai --batch-size 0 --epochs 500 --lr 1e-3 --weight-decay 1e-3 --patience 20 --wrong-weight 1.0 --course all --dropout 0.1 --skip-overfit-check --model-name small-transformer
```

- **동일 스텝 비교 요약 (`recorded`, `ai` validation 299건)**

| 모델 / 기준선 | Best Step (Stop) | Val Log Loss | Val Brier | Val ROC-AUC | Val Acc | 처음 보는 문제 72행 (Log Loss / ROC-AUC) |
|---|---:|---:|---:|---:|---:|---:|
| `SmallTransformer` (`dropout=0.1`) | 95 (115) | `0.3856` | `0.1113` | `0.3964` | `0.8763` | `0.4973` / `0.4668` |
| `SmallTransformer` (`dropout=0.2`) | 94 (114) | `0.3858` | `0.1113` | `0.3975` | `0.8763` | `0.4980` / `0.4681` |
| `SmallLSTM` (`michae18`, `dropout=0.2`) | 348 (368) | `0.2951` | `0.0867` | `0.8293` | `0.8796` | `0.4633` / `0.7027` |
| `past-concept-ratio-v1` (기준선) | - | `0.3174` | `0.0936` | `0.8874` | `0.8796` | `0.5348` / `0.7014` |
| `overall-mean` (기준선) | - | `0.3871` | `0.1106` | `0.5000` | `0.8763` | `0.5277` / `0.5000` |

- **공식 Validation 채점 원문 (`SmallTransformer`, `dropout=0.1`)**

```text
ai validation 구간: 299행, 오답 37행, 가명 3개, 끼운 변형 0행 (자료 버전 8, 묶음 40141519fa79)
표의 값: 값 ± 행 독립 표준오차 / 가명 묶음 표준오차
이름 | 로그 손실 | Brier | ROC-AUC | 정확도
small-transformer-2026-12-04-v2 | 0.3856 ± 0.0392 / 0.7597 | 0.1113 ± 0.0147 / 0.2864 | 0.3964 ± 0.0520 / 0.1051 | 0.8763 ± 0.0190 / 0.3694
majority | - | 0.1237 ± 0.0191 / 0.3694 | - | 0.8763 ± 0.0190 / 0.3694
overall-mean | 0.3871 ± 0.0472 / 0.9141 | 0.1106 ± 0.0161 / 0.3120 | 0.5000 ± 0.0508 / 0.0000 | 0.8763 ± 0.0190 / 0.3694
per-question | 0.4819 ± 0.0623 / 1.1781 | 0.1257 ± 0.0170 / 0.3196 | 0.4849 ± 0.0511 / 0.1114 | 0.8763 ± 0.0190 / 0.3694
per-concept | 0.4751 ± 0.0624 / 1.1722 | 0.1213 ± 0.0164 / 0.3107 | 0.4745 ± 0.0513 / 0.0819 | 0.8763 ± 0.0190 / 0.3694
per-participant | 0.3632 ± 0.0539 / 0.7901 | 0.1035 ± 0.0156 / 0.2808 | 0.8014 ± 0.0315 / 0.3406 | 0.8763 ± 0.0190 / 0.3694
past-concept-ratio-v1 | 0.3174 ± 0.0179 / 0.2580 | 0.0936 ± 0.0073 / 0.1066 | 0.8874 ± 0.0214 / 0.1903 | 0.8796 ± 0.0188 / 0.3164
이 구간은 오답 37행, 가명 3개라 모델 비교 근거로 쓰기 어렵습니다.

처음 보는 문제(학습 번호표에 없는 문제) 35개: 72행, 오답 13행, 가명 3개 미만, 끼운 변형 0행
이름 | 로그 손실 | Brier | ROC-AUC | 정확도
small-transformer-2026-12-04-v2 | 0.4973 ± 0.0970 / 계산할 수 없음 | 0.1535 ± 0.0359 / 계산할 수 없음 | 0.4668 ± 0.0901 / 계산할 수 없음 | 0.8194 ± 0.0453 / 계산할 수 없음
majority | - | 0.1806 ± 0.0456 / 계산할 수 없음 | - | 0.8194 ± 0.0453 / 계산할 수 없음
overall-mean | 0.5277 ± 0.1130 / 계산할 수 없음 | 0.1585 ± 0.0386 / 계산할 수 없음 | 0.5000 ± 0.0891 / 계산할 수 없음 | 0.8194 ± 0.0453 / 계산할 수 없음
per-question | 0.5923 ± 0.1189 / 계산할 수 없음 | 0.1754 ± 0.0381 / 계산할 수 없음 | 0.4100 ± 0.0906 / 계산할 수 없음 | 0.8194 ± 0.0453 / 계산할 수 없음
per-concept | 0.5834 ± 0.1202 / 계산할 수 없음 | 0.1670 ± 0.0356 / 계산할 수 없음 | 0.4804 ± 0.0897 / 계산할 수 없음 | 0.8194 ± 0.0453 / 계산할 수 없음
per-participant | - | - | - | -
past-concept-ratio-v1 | 0.5348 ± 0.0316 / 계산할 수 없음 | 0.1786 ± 0.0144 / 계산할 수 없음 | 0.7014 ± 0.0726 / 계산할 수 없음 | 0.7778 ± 0.0490 / 계산할 수 없음
처음 보는 문제 행은 오답 13행, 가명 3개 미만이라 모델 비교 근거로 쓰기 어렵습니다.
```

- **관찰과 추정 구분:**
  - **관찰:** `SmallTransformer`는 `dropout=0.1`과 `0.2` 간 차이가 거의 없었고(`0.3856` vs `0.3858`), step 94~95에서 조기 종료되며 `overall-mean`과 유사한 Log Loss(`0.3856`)와 낮은 ROC-AUC(`0.3964`)를 기록했습니다. 같은 조건의 `SmallLSTM`은 step 348까지 수렴하며 Log Loss `0.2951`, ROC-AUC `0.8293`을 기록했습니다.
  - **주의:** 공식 채점 경고대로 검증 구간이 오답 37행·가명 3개(처음 보는 문제는 오답 13행·가명 3개 미만)이므로 이 수치만으로 최종 모델 우열을 단정하지 않습니다.
  - **추정:** `SmallTransformer`의 현재 입력 결합 및 평균 풀링 구조가 소수 오답(37건)의 순위 구분 신호를 충분히 포착하지 못했을 가능성이 있습니다.

#### 추가 실제 자료(`common-input-f8-ai-addition-20261130/recorded`, AI 개론) 오답 가중치 `3.0` · `patience=50` 적용 결과
> - 자료 묶음: `common-input-f8-ai-addition-20261130/recorded` (`features_version: 8`, `source: recorded`, `ai` 전체 `train` 2,080건 / `validation` 121건)
> - 학습·검증·채점 필터: `course == "intro"`(AI 개론만 필터링 → `train` **2,076건** / `validation` **115건**, `score_validation(..., course="intro")` 적용)
> - 적용 조건: `train_loss_fn = nn.BCEWithLogitsLoss(weight=torch.where(train_targets == 0, 3.0, 1.0))`, `--patience 50`, `--batch-size 0`, `lr=1e-3`, `weight_decay=1e-3`, `SEED=42`
> - 이 절의 수치는 dropout 0.1 로 낸 값입니다. 2026-12-07 에 세 모델의 조건을 맞추면서 `--dropout` 기본값을 0.2 로 바꿨습니다. 같은 값을 다시 내려면 아래 명령에 `--dropout 0.1` 을 붙입니다.

```powershell
python -m experiments.wamangdoo.train
```

- **적용 전 vs 적용 후 핵심 확인 결과 (`20261130` `ai`)**

| 구분 | Best Epoch (Stop) | 평가 대상 | `train_acc` / `val_acc` 추이 | 공식 Log Loss | 공식 Brier | 공식 ROC-AUC |
|---|---:|---|---|---:|---:|---:|
| 적용 전 (가중치 없음, `pat=20`, 전체) | 31 (51) | 전체 121건 | `0.8764` / `0.6860` 평탄 고정 | `0.6226` | `0.2157` | `0.5185` |
| **적용 후 (오답 가중치 `3.0`, `pat=50`, AI 개론)** | **156** (206) | **AI 개론 115건** | `train 0.8767→0.8603`, `val 0.7043→0.7217` (변동 확인) | **`0.5830`** | **`0.1981`** | **`0.6374`** |
| `past-concept-ratio-v1` (기준선, AI 개론 115건) | - | AI 개론 115건 | - | `0.6545` | `0.2314` | `0.5833` |

- **확인 포인트 3가지 정리:**
  > ※ 아래 적용 전(전체 121건)과 적용 후(AI 개론 115건)는 평가 대상 행 수와 세 조건(오답 가중치 `3.0`, `patience 50`, AI 개론 필터)이 함께 바뀐 비교이므로, 단일 조건만의 효과로 단정하지 않습니다.
  1. **`acc`가 정답 비율의 평평한 선에서 벗어나는지:** 학습 추이에서 `train_acc`는 `0.8767`(epoch 50) → `0.8671`(epoch 156) → `0.8603`(epoch 206)으로 내려오며 오답 구분 시도가 나타났고, AI 개론 `val_acc`도 `epoch 206` 시점에는 `0.7217`로 변동했습니다. 단, **실제 복원·채점된 `best_epoch=156` 모델의 공식 정확도(`0.7043`)는 `majority` 기준선(`0.7043`)과 동일**합니다.
  2. **`Validation Loss`가 `0.62` 아래로 내려가는지:** `best_epoch=156`에서 AI 개론 115건 `val_loss = 0.583041`(공식 Log Loss `0.5830`)으로 `0.62` 아래로 내려갔습니다.
  3. **채점 결과 ROC-AUC:** AI 개론 115건 공식 채점 ROC-AUC가 **`0.6374 ± 0.0543`**으로 기준선 `past-concept-ratio-v1`(`0.5833`)보다 높게 나왔습니다. (처음 보는 문제 51행 ROC-AUC `0.5548`)

- **공식 Validation 채점 원문 (`20261130`, AI 개론 115건, `small-transformer-2026-12-07-v5`)**

```text
ai validation 구간 intro 과정: 115행, 오답 34행, 가명 3개 미만, 끼운 변형 4행 (자료 버전 8, 묶음 2feba60c601c)
intro 과정 행만 채점했습니다. past-concept-ratio-v1 은 전체 과정으로 저장한 기준선에서 이 과정 행만 골랐고, 처음 보는 문제는 전체 과정의 학습 번호표로 정합니다.
표의 값: 값 ± 행 독립 표준오차 / 가명 묶음 표준오차
이름 | 로그 손실 | Brier | ROC-AUC | 정확도
small-transformer-2026-12-07-v5 | 0.5830 ± 0.0399 / 계산할 수 없음 | 0.1981 ± 0.0177 / 계산할 수 없음 | 0.6374 ± 0.0543 / 계산할 수 없음 | 0.7043 ± 0.0426 / 계산할 수 없음
majority | - | 0.2957 ± 0.0427 / 계산할 수 없음 | - | 0.7043 ± 0.0426 / 계산할 수 없음
overall-mean | 0.7115 ± 0.0838 / 계산할 수 없음 | 0.2379 ± 0.0322 / 계산할 수 없음 | 0.5000 ± 0.0592 / 계산할 수 없음 | 0.7043 ± 0.0426 / 계산할 수 없음
per-question | 0.7378 ± 0.0944 / 계산할 수 없음 | 0.2393 ± 0.0326 / 계산할 수 없음 | 0.5724 ± 0.0573 / 계산할 수 없음 | 0.7043 ± 0.0426 / 계산할 수 없음
per-concept | 0.7971 ± 0.1063 / 계산할 수 없음 | 0.2466 ± 0.0340 / 계산할 수 없음 | 0.5508 ± 0.0581 / 계산할 수 없음 | 0.7043 ± 0.0426 / 계산할 수 없음
per-participant | - | - | - | -
past-concept-ratio-v1 | 0.6545 ± 0.0260 / 계산할 수 없음 | 0.2314 ± 0.0118 / 계산할 수 없음 | 0.5833 ± 0.0569 / 계산할 수 없음 | 0.6957 ± 0.0429 / 계산할 수 없음
이 구간은 오답 34행, 가명 3개 미만이라 모델 비교 근거로 쓰기 어렵습니다.

처음 보는 문제(학습 번호표에 없는 문제) 37개: 51행, 오답 21행, 가명 3개 미만, 끼운 변형 1행
이름 | 로그 손실 | Brier | ROC-AUC | 정확도
small-transformer-2026-12-07-v5 | 0.6797 ± 0.0415 / 계산할 수 없음 | 0.2429 ± 0.0196 / 계산할 수 없음 | 0.5548 ± 0.0818 / 계산할 수 없음 | 0.5882 ± 0.0689 / 계산할 수 없음
majority | - | 0.4118 ± 0.0696 / 계산할 수 없음 | - | 0.5882 ± 0.0689 / 계산할 수 없음
overall-mean | 0.9392 ± 0.1365 / 계산할 수 없음 | 0.3254 ± 0.0524 / 계산할 수 없음 | 0.5000 ± 0.0829 / 계산할 수 없음 | 0.5882 ± 0.0689 / 계산할 수 없음
per-question | 0.9375 ± 0.1350 / 계산할 수 없음 | 0.3243 ± 0.0515 / 계산할 수 없음 | 0.5000 ± 0.0829 / 계산할 수 없음 | 0.5882 ± 0.0689 / 계산할 수 없음
per-concept | 1.0406 ± 0.1629 / 계산할 수 없음 | 0.3382 ± 0.0549 / 계산할 수 없음 | 0.5040 ± 0.0829 / 계산할 수 없음 | 0.5882 ± 0.0689 / 계산할 수 없음
per-participant | - | - | - | -
past-concept-ratio-v1 | 0.6690 ± 0.0469 / 계산할 수 없음 | 0.2363 ± 0.0210 / 계산할 수 없음 | 0.6246 ± 0.0786 / 계산할 수 없음 | 0.6275 ± 0.0677 / 계산할 수 없음
처음 보는 문제 행은 오답 21행, 가명 3개 미만이라 모델 비교 근거로 쓰기 어렵습니다.
```
> **주의:** 이 구간 역시 오답 34행·가명 3개 미만으로 공식 채점 경고가 붙어 있어 모델 우열의 최종 확정 근거로 쓰지 않습니다.

#### 12월 3일 묶음(`common-input-f8-ai-20261203/recorded`, AI 개론) 공통 미션 및 개인 미션(`--hide-rate` 비교)
> - 자료 묶음: `common-input-f8-ai-20261203/recorded` (`features_version: 8`, `source: recorded`, `manifest.json` SHA-256 `ae1b8bef2916473d4b9f2baed7797a21837b84947c39193a6bd269e072094d57`, 공통 저장소 커밋 `d88dfa2`)
> - `sample check` 검증 결과: `status: verified`, `ai` 전체 `train` 3,651건 / `validation` 902건 / `test` 634건
> - AI 개론(`course=intro`) 학습·검증 구간: `train` **3,647행** / `validation` **646행**(오답 137행, 가명 5개, 끼운 변형 2행 — 표본 부족 경고 없음), 처음 보는 문제 **250개: 576행**(검증의 **89.2%**, 오답 122행, 가명 5개, 끼운 변형 1행)
> - 공통 조건 (`experiments/common/conditions.py`): `track=ai`, `course=intro`, `length=32`, `lr=0.001`, `weight_decay=0.001`, `wrong_weight=3.0`, `patience=50`, `max_epochs=500`, `dropout=0.2`, 전체 배치(full-batch), 기본 `hide_rate=0.3`
> - 원자료, 체크포인트(`.pt`), 개별 예측 `predictions.csv`, 점수 `score.json` 파일 자체는 GitHub에 공개하지 않습니다.

##### A. 공통 미션 (`--hide-rate 0.3` 기본값, seed 42 · 43 · 44)

```powershell
python -m experiments.wamangdoo.train --skip-overfit-check --seed 42
python -m experiments.wamangdoo.train --skip-overfit-check --seed 43
python -m experiments.wamangdoo.train --skip-overfit-check --seed 44
```

- **Seed별 학습·채점 요약 (`ai validation intro` 646행 / 처음 보는 문제 576행)**

| 구분 (seed) | 최적 epoch (종료) | 로그 손실 (±행 / 가명 SE) | Brier | ROC-AUC (±행 / 가명 SE) | 처음 보는 문제 ROC-AUC (±행 / 가명 SE) |
|---|---:|---:|---:|---:|---:|
| `seed 42` (`v9`) | 39 (89) | `0.5297` (±0.0173 / 0.0352) | `0.1728` | `0.5712` (±0.0267 / 0.0375) | `0.5847` (±0.0280 / 0.0374) |
| `seed 43` (`v10`) | 45 (95) | `0.5287` (±0.0186 / 0.0380) | `0.1724` | `0.5673` (±0.0268 / 0.0454) | `0.5911` (±0.0278 / 0.0469) |
| `seed 44` (`v11`) | 50 (100) | `0.5287` (±0.0180 / 0.0368) | `0.1723` | `0.5586` (±0.0269 / 0.0336) | `0.5733` (±0.0282 / 0.0538) |
| **3-seed 평균** | **44.7** | **`0.5290`** | **`0.1725`** | **`0.5657`** | **`0.5830`** |
| `overall-mean` (기준선) | - | `0.5558` (±0.0330 / 0.0705) | `0.1767` | `0.5000` (±0.0278 / 0.0000) | `0.5000` (±0.0295 / 0.0000) |
| `per-participant` (기준선) | - | `0.5348` (±0.0215 / 0.0636) | `0.1751` | `0.5520` (±0.0271 / 0.1277) | `0.5516` (±0.0287 / 0.1496) |
| `past-concept-ratio-v1` (기준선) | - | `0.6741` (±0.0079 / 0.0091) | `0.2406` | `0.5488` (±0.0271 / 0.0678) | `0.5582` (±0.0286 / 0.0766) |

- **저장·불러오기 확인 (`[3]`, CPU, eval 모드):** seed 42 · 43 · 44 모두 최대 절대 차이 `0.00000000` (`<= 0.000001` 통과)

- **Seed별 기준 확률 표 (`0.60 ~ 0.75`, 전체 646행 = 오답 137건 / 정답 509건)**

| 기준 확률 | `seed 42` (오답 중 오답 예측 / 정답 중 오답 예측) | `seed 43` (오답 중 오답 예측 / 정답 중 오답 예측) | `seed 44` (오답 중 오답 예측 / 정답 중 오답 예측) |
|---:|---|---|---|
| `0.60` | 137건 중 9건 / 509건 중 46건 | 137건 중 10건 / 509건 중 46건 | 137건 중 9건 / 509건 중 36건 |
| `0.65` | 137건 중 11건 / 509건 중 47건 | 137건 중 11건 / 509건 중 47건 | 137건 중 11건 / 509건 중 47건 |
| `0.70` | 137건 중 16건 / 509건 중 62건 | 137건 중 16건 / 509건 중 64건 | 137건 중 11건 / 509건 중 63건 |
| `0.75` | 137건 중 61건 / 509건 중 143건 | 137건 중 24건 / 509건 중 94건 | 137건 중 26건 / 509건 중 102건 |

##### B. 개인 미션: 문제 번호 가림 비율(`--hide-rate`) 비교 (`0, 0.1, 0.3, 0.5, 1.0` × seed `42, 43, 44`)

```powershell
python -m experiments.wamangdoo.train --skip-overfit-check --seed 42 --hide-rate 0
python -m experiments.wamangdoo.train --skip-overfit-check --seed 43 --hide-rate 0.5
# 동일 방식으로 --hide-rate 0, 0.1, 0.3(공통 미션 결과 재사용), 0.5, 1.0 × seed 42, 43, 44 실행
```

- **비율별 로그 손실(Log Loss) · ROC-AUC · 처음 보는 문제 ROC-AUC 비교표**

| `--hide-rate` | 최적 epoch (42 / 43 / 44) | 로그 손실 (42 / 43 / 44) | **로그 손실 평균** | ROC-AUC (42 / 43 / 44) | **ROC-AUC 평균** | 처음 보는 문제 ROC-AUC (42 / 43 / 44) | **처음 보는 문제 ROC-AUC 평균** |
|---:|---|---|---:|---|---:|---|---:|
| **`0`** | 37 / 45 / 49 | `0.5624` / `0.5497` / `0.5655` | `0.5592` | `0.4043` / `0.3706` / `0.4377` | `0.4042` | `0.3879` / `0.3327` / `0.4317` | `0.3841` |
| **`0.1`** | 39 / 46 / 45 | `0.5325` / `0.5381` / `0.5365` | `0.5357` | `0.5700` / `0.5383` / `0.5478` | `0.5520` | `0.5898` / `0.5591` / `0.5604` | `0.5698` |
| **`0.3`** | 39 / 45 / 50 | `0.5297` / `0.5287` / `0.5287` | **`0.5290`** | `0.5712` / `0.5673` / `0.5586` | `0.5657` | `0.5847` / `0.5911` / `0.5733` | `0.5830` |
| **`0.5`** | 37 / 43 / 47 | `0.5304` / `0.5290` / `0.5304` | `0.5299` | `0.5686` / `0.5720` / `0.5583` | `0.5663` | `0.5818` / `0.5985` / `0.5727` | `0.5843` |
| **`1.0`** | 34 / 38 / 42 | `0.5328` / `0.5337` / `0.5341` | `0.5335` | `0.5718` / `0.5946` / `0.5913` | **`0.5859`** | `0.5880` / `0.6214` / `0.6140` | **`0.6078`** |

- **공통 기본값 제안 (`0.3` 유지, 또는 `0.5` 검토):**
  - **관찰:** 로그 손실 평균은 **`0.3`(`0.5290`)**이 가장 낮고 seed 간 편차(`0.5287 ~ 0.5297`)도 가장 작았습니다. 반면 전체 ROC-AUC(`0.5859`)와 처음 보는 문제 ROC-AUC(`0.6078`)는 **`1.0`**이 가장 높았습니다. `0.5`는 로그 손실(`0.5299`)과 ROC-AUC(`0.5663`) 모두 `0.3`과 거의 비슷한 수준입니다.
  - **제안과 근거:** 공통 기본값으로는 **현재 `0.3`(또는 `0.5`)을 유지하는 것이 가장 적절**하다고 생각합니다.
    1. `1.0`은 학습 시 문제 번호를 전부 가려 문항 임베딩(`nn.Embedding`)을 사실상 사용하지 않는 설정입니다. 이번 12월 3일 검증 구간은 **646행 중 576행(89.2%)이 처음 보는 문제**라 `1.0`의 순위 구분력(ROC-AUC)이 가장 높게 나왔지만, 로그 손실은 `0.3`(`0.5290`)보다 `1.0`(`0.5335`)이 소폭 나빠졌고, 향후 이미 풀어본 문항 비중이 늘어나는 구간에서는 문항 고유의 난이도·특성 정보를 전혀 활용할 수 없게 됩니다.
    2. 반면 **`0.3`**은 세 seed 모두에서 **가장 낮은 로그 손실(`0.5290`)**을 안정적으로 내면서 `0` 대비 ROC-AUC를 `+0.1615` 개선했고, 문항 번호 정보도 70% 남겨 두어 **확률 보정(Log Loss)과 처음 보는 문제 일반화 사이의 균형**이 가장 좋습니다. (`1.0`은 "문항 ID를 뺀 개념 전용 비교군"으로 별도 기록하는 편이 해석에 유리합니다.)

- **가리지 않았을 때(`--hide-rate 0`) `SmallTransformer`가 세 모델 중 가장 크게 떨어진 이유에 대한 생각:**
  - **관찰:** `--hide-rate 0`에서 `SmallTransformer`의 ROC-AUC는 `0.4043 / 0.3706 / 0.4377`(평균 `0.4042`, 처음 보는 문제 `0.3841`)로 무작위(`0.50`) 아래까지 크게 떨어졌고, `--hide-rate 0.1`만 적용해도 바로 `0.5520`(+0.1478)으로 회복되었습니다.
  - **원인 추정 (모델 구조 관점):**
    1. **`fc` 직전 Dropout 부재로 인한 `query_embedding` 과의존:** `SmallLSTM`과 `TimeGapLSTM`은 최종 분류기(`fc`) 직전에 `combined = [history_state, query_embedding, query_concepts]` 전체에 `Dropout(0.2)`를 적용해 특정 문항 번호 임베딩 암기를 억제합니다. 반면 `SmallTransformer`는 `TransformerEncoder` 내부에만 Dropout이 있고 **`fc` 직전에는 Dropout이 없어**, 문제 번호를 가리지 않으면 학습 구간의 개별 `query_embedding`에 가중치가 더 강하게 쏠릴 수 있습니다. 그 상태에서 검증 89.2%가 `<UNK>`(1번)로 들어오면, 학습 때 충분히 업데이트되지 않은 1번 임베딩 벡터가 그대로 `fc` 로짓을 왜곡해 순위가 `0.5` 아래로 뒤집혔을 가능성이 큽니다.
    2. **과거 이력 `input_proj` 압축과 Self-Attention 평균 풀링의 `<UNK>` 민감도:** `SmallTransformer`는 과거 풀이의 `[문제 임베딩 + 개념 + 정오답]`을 `input_proj`로 16차원에 압축한 뒤 Self-Attention과 단순 평균 풀링(`mean`)으로 요약합니다. 검증 이력에도 `<UNK>`가 대거 포함될 때, 학습되지 않은 `<UNK>` 임베딩이 `input_proj` 출력과 토큰 간 Attention 가중치 계산 전체를 흔들면서 과거 이력 요약(`history_state`) 자체의 신호가 순차 게이트 기반인 LSTM보다 더 크게 무너졌을 수 있습니다.
    3. **검증 근거:** `--hide-rate`를 `0 → 0.1`로 조금만 높여 `<UNK>`(1번) 임베딩을 학습 중 노출시키고 개념(`concepts`)·정오답(`results`) 신호에 의존하게 만들자마자 ROC-AUC가 `0.4042 → 0.5520`으로 급반등한 점이 위 추정과 잘 맞습니다.

##### C. 개념 담당 입력 1칸 `fc` 결합 (`model.py` · `test_model.py`) 및 전체 / 같은 사람 안 · AI 응용 ROC-AUC 비교

- **목표 및 역할 경계:**
  - 문제 번호가 없어도(`UNK`여도) 계산되는 입력 중 **개념 담당**으로서, 기존 6개 공통 입력(`concepts`, `results`, `mask`, `query_concepts`)만으로 **같은 개념 맞힌 비율 1칸**을 계산해 `SmallTransformer`의 최종 `fc` 입력에 결합했습니다. (`experiments/common/`은 수정하지 않고, 다른 팀원 담당인 전체 최근 32개 맞힌 비율이나 난이도는 넣지 않았습니다.)
  - 평가 기준: 공통 코드(`PR #442`)가 함께 출력하는 **맞힌 비율 기준선**(`validation intro`: 전체 `0.6470` / 같은 사람 안 `0.5902`, `validation app`: 전체 `0.6644` / 같은 사람 안 `0.5956`)과 비교하고, **같은 사람 안 ROC-AUC > 0.50** 달성 여부를 확인했습니다.

- **핵심 구현 (`model.py` · `train.py` · `test_model.py`):**
  1. **같은 개념 맞힌 비율 계산 (`same_concept_rate`):** 최근 32개 유효 이력(`mask=True`) 중 이번 문제와 개념이 겹치는 풀이만 골라 공통 맞힌 비율 기준선과 동일한 스무딩 공식 `(맞힌 수 + 0.8) / (푼 수 + 1)`을 적용해 `[B, 1]` 스칼라 1칸을 계산합니다.
  2. **기존 `SmallTransformer` 구조 유지 + `fc` 결합:** `encode_history()`와 `TransformerEncoder` 본체는 그대로 두고, `forward()`에서 `[history_state, query_vector, concept_rate]`를 이어 붙여 `self.fc`에 전달했습니다. `SmallTransformer` 및 `save_model`/`load_model` 기본 `dropout`도 공통 조건(`0.2`)과 맞췄습니다.
  3. **단위 테스트 확장 (`test_model.py`, 총 9/9 통과 + `test_common` 11/11 통과):** 패딩·빈 이력 불변성(빈 이력 `0.8`)과 같은 개념 맞힌 비율 계산 정확성(`(1+0.8)/(2+1)=0.6`) 테스트 2건을 추가했습니다.

- **적용 전 vs 적용 후 비교 (12월 3일 AI 개론 646건 & AI 응용 256건, `seed 42·43·44` 평균)**

| 모델 / 기준선 | AI 개론 Log Loss | AI 개론 전체 ROC-AUC | AI 개론 같은 사람 안 ROC-AUC | AI 개론 처음 보는 문제 ROC-AUC (576행) | AI 응용 전체 ROC-AUC (256건) | AI 응용 같은 사람 안 ROC-AUC (256건) |
|---|---:|---:|---:|---:|---:|---:|
| *(기준선)* 최근 32개 맞힌 비율 (`PR #442`) | - | `0.6470` | `0.5902` | - | `0.6644` | `0.5956` |
| 적용 전 `SmallTransformer` (3-seed 평균) | `0.5290` | `0.5657` | `0.5219` | `0.5830` | `0.6896` | `0.6736` |
| **적용 후 `SmallTransformer` (`same_concept_rate` 1칸 `fc` 결합, 3-seed 평균)** | **`0.5283`** | **`0.5559`** | **`0.5172`** | **`0.5716`** | **`0.6184`** | **`0.6204`** |

- **적용 후 `SmallTransformer` Seed별 상세 결과 (`python -m experiments.wamangdoo.train --skip-overfit-check --seed 42 / 43 / 44`)**

| Seed | 최적 epoch (종료) | 개론 로그 손실 (±행 / 가명 SE) | 개론 Brier | 개론 전체 ROC-AUC (±행 / 가명 SE) | 개론 같은 사람 안 ROC-AUC | 처음 보는 문제 ROC-AUC (576행) | AI 응용 전체 / 같은 사람 안 ROC-AUC | 기준 확률 `0.75` (오답/정답 중 오답 예측) |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| **42** (`v1`) | 40 (90) | `0.5293` (±0.0173 / 0.0356) | `0.1727` | `0.5832` (±0.0264 / 0.0532) | `0.5392` | `0.6008` (±0.0276 / 0.0460) | `0.6694` / `0.6731` | 137 중 60건 / 509 중 144건 |
| **43** (`v2`) | 43 (93) | `0.5273` (±0.0187 / 0.0383) | `0.1718` | `0.5207` (±0.0276 / 0.0615) | `0.4778` | `0.5326` (±0.0290 / 0.0988) | `0.5185` / `0.5178` | 137 중 23건 / 509 중 93건 |
| **44** (`v3`) | 50 (100) | `0.5284` (±0.0180 / 0.0371) | `0.1722` | `0.5639` (±0.0268 / 0.0424) | `0.5347` | `0.5813` (±0.0281 / 0.0391) | `0.6674` / `0.6703` | 137 중 26건 / 509 중 102건 |
| **3-seed 평균** | **44.3** | **`0.5283`** | **`0.1722`** | **`0.5559`** | **`0.5172`** | **`0.5716`** | **`0.6184` / `0.6204`** | CPU 저장·불러오기 최대 오차 `0.00000000` |

- **결과 관찰 및 다음 과제:**
  - **관찰:** 로그 손실은 3-seed 평균 `0.5290 → 0.5283`으로 소폭 감소했고, `seed 42`(`0.5712 → 0.5832`)와 `seed 44`(`0.5586 → 0.5639`)에서는 전체 ROC-AUC가 소폭 상승하며 같은 사람 안 ROC-AUC(`0.5392`, `0.5347`)와 AI 응용(`0.6694 / 0.6731`, `0.6674 / 0.6703`) 모두 기준(`0.50` / 응용 맞힌 비율)을 넘겼습니다. 반면 `seed 43`에서 개론 전체 `0.5207`·같은 사람 안 `0.4778`·응용 `0.5185`로 크게 흔들리며 3-seed 평균 ROC-AUC는 `0.5559`(기준 `0.6470` 미달)에 머물렀습니다.
  - **추정 및 다음 단계:** 300차원 이상인 기존 `fc` 입력(`history_state + query_embedding + query_concepts`) 끝에 `0.8` 부근의 양수 스칼라 1칸만 단순 추가하면, 풀배치 40~50 step 동안 초기 가중치(seed)에 따라 개념 비율 1칸의 신호가 고차원 벡터와 편향(bias)에 묻히기 쉽습니다. 다음 단계에서는 이 1단계 결과를 기준으로 입력 표현(중심화·풀이 여부 구분 등)과 결합 구조 개선을 단계적으로 비교할 예정입니다.

##### D. 입력 신호 단독 측정 (`input_signal.py`) 및 `seen_concept` 추가 · 끝 2칸 `0` 초기화 비교

- **1) `experiments/common/input_signal.py` 개념 입력 단독 ROC-AUC 측정**

```powershell
python -m experiments.common.input_signal --signals past_ratio same_concept_ratio seen_concept
```

| 입력 | train 개론 (3,647행) *(전체 / 같은 사람 안)* | validation 개론 (646행) *(전체 / 같은 사람 안)* | validation 응용 (256행) *(전체 / 같은 사람 안)* |
|---|---:|---:|---:|
| `past_ratio` | `0.670` / `0.591` | `0.647` / `0.590` | `0.664` / `0.596` |
| `same_concept_ratio` | `0.611` / `0.601` | `0.576` / `0.547` | `0.627` / `0.612` |
| `seen_concept` | `0.532` / `0.522` | `0.609` / `0.567` | `0.620` / `0.605` |

- 로컬 실행 결과 3개 입력 × 3개 구간 모두 공통 코드 안내(`experiments/common/README.md`)의 테스트 수치와 소수점 3자리까지 일치함을 확인했습니다.

- **2) `seen_concept` 추가, `fc` 끝 2칸 `0` 초기화 및 `<PAD>`/`<UNK>`(0·1번 칸) 제외 (`model.py` · `test_model.py`)**
  - `model.py`에 `seen_concept()`(등록 개념이 겹치는 풀이가 있으면 `0.6`, 없으면 `0.4`)를 추가해 `fc` 입력을 `[history_state, query_vector, concept_rate, concept_seen]` 2칸 결합으로 확장했습니다.
  - `vocabulary["concepts"]`의 `0번(<PAD>)`·`1번(<UNK>)` 칸은 서로 다른 미등록 개념이 함께 매핑되므로, `_same_concept_mask()`에서 `concepts[..., 2:]`와 `query_concepts[..., 2:]`(등록 개념)만 비교해 `<UNK>`끼리 같은 개념으로 잘못 묶이지 않도록 수정했습니다.
  - `SmallTransformer.__init__`에서 `self.fc` 생성 직후 `with torch.no_grad(): self.fc.weight[:, -2:] = 0.0`으로 개념 2칸의 초기 가중치를 `0`으로 고정했습니다.
  - `test_model.py`에 `seen_concept` 패딩 무시·겹침 판별, `<PAD>`/`<UNK>`(0·1번 칸) 제외 확인(비율 `0.8`, `seen` `0.4`), `fc.weight[:, -2:] == 0` 초기화 검증 테스트 3건을 추가했습니다. (총 **12/12 통과**, `test_common` **13/13 통과**)

- **넣기 전 vs 1칸 vs 2칸(`0` 초기화 · `<UNK>` 제외) 및 기준선 비교 (12월 3일 AI 개론 646건 & AI 응용 256건, `seed 42·43·44` 평균)**

| 모델 / 입력 기준선 | AI 개론 Log Loss | AI 개론 전체 ROC-AUC | AI 개론 같은 사람 안 ROC-AUC | 처음 보는 문제 ROC-AUC (576행) | AI 응용 전체 / 같은 사람 안 ROC-AUC (256건) |
|---|---:|---:|---:|---:|---:|
| *(기준선)* `past_ratio` (최근 32개 맞힌 비율) | - | `0.6470` | `0.5902` | - | `0.6644` / `0.5956` |
| *(입력 단독)* `same_concept_ratio` (`input_signal.py`) | - | `0.576` | `0.547` | - | `0.627` / `0.612` |
| *(입력 단독)* `seen_concept` (`input_signal.py`) | - | `0.609` | `0.567` | - | `0.620` / `0.605` |
| 넣기 전 `SmallTransformer` (`dropout=0.2`, 3-seed) | `0.5290` | `0.5657` | `0.5219` | `0.5830` | `0.6896` / `0.6736` |
| `same_concept_rate` 1칸만 (무작위 초기화, `<UNK>` 포함, 3-seed) | `0.5283` | `0.5559` | `0.5172` | `0.5716` | `0.6184` / `0.6204` |
| **`same_concept_rate` + `seen_concept` 2칸 (`0` 초기화 · `<UNK>` 제외, 3-seed)** | **`0.5282`** | **`0.5655`** | **`0.5221`** | **`0.5828`** | **`0.6897` / `0.6744`** |

- **2칸(`0` 초기화 · `<UNK>` 제외) Seed별 상세 결과 (`python -m experiments.wamangdoo.train --skip-overfit-check --seed 42 / 43 / 44`)**

| Seed | 최적 epoch (종료) | 개론 로그 손실 (±행 / 가명 SE) | 개론 Brier | 개론 전체 ROC-AUC (±행 / 가명 SE) | 개론 같은 사람 안 ROC-AUC | 처음 보는 문제 ROC-AUC (576행) | AI 응용 전체 / 같은 사람 안 ROC-AUC | 기준 확률 `0.75` (오답/정답 중 오답 예측) |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| **42** (`v7`) | 38 (88) | `0.5290` (±0.0174 / 0.0355) | `0.1725` | `0.5707` (±0.0267 / 0.0386) | `0.5254` | `0.5842` (±0.0280 / 0.0381) | `0.6805` / `0.6696` | 137 중 61건 / 509 중 143건 |
| **43** (`v8`) | 43 (93) | `0.5268` (±0.0187 / 0.0385) | `0.1716` | `0.5664` (±0.0268 / 0.0472) | `0.5318` | `0.5899` (±0.0279 / 0.0472) | `0.6898` / `0.6821` | 137 중 23건 / 509 중 93건 |
| **44** (`v9`) | 50 (100) | `0.5287` (±0.0180 / 0.0370) | `0.1723` | `0.5594` (±0.0269 / 0.0342) | `0.5090` | `0.5743` (±0.0282 / 0.0535) | `0.6989` / `0.6714` | 137 중 26건 / 509 중 101건 |
| **3-seed 평균** | **43.7** | **`0.5282`** | **`0.1721`** | **`0.5655`** | **`0.5221`** | **`0.5828`** | **`0.6897` / `0.6744`** | CPU 저장·불러오기 최대 오차 `0.00000000` |

- **결과 관찰 및 원인 추정:**
  - **관측한 수치:** 최종 2칸 모델의 3-seed 평균은 AI 개론 `0.5655 / 0.5221`(Log Loss `0.5282`), AI 응용 `0.6897 / 0.6744`로 **넣기 전 `SmallTransformer`(개론 `0.5657 / 0.5219`, 응용 `0.6896 / 0.6736`)와 거의 같은 값**입니다. 1칸 모델에서 흔들렸던 `seed 43`도 개론 `0.5207 → 0.5664`, 응용 `0.5185 → 0.6898`로 넣기 전(`0.5673`) 수준으로 돌아왔습니다. AI 응용에서는 넣기 전과 최종 2칸 모델 모두 `past_ratio`(`0.6644 / 0.5956`)를 넘겼고, AI 개론에서는 `same_concept_ratio` 단독(`0.576 / 0.547`) 및 `past_ratio`(`0.6470 / 0.5902`)를 넘지 못했습니다.
  - **함께 바꾼 조건:** 1칸 모델에서 최종 2칸 모델로 넘어가며 ① `seen_concept` 추가, ② `fc.weight[:, -2:] = 0` 초기화, ③ `0·1번 칸(<PAD>/<UNK>)` 제외 세 가지를 동시에 적용했으므로, 위 표의 변화만으로 어느 한 가지의 단독 효과를 단정하지 않습니다.
  - **원인 추정 및 가중치 확인:** 학습 후 `model.fc.weight[:, -2:]`를 직접 확인한 결과 `seed 42` `[+0.0287, +0.0280]`, `seed 43` `[+0.0315, +0.0309]`, `seed 44` `[+0.0346, +0.0339]`로 세 시드 모두 절댓값이 `0.035` 이하에 머물렀습니다. 같은 시드에서 넣기 전 모델과의 검증 예측 확률 차이도 개론 평균 `0.0079~0.0170`(최대 `0.0917~0.1277`), 응용 평균 `0.0053~0.0158`(최대 `0.0176~0.0335`) 수준이었습니다. 따라서 `0`에서 시작한 개념 2칸 가중치가 `Adam(lr=0.001)` 40여 step 동안 충분히 커지지 않아 개념 2칸이 예측에 거의 반영되지 않았고, 그 결과 넣기 전 모델과 유사한 성능으로 수렴했을 가능성이 크다고 추정합니다.

### 6. 이번 작업을 하며 새로 알게 된 것들 (Transformer 기본 개념 정리)
- **Transformer의 기본 원리**:
  - LSTM은 과거 풀이를 앞에서부터 한 칸씩 순서대로 읽으며 기억을 넘기지만, Transformer는 **과거 풀이 전체를 한꺼번에 펼쳐 놓고 서로 관련 있는 문제끼리 Attention(관련도 가중치)으로 연결해, 단독 문제 벡터를 앞뒤 맥락이 담긴 벡터로 변환(Transform)**합니다.
  - 여러 헤드(`nhead=4`)로 서로 다른 관점에서 관계를 동시에 본 뒤 FeedForward 층에서 특징을 한 번 더 정리합니다.
- **Encoder만 사용한 이유**:
  - 과거 풀이 기록은 이미 끝난 데이터라 다음 문장을 순차 생성하는 Decoder가 필요 없고, 전체 이력을 요약한 뒤 이번 문제를 맞힐지 로짓 1개만 예측하면 되므로 `TransformerEncoder`만 사용했습니다.
- **Embedding과 `input_proj`**:
  - 문제 번호(`1, 2, 3...`)는 크고 작음을 비교하는 숫자가 아니라 단순 이름표이므로 `nn.Embedding`으로 특징 벡터(`16`차원)로 바꿔 줍니다. (`padding_idx=0`으로 빈 칸은 `0` 벡터 고정)
  - `[문제 임베딩 + 개념 + 정오답]`을 옆으로 이어 붙이면 차원이 `embed_num + num_concepts + 1`이 되는데, `position_embedding`과 `TransformerEncoder`는 고정 크기(`hidden_num=16`)만 받을 수 있어 `input_proj`(`nn.Linear`)로 크기를 맞춰 줍니다.
- **순서 정보(`position_embedding`)가 필요한 이유**:
  - Transformer는 모든 풀이를 동시에 보느라 원래 순서 개념이 없습니다. 그래서 `0번째, 1번째...` 위치 임베딩을 더해 *"예전에 푼 문제인지, 방금 푼 문제인지"*를 구분하게 해야 합니다.
- **빈 이력과 빈 자리(패딩) 처리 원리**:
  - 과거 기록이 없는 학생을 위해 `history_state`를 먼저 `0`으로 초기화하고, `has_history = mask.any(dim=1)`로 실제 풀이가 1개 이상 있는 학생만 Transformer에 통과시켜 전원 빈 이력일 때의 `NaN`을 막습니다.
  - 공통 입력의 `mask=True`('실제 자리')와 PyTorch `src_key_padding_mask=True`('가릴 자리')는 뜻이 반대이므로 `~valid_mask`로 반전해 넘깁니다.
  - `encode_history()`에는 이미 끝난 과거 풀이(`sequence_history`)만 들어가고 이번 문제(`query_question`)는 나중에 따로 합치므로, 시퀀스 내부에 미래 가림(causal mask)을 별도로 두지 않고 빈 자리 가림(`src_key_padding_mask`)만 사용했습니다.
  - Transformer 출력에서 그냥 평균을 내면 빈 칸 자리의 값까지 섞이므로, `valid_mask`를 `1.0`/`0.0`으로 바꿔 곱해 빈 칸을 `0`으로 지운 뒤 실제 푼 개수(`mask_float.sum(dim=1)`)로만 나누어 요약 벡터를 만듭니다.
- **PyTorch 기본 개념**:
  - `unsqueeze(-1)` / `squeeze(-1)`: `torch.cat`으로 옆에 이어 붙이기 위해 맨 뒤 차원을 1칸 늘리거나, 최종 출력 `[B, 1]`에서 1칸을 벗겨 `[B]`로 모양을 맞출 때 사용합니다.
  - `model.eval()` vs `torch.no_grad()`: `eval()`은 Dropout을 꺼서 같은 입력에 일정한 예측이 나오게 하고, `no_grad()`는 검증 시 불필요한 기울기(역전파) 계산을 꺼서 가중치가 바뀌지 않게 하고 메모리를 아낍니다.
  - `torch.as_tensor()`: 파이썬 리스트를 PyTorch 텐서로 바꾸되, 이미 같은 텐서면 불필요한 복사를 줄여 줍니다.
  - 학습 5단계(`zero_grad → forward → BCEWithLogitsLoss → backward → step`): PyTorch는 기울기를 기본 누적하므로 매 배치 시작에 `zero_grad()`로 비운 뒤, `backward()`로 기울기를 계산하고 `step()`으로 가중치를 갱신합니다.

### 7. 질문을 받고 바꾼 부분 (PR `#320` · `#353` 피드백 반영 기록)
| 출처                       | 받은 질문 / 제안                                                                                      | 반영 내용 및 다시 확인한 결과                                                                                                                |
| ------------------------ | ----------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------- |
| PR `#320` 리뷰 (`48bf48f`) | `[1]` 소량 과적합 손실(`0.362748`)은 학습 모드 기준이며 하한 `0.173`의 약 2배이므로 **평가 모드로 재측정**하고 필요 시 `lr`/epoch 조정 | `evaluate_one_epoch`로 재측정해 `0.354550`(덜 수렴)임을 확인한 뒤, `lr=3e-3` 200 epoch로 조정해 평가 모드 손실 **`0.191674`**(이론 하한 `0.173` 근처) 달성 및 기록. |
| PR `#320` 리뷰 (`48bf48f`) | `[2]` `train_loss 0.678`은 `ln 2 ≈ 0.693`과 비슷하므로 과적합 단정 대신 **관찰과 추정 구분**                         | 5절 해석에서 *"epoch 5 이후 `val_loss`가 상승했다"*는 관찰과 *"소규모 검증 2건의 변동이나 초기 과적합 가능성"*이라는 추정을 분리해 기재.                                       |
| 스터디 피드백                  | `train.py` 36줄(`/ len(rows)`) 부분을 추후 수정해야 할 것 같다는 안내                                             | `rows`가 비어 있을 때 `0`으로 나누는 오류(`ZeroDivisionError`)가 날 수 있기 때문이라고 추정하여, `train_one_epoch`·`evaluate_one_epoch`·`predict_probabilities` 시작 부분에 빈 입력 방어(`if not rows: raise ValueError(...)`)를 추가했습니다. 의도하신 수정 방향이 이 부분이 맞는지 확인 부탁드립니다. |
| PR `#353` 리뷰 (`3808c7e`) | 빈 입력 방어 3개 함수를 `test_model.py`의 `assertRaises(ValueError)` 테스트로 고정하기                             | `test_model.py`에 `rows=[]` 테스트 3개를 추가하고 `python -m unittest experiments.wamangdoo.test_model -v` 실행으로 7/7 통과 확인.                  |
| PR `#353` 리뷰 (`3808c7e`) | 5절 출력 블록이 로컬과 Colab 중 어느 환경에서 나온 값인지 명시하기                                                        | 5절 `run.py`/`test_model.py` 및 `train.py` 출력 블록 바로 위에 로컬 실행 환경(`Windows / Python 3.13.15 / pytorch 2.15.0+cu132 / GTX 1660 Ti`, 저장·불러오기 비교 `CPU`)을 명시. |
| PR `#353` 교차 검토          | 기준 차원 `16·16` 참고 위치에 `michae18`님 `#352`의 `constants.py` (`Modelconfig`)도 연결하기                     | 1절 참고 코드 항목에 `PR #352`의 `experiments/michae18/constants.py` (`Modelconfig`)를 함께 명시.                                                   |
| PR `#363` · 스터디 공지        | 공통 검증 채점기(`score_validation`)를 각자 `train.py`에 연결해 실행 시 자동 저장되도록 반영하고 `michae18` 기준 스텝 맞추기 | `train.py`에 풀배치(1 epoch = 1 step), `Adam(lr=1e-3, weight_decay=1e-3)`, `patience=20`, CLI 인자 및 `score_validation` 연동을 반영하고 합성 자료로 `[1]`~`[4]` 실행 확인 완료. |
| 스터디 피드백 (`20261130`)   | 학습 손실에 오답 가중치 `3.0` 적용, `--patience 50`, AI 개론(`intro`)만 걸러 validation 115건 기준 `acc` 변동·`val_loss < 0.62`·`ROC-AUC` 확인 | `train_loss_fn` (`weight=torch.where(train_targets == 0, 3.0, 1.0)`), `--patience 50`, AI 개론(`course == "intro"`) 필터 및 `score_validation(..., course="intro")` 반영 후 115건 기준 `val_loss=0.5830 (< 0.62)`, `ROC-AUC=0.6374`, `acc` 변동 확인 및 기록. |
| PR `#427` 리뷰 (Codex · WaterMinCho) | ① 미니배치(`--batch-size > 0`) 시 오답 가중치 크기 불일치 `RuntimeError` 수정 ② README 합성 자료 명령·출력 재현성 맞추기 | ① `train_one_epoch_tensors` 내부에서 매 배치 `batch_targets` 크기로 오답 가중치를 계산하도록 수정(`--batch-size 4` 및 `0` 검증 완료) ② `--wrong-weight`, `--course` 인자 추가 및 `[2]` 로그 출력, README 합성/20261118 명령과 출력 갱신. |
| 12월 3일 묶음 공통·개인 미션 (`#436` 이후) | ① `common-input-f8-ai-20261203` seed 42·43·44 결과(최적 epoch, Log Loss, ROC-AUC, 처음 보는 문제 ROC-AUC, 기준 확률 표 0.60~0.75) 기록 ② `--hide-rate` 0·0.1·0.3·0.5·1.0 비교표·기본값 제안·`hide-rate=0` 하락 원인 분석 | 총 15회(`5 비율 × 3 seed`) 실행 및 표 작성 완료. `hide-rate=0.3` 평균 Log Loss 최저(`0.5290`)·`1.0` ROC-AUC 최고(`0.5859`) 확인 후 공통 기본값으로 `0.3` 제안 및 `SmallTransformer`의 `fc` 직전 Dropout 부재·`<UNK>` 민감도 분석 기록. |
| 개념 담당 입력 1칸 `fc` 결합 (`2026-12-08` 공지) | 문제 번호 없이 계산되는 **개념** 입력을 `SmallTransformer`에 추가해 전체·같은 사람 안 ROC-AUC 및 AI 응용 검증 결과 확인 | `model.py`에 `same_concept_rate` (`(맞힌 수 + 0.8) / (푼 수 + 1)`) 1칸을 추가해 기존 `fc` 입력에 단순 결합(`dropout=0.2` 통일)하고 `test_model.py` 테스트 2건 추가(총 9/9 통과). 공통 코드(`PR #442`) 3-seed 평균 AI 개론 전체 `0.5559`(Log Loss `0.5283`), 같은 사람 안 `0.5172`, AI 응용 `0.6184 / 0.6204` 확인 및 단순 1칸 결합의 seed 편차·한계 기록. |
| PR `#444` 후속 피드백 (1·2번 + `<UNK>` 제외) | ① `input_signal.py`로 `same_concept_ratio`·`seen_concept` 단독 표 기록 ② `seen_concept`을 `fc`에 추가하고 끝 2칸 `0` 초기화 + `0·1번 칸(<PAD>/<UNK>)` 제외 후 seed 42·43·44 비교 | `input_signal.py` 실행 표(운영자 수치와 소수점 3자리 일치) 기록 및 `model.py`에 `_same_concept_mask`(`concepts[..., 2:]`), `seen_concept()`, `self.fc.weight[:, -2:] = 0.0` 반영, `test_model.py` 3건 추가(총 12/12 통과). 3-seed 평균 개론 `0.5655 / 0.5221`(Log Loss `0.5282`), 응용 `0.6897 / 0.6744` 확인. |

### 8. 현재 미실행 항목 (다음 단계)
- 저장한 모델을 별도 새 실행(새 프로세스, `predict.py`)에서 불러와 최대 오차 `<= 0.000001` 확인
- 학습·검증 가중치 갱신/고정 여부 자동 테스트 코드 추가
- 실제 자료 기반 오류 사례 분석 및 `SmallTransformer` ROC-AUC 저조 원인 분석·개선 (추가 자료 포함)
