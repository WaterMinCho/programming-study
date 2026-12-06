# michae18 모델 실습

## 프로젝트 개요
본 프로젝트는 학습자의 과거 문제 풀이 이력을 이용하여 다음 문제의 정답 확률을 예측하는 SmallLSTM 기반 이진 분류 모델을 구현하고 평가하는 것을 목표로 한다.

학습 및 평가 과정에서는 다음 사항을 검증한다.

- LSTM을 이용한 과거 풀이 이력 인코딩
- 현재 문제 정보를 결합한 정답 확률 예측
- Early Stopping을 이용한 과적합 방지
- model.train()과 model.eval()의 동작 차이
- optimizer.step() 전후 가중치 변화
- Learning Server의 기준선 모델과 성능 비교

## 담당 모델

- GitHub ID: `michae18`
- 담당 모델: 기본 LSTM (`SmallLSTM`)
- 작업 브랜치: `michae18-train-lstm`
- 담당 미션: 기본 LSTM으로 다음 문제 예측하기
- 작업 PR: https://github.com/WaterMinCho/programming-study/pull/337
- 모델 구현 파일: `experiments/michae18/model.py`
- 학습 실행 파일: `experiments/michae18/train.py`
- 입력 확인 파일: `experiments/michae18/input_check.py`
- 테스트 파일: `experiments/michae18/test_data_model.py`

## 학습과 검증 실행하기

NumPy·PyTorch·Matplotlib를 설치한 환경에서 실행하세요. `constants.py`의 `DATASET_PATH`에 Git 저장소 밖의 공통 자료 폴더를 지정한 뒤, 프로젝트 루트에서 아래 명령을 실행합니다.

```sh
python -m experiments.michae18.train
```

검증 예측과 점수는 `.local/validation-results/<날짜>/` 안의 실행 폴더에 저장됩니다. [공통 검증 채점기 사용법](../../docs/LEARNING_STARTER.md#공통-검증-채점기)에서 다른 모델에 연결하는 예를 볼 수 있습니다.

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

## 실행 조건

| 항목 | 사용 값 |
|---|---|
| 운영체제 | Windows |
| Python | 3.13.5 |
| 프로젝트 경로 | `C:\Users\user\Documents\model_study\programming-study` |
| 작업 브랜치 | `michae18-train-lstm` |
| 실제 자료 경로 | `C:\Users\user\Documents\model_study\study-data\common-input-f8-20261118\recorded\` |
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
| `manifest.json` SHA-256 | `3c712036a862f11ffeee99a2bbe5cc3d96cbdb6a7e6e2bc6e4ecac0bf4954133` |
| `question_min_count` | 미확인 |
| 변형 행 제외 여부 | 미확인 |
| PyTorch 버전 | `2.15.0` |
| CPU | Intel Core i7-9750H @ 2.60GHz |
| GPU | NVIDIA GeForce GTX 1650 |
| hidden_size = 16, 임베딩 차원 = 16, 파라미터 수 | Embedding + LSTM + Dropout + Linear = 19,884


## 실행한 명령과 결과

모든 명령은 `programming-study` 저장소 루트에서 실행합니다.

### 1. 데이터 준비
'SEED 값 : 42' 로 고정
```bash
python -m zipfile -e ZIP파일경로 ../study-data/common-input-f8-20261118
```

- 데이터 경로: `../study-data/common-input-f8-20261118/recorded/`
- 데이터 유형: 실제 데이터
- Track: `ai`
- 데이터 버전: 8

### 2. 입력 구조 확인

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

### 3. LSTM 학습 및 검증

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

- 실 데이터의 train, validation, test 데이터를 사용하였으며, 손실 함수는 BCEWithLogitsLoss로 정하였으며, 최적화 함수는 adam으로 구현하였고,
과적합 방지를 위해 early_stopping, weight_decay = 1e-3으로 사용하였으며 추가 검증이 필요합니다.
- 모델은 학습과 검증을 진행하였으며, 추가적인 검증이 필요합니다.
- 위 숫자는 실행 당시의 결과이며, seed 값에 따라 값이 달라질 수 있습니다.

### 4. 빈 이력과 패딩 테스트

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


## LSTM 모델 구조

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
## 빈 이력과 패딩 처리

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

## 추가한 것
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

## 다음 작업

- 검증 구간으로 설정을 조정하고 학습·검증 손실 차이를 확인합니다.
- 실행 환경과 전체 커밋 SHA 기록
- 이슈 121의 담당자와 LSTM 구조 및 실험 결과 공유

현재 구현 범위는 **실제 기록 기반 데이터 학습, Validation 평가, 기준선 비교 및 학습 동작 검증**까지입니다.
Test 데이터는 최종 모델 설정을 확정한 후 평가할 예정입니다.

---

## 2026-12-06 추가 작업: 11월 30일 추가 자료 기반 학습 및 오답 분석

위 내용은 11월 18일 자료를 사용한 기존 실험 기록이며, 아래는 추가 자료를 적용한 이후의 변경 사항입니다. 기존 실험 결과는 그대로 유지합니다.

### 1. 추가 데이터 및 실험 조건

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

### 2. 파일별 추가 및 수정 사항

| 파일 | 변경 내용 |
|---|---|
| `constants.py` | 추가 자료 경로, Dropout 0.3, Patience 100, 오답 가중치 3.0 설정 |
| `input_check.py` | `batch()` 실행 전 `course == "intro"` 필터링 |
| `model.py` | `Modelconfig`의 임베딩·은닉 차원 및 Dropout 적용, 기존 생성자 호출 방식 유지 |
| `train.py` | 정오답 분포 출력, 오답 가중치 적용, 가중/비가중 손실 기록, 그래프 출력, FP 분석 및 개론 채점 요청 |
| `error_analysis.py` | 오답 탐지율 및 FP 인덱스 추출, 과거 공통 개념 정답률 비교 |
| `test_model.py` | 실제 Train/Validation을 이용한 학습 함수 실행 및 최적 Epoch 출력 |
| `test_data_model.py` | 빈 이력·패딩·출력 범위 테스트 유지 |
| `learning_server/score.py` | 과목별 채점 지원 수정 필요(아래 참고) |

### 3. 현재 하이퍼파라미터 및 모델 구조

| 항목 | 기존 README 실험 | 현재 설정 |
|---|---:|---:|
| Embedding Dimension | 16 | 16 |
| Hidden Size | 16 | 16 |
| Dropout | 0.2 | 0.3 |
| Learning Rate | — | 0.001 |
| Weight Decay | 0.001 | 0.001 |
| Max Epoch | 500 | 500 |
| Patience | 20 | 100 |
| Prediction Threshold | — | 0.5 |
| Wrong Weight | 미적용 | 3.0 |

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

현재 설정으로 계산한 모델 구조(실행 출력이 아닌 코드 기반 계산):

```text
Embedding(414, 16, padding_idx=0)
LSTM(297, 16, batch_first=True)
Dropout(p=0.3)
Linear(in_features=312, out_features=1, bias=True)
```

학습 가능 파라미터 수: 27,161개(Embedding 6,624 + LSTM 20,224 + Linear 313). Dropout은 학습 파라미터가 없습니다. Vocabulary는 전체 추가 자료의 번호표를 유지합니다.

### 4. 클래스 불균형 완화: 오답 가중치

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

### 5. 오답 및 FP 사례 분석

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

### 6. 개론 전용 평가 오류 및 수정 필요 사항

`input_check.py`에서 개론만 필터링하여 Validation 예측은 115건이지만 공통 `score.py`는 원본 Validation 121건을 다시 읽어 다음 오류가 발생했습니다.

```text
ValueError: 예측 파일에 빠진 event_id 가 6개 있습니다.
```

현재 `train.py`는 `score_validation(..., course="intro")`를 전달하도록 수정되어 있습니다. v15 실행 로그에서 개론 115건 채점 성공을 확인했습니다. 아래는 이전 오류의 수정 방법이며 최신 score.py 소스의 세부 적용 여부는 미확인입니다.

1. `evaluate()` 정의에 선택적 `course` 매개변수를 추가합니다.

```python
def evaluate(folder, track, split, predictions, *, inspect_all=True, course=None):
```

2. `evaluate()` 내부에서 원본 `rows`, `train`을 불러온 직후, `expected`를 생성하기 전에 필터링합니다.

```python
rows, train = content[track][split][0], content[track]["train"][0]
if course is not None:
    rows = [row for row in rows if row["course"] == course]
    train = [row for row in train if row["course"] == course]
if not rows or not train:
    raise ValueError("선택한 과목의 학습 또는 평가 데이터가 없습니다.")
expected = {row["event_id"] for row in rows}
```

3. `score_validation()`의 `course=None` 매개변수는 유지하고 호출 시 전달받은 값을 넘깁니다.

```python
result = evaluate(dataset_path, track, "validation", predictions,
                  inspect_all=False, course=course)
```

4. 이전 수정본에서 `score_validation()`의 `evaluate()` 호출 뒤에 추가했던 `rows, train` 및 필터링 코드는 삭제합니다. 해당 위치에서는 `content`, `split`에 접근할 수 없고 이미 채점이 끝난 뒤입니다.
5. `evaluate()` 반환 딕셔너리에 `"course": course`를 추가하고, 필요하면 `render()` 및 CLI에도 과목 표시/선택 옵션을 추가합니다.

기본값 `None`은 기존 전체 데이터 평가를 유지합니다. 공통 파일 변경은 팀과 협의하고, 원본 manifest 및 baseline 파일과 event_id 누락 검사는 유지합니다. 필터링 후 115개 event_id가 정확히 일치하는지 확인해야 합니다.

기준선 중 majority, overall-mean, per-question, per-concept, per-participant는 필터링된 Train으로 다시 계산됩니다. `past-concept-ratio-v1`은 기존 `baseline.json`의 예측값 중 개론 행만 사용하므로 개론 전용으로 재계산한 기준선은 아닙니다. Unseen은 기존 전체 Vocabulary 기준입니다.

### 7. 추가 수정 및 검증 예정

- [ ] `constants.py`에 `COURSE = "intro"`를 추가하고 `input_check.py`와 `train.py`에서 공통 사용하도록 변경(전체 실험 시 `None` 지원).
- [x] 개론 Validation 115건 채점 성공(v15).
- [ ] 최신 공통 채점기 소스 및 결과 JSON의 과목 기록 확인.
- [ ] `input_check.py`에서 개론 필터링 후 정오답 분포 및 이력에 응용 기록이 포함되는지 확인. 현재 필터는 대상 행만 선택하며 이력 내부를 재구성하지 않습니다.
- [ ] `error_analysis.py`에 TP/FN, 오답 Precision, F1 및 전체 FP 사례 집계 추가. 디버그 출력과 개별 event_id 출력은 필요한 경우에만 활성화.
- [ ] Threshold 변경 시 공통 `score.py`의 Accuracy는 0.5 고정임을 구분하여 기록. 확률 지표와 임계값 기반 지표를 분리하여 비교.
- [ ] 기존 전체 학습 모델과 개론 학습 모델을 동일한 개론 Validation 115건에서 비교. 기존 전체 Validation 121건 결과와 직접 비교하지 않음.
- [ ] 가중치·Dropout·Weight Decay·Embedding/Hidden Size를 한 번에 하나씩 변경하고 여러 Seed에서 재현성 확인.
- [ ] `train.py`의 Epoch 출력은 `epoch + 1`로 통일하고 Patience 20으로 남은 주석을 현재 설정에 맞게 수정.
- [ ] `test_model.py`의 학습 실행 코드를 `main()` 및 `if __name__ == "__main__":`로 감싸 import 시 자동 학습 방지. `test_data_model.py` 재실행 및 과목 필터링/채점 회귀 테스트 추가.
- [ ] 데이터 버전, manifest SHA, 커밋 SHA, 실행 환경 및 실험별 설정 기록. 최종 Test는 설정 확정 후 평가.

### 8. 실행 방법 및 현재 상태

프로젝트 루트에서 실행합니다.

```bash
python -m experiments.michae18.input_check
python -m experiments.michae18.test_data_model
python -m experiments.michae18.train
```

개론 전용 채점이 가능한 공통 채점기를 사용하여 마지막 명령을 실행합니다. `test_model.py`는 별도의 실제 학습 확인용이며 최종 Test 평가를 수행하지 않습니다.

현재 확인된 사항은 개론 Train 2,076건 입력 구조와 코드상 필터링·가중 손실·FP 분석 구현입니다. 개론 전용 채점 성공 및 성능은 v15 로그로 확인했습니다. 최신 단위 테스트 통과 여부는 미확인입니다. Validation 표본과 참여자 수가 적고 동일 검증 구간을 반복 사용했으므로 현재 가중치 비교 결과를 일반화 성능의 확정적 근거로 사용하지 않습니다.


### 9. AI 개론 전용 실험 결과 (2026-12-06, v15)

#### 실험 목적 및 설정

과목별 데이터 분포 차이의 영향을 확인하기 위해 `course == "intro"`인 대상 행만 학습 및 검증에 사용했습니다. 기존 전체 Vocabulary와 과거 이력 구성은 유지했습니다. 모델 설정은 전체 데이터 가중치 3 실험과 동일합니다.

| 항목 | 값 |
|---|---|
| 모델 버전 | `small-lstm-2026-12-06-v15` |
| 데이터 묶음 | `2feba60c601c` (SHA 접두어), features version 8 |
| PyTorch / 장치 | 2.15.0+cpu / CPU |
| Seed / Sequence Length | 42 / 32 |
| Embedding / Hidden | 16 / 16 |
| Dropout / Weight Decay | 0.3 / 0.001 |
| Adam Learning Rate | 0.001 |
| Max Epoch / Patience | 500 / 100 |
| 오답 가중치 / Threshold | 3.0 / 0.5 |

#### 정오답 분포

| 구간 | 전체 | 정답 | 오답 | 정답률 | 오답률 |
|---|---:|---:|---:|---:|---:|
| Train | 2,076 | 1,820 | 256 | 87.6686% | 12.3314% |
| Validation | 115 | 81 | 34 | 70.4348% | 29.5652% |

정오답 비율 기반 가중치는 1820 / 256 = 7.109375이지만 이번 실험은 통제변인 유지를 위해 3.0을 사용했습니다. 개론만 선택해도 클래스 불균형은 남아 있습니다.

#### 학습 결과 및 과적합 분석

| 로그 epoch (0부터 시작) | Train Loss | Validation Loss | Train Accuracy | Validation Accuracy |
|---:|---:|---:|---:|---:|
| 0 | 0.6637 | 0.6769 | 0.6898 | 0.6000 |
| 50 | 0.5216 | 0.6108 | 0.8772 | 0.7043 |
| 100 | 0.4362 | 0.5835 | 0.8772 | 0.7043 |
| 150 | 0.4035 | 0.5831 | 0.8801 | 0.6957 |
| 200 | 0.3663 | 0.5849 | 0.8772 | 0.7043 |
| 250 | 0.3391 | 0.6684 | 0.8743 | 0.6957 |
| 300 | 0.3136 | 0.7126 | 0.8805 | 0.6957 |

- Best Epoch: 224 (1부터 시작), Best Validation Loss: 0.5739865303
- Early Stopping: 324 Epoch
- 마지막 Epoch: Train Loss 0.389624, Weighted Train Loss 0.572049, Validation Loss 0.683603, Train Accuracy 0.830443, Validation Accuracy 0.678261
- 최종 채점은 224 Epoch의 복원된 최적 가중치를 사용했습니다. 마지막 Epoch의 지표와 구분합니다.

Train Loss가 감소하는 동안 Validation Loss가 증가하는 구간이 존재하여 과적합이 여전히 관측됩니다. 최적 Epoch 이후 검증 손실은 마지막 Epoch 기준 약 19.1% 증가했습니다. 과목 필터링만으로 해결되지 않았으며 원인은 추가 검증이 필요합니다.

Optimizer 첫 업데이트의 최대/평균 가중치 변화는 0.0010000002 / 0.0009998807입니다. Train/Eval Logit 차이의 최대/평균은 1.344966 / 0.258195로 Dropout 동작과 일치합니다.

#### Validation 성능 및 기준선 비교

| 모델 | Log Loss ↓ | Brier ↓ | ROC-AUC ↑ | Accuracy ↑ |
|---|---:|---:|---:|---:|
| SmallLSTM v15 | 0.5740 | 0.1924 | 0.7075 | 0.6957 |
| majority | - | 0.2957 | - | 0.7043 |
| overall-mean | 0.7115 | 0.2379 | 0.5000 | 0.7043 |
| per-question | 0.7378 | 0.2393 | 0.5724 | 0.7043 |
| per-concept | 0.7971 | 0.2466 | 0.5508 | 0.7043 |
| per-participant | - | - | - | - |
| past-concept-ratio-v1 | 0.6545 | 0.2314 | 0.5833 | 0.6957 |

SmallLSTM은 표시된 기준선보다 Log Loss, Brier, ROC-AUC가 좋았으나 Accuracy는 majority보다 0.87%p 낮습니다. 행 독립 표준오차는 각각 0.0642, 0.0238, 0.0496, 0.0429이며 가명 묶음 표준오차는 계산할 수 없습니다. 오답 34행, 가명 3개 미만, 끼운 변형 4행으로 비교 근거가 제한됩니다.

#### 처음 보는 문제 (기존 Vocabulary 기준)

37개 문항, 51행, 오답 21행, 가명 3개 미만, 끼운 변형 1행입니다.

| 모델 | Log Loss ↓ | Brier ↓ | ROC-AUC ↑ | Accuracy ↑ |
|---|---:|---:|---:|---:|
| SmallLSTM v15 | 0.6587 | 0.2332 | 0.6278 | 0.5686 |
| majority | - | 0.4118 | - | 0.5882 |
| overall-mean | 0.9392 | 0.3254 | 0.5000 | 0.5882 |
| per-question | 0.9375 | 0.3243 | 0.5000 | 0.5882 |
| per-concept | 1.0406 | 0.3382 | 0.5040 | 0.5882 |
| per-participant | - | - | - | - |
| past-concept-ratio-v1 | 0.6690 | 0.2363 | 0.6246 | 0.6275 |

과거 개념 기준선 대비 확률 지표 차이는 작고 Accuracy는 낮습니다. 전체 검증 대비 성능 저하가 관측되지만 표본이 작아 일반화 성능을 확정할 수 없습니다.

#### 오답 탐지 분석 (Threshold 0.5)

| 실제 / 예측 | 오답(0) | 정답(1) |
|---|---:|---:|
| 오답(0) | TN = 0 | FP = 34 |
| 정답(1) | FN = 1 | TP = 80 |

- 오답 탐지율: 0 / 34 = 0%; 오답 Precision: 0 / 1 = 0%; 오답 F1: 0
- Train 예측: 정답 1,862건, 오답 214건; 확률 최소 0.333558, 최대 0.967663, 평균 0.738471
- Validation 예측: 정답 114건, 오답 1건. 유일한 오답 예측도 실제 정답입니다.
- ROC-AUC 0.7075는 순위 구분 능력을 나타내며, Threshold 0.5에서 오답 탐지가 가능하다는 의미는 아닙니다.

FP 인덱스 34개가 전달되었지만 `FP 사례가 없습니다`와 `None`이 출력되었습니다. 이전 첨부 코드에서는 해당 문구가 빈 FP 배열 조건에서만 출력되므로 이번 로그와 일치하지 않습니다. 실제 실행한 `error_analysis.py`의 경로, 함수 구현, 들여쓰기 및 분기 조건을 재확인해야 합니다. 비교 가능한 이력이 없었다고 단정할 수 없습니다.

#### 전체 데이터 실험(v11)과 비교

| 항목 | v11 전체 | v15 개론 |
|---|---:|---:|
| Train / Validation | 2080 / 121 | 2076 / 115 |
| Best Epoch / 종료 | 216 / 316 | 224 / 324 |
| Log Loss | 0.5764 | 0.5740 |
| Brier | 0.1951 | 0.1924 |
| ROC-AUC | 0.7110 | 0.7075 |
| Accuracy | 0.6694 | 0.6957 |
| 오답 탐지율 | 0% | 0% |

검증 집합이 다르므로 직접적인 개선 효과로 해석하지 않습니다. 전체 학습 모델의 예측을 동일 개론 115행으로 제한하여 비교해야 합니다. 필요하면 기존 모델을 다시 학습하되 전체 Validation으로 선택한 체크포인트인지 개론 Validation으로 선택한 체크포인트인지 구분합니다.

#### 채점 결과 및 다음 작업

예측 확률, event_id, Validation target 개수 모두 115건으로 일치하며 채점 결과 저장까지 완료했습니다.

저장 경로: `.local/validation-results/2026-12-06/small-lstm-2026-12-06-v15/`

- [x] 개론 전용 학습 및 Validation 채점 성공
- [ ] FP 34건과 사례 없음 출력의 불일치 원인 확인
- [ ] 동일 개론 Validation에서 전체 학습 모델과 비교
- [ ] Threshold 후보별 오답 Recall, Precision, F1 및 혼동 행렬 비교 (공통 채점 Accuracy는 0.5 고정)
- [ ] 가중치 및 정규화 통제 실험, 여러 Seed에서 재현성 확인
- [ ] 최신 score.py 및 단위 테스트 확인, 최종 Test는 설정 확정 후 평가

현재 상태: 개론 전용 평가 오류는 실행 로그상 해결되었으나 과적합 및 오답 탐지 문제는 미해결입니다. 최신 소스와 결과 JSON은 직접 확인하지 않았으며, 위 수치는 제공된 실행 로그를 기준으로 기록했습니다.
