# 실제 풀이 자료 받기와 샘플 추출

<a id="실제-자료를-받아-샘플로-확인합니다"></a>

[스터디 개발 시작](STUDY_START.md) · [fork에서 PR 보내기](LEARNING_WORKFLOW.md) · [입력 항목 설명](LEARNING_STARTER.md)

WaterMinCho가 준비한 **같은 실제 자료 묶음을 비공개로 받아 각자 샘플링·테스트합니다.** 서버 계정이나 관리용 인증 키는 필요하지 않습니다. 모델 코드는 본인 fork에서 개발하고 공통 프로젝트에 PR로 보냅니다.

<a id="자료를-받아-저장소-밖에-풉니다"></a>

## 비공개 자료 받기와 압축을 풀 위치

스터디에 등록한 Google 계정으로 Drive를 엽니다. 노트북과 자료 파일은 서로 다른 폴더에 있습니다.

- **Colab에서 처음 실습할 때**는 **3.학습추천모델** 폴더의 `01_Colab에서_풀이_샘플_열기.ipynb`를 열고 **파일 → Drive에 사본 저장**을 누릅니다. 기본값 `source = "synthetic"`으로 셀을 위에서부터 실행하면 고정한 커밋 `cc87ec96`의 코드로 버전 5 합성 자료를 만들고 학습 구간의 첫 8건을 읽습니다. 여기까지는 CPU로 충분합니다.
- **Colab에서 실제 파이썬 샘플을 볼 때**는 **ROKEY 모델 스터디 · 공통 학습 자료** 폴더에서 `python-train-s8-seed42.json`을 내려받습니다. 버전 4 묶음에서 뽑은 샘플입니다. ‘풀이 샘플 열기’ 셀을 `source = "file"`, `track = "python"`으로 바꾸고 받은 JSON을 고르세요. 고른 파일이 Colab에 올라갑니다. 노트북은 지정한 과목의 버전 4·5 학습용 샘플을 읽습니다. 버전 8 자료는 아래 설명대로 본인 PC에서 확인합니다.
- **버전 8 실제 자료를 쓸 때**는 같은 폴더에서 `common-input-f8-20261118.zip`을 받습니다. 아래 설명에 따라 압축을 풀고 필요한 수만큼 샘플을 뽑습니다. 같은 폴더의 `common-input-f8-20261118-안내.txt`에도 아래 명령과 자료 수가 적혀 있습니다. 이전 묶음 `common-input-f4-20261112.zip`은 버전 4로 낸 결과를 다시 확인할 때만 씁니다.
- **11월 18일 뒤의 AI 풀이까지 쓸 때**는 같은 폴더에서 `common-input-f8-ai-20261203.zip`을 받습니다. 건수와 푸는 명령은 [11월 18일 뒤에 만든 AI 자료 묶음](#11월-18일-뒤에-만든-ai-자료-묶음)에 있습니다.

담당 이슈에는 자료를 열었는지만 적습니다. 실제 파일·다운로드 주소·개별 풀이 결과는 개인 작업 공간에 보관합니다. ZIP의 SHA-256은 [공통 자료 안내](LEARNING_STARTER.md#세-팀원이-사용할-자료-버전을-맞춥니다)에 있습니다. Windows 터미널에서는 `certutil -hashfile ZIP파일경로 SHA256`, Mac에서는 `shasum -a 256 ZIP파일경로`로 확인합니다. 경로에 공백이 있으면 큰따옴표로 감쌉니다.

압축은 본인 fork를 받은 폴더 옆의 `study-data/common-input-f8-20261118` 폴더에 풉니다. 이 ZIP은 용량을 줄이려고 LZMA 방식으로 묶었습니다. Mac의 `unzip` 명령으로는 풀리지 않고, Windows 탐색기와 Mac의 Finder에서도 풀리지 않을 수 있습니다. Windows와 Mac 모두 `programming-study` 폴더에서 아래 명령으로 풉니다. `ZIP파일경로`는 받은 ZIP을 터미널로 끌어다 놓아 입력해도 됩니다.

```sh
python -m zipfile -e ZIP파일경로 ../study-data/common-input-f8-20261118
```

`study-data/common-input-f8-20261118` 폴더 안에 `recorded`와 `synthetic`이 보이면 됩니다. `python`을 찾지 못하면 Windows는 `py`, Mac은 `python3`로 바꿉니다. 아래 명령에서도 똑같이 바꿉니다.

```text
model-study/
  programming-study/                 본인 fork · 코드와 설명을 커밋합니다
  study-data/                        비공개 · Git에 올리지 않습니다
    common-input-f8-20261118/
      recorded/manifest.json         실제 AI·파이썬 자료
      synthetic/manifest.json        파이썬·AI 가상 자료
    samples/                         직접 뽑은 입력 확인용 샘플
```

| 자료 | 학습 train | 검증 validation | 평가 test |
|---|---|---|---|
| 실제 AI | 953건 | 299건 | 260건 |
| 실제 파이썬 | 223건 | 109건 | 48건 |
| 합성 파이썬 | 8건 | 2건 | 2건 |
| 합성 AI | 8건 | 2건 | 2건 |

이 묶음은 2026년 11월 18일 02시 30분의 서버 사본으로 만들었습니다. 가명은 서버가 학습자마다 붙인 구분값입니다. AI는 학습·검증·평가 구간 모두 가명이 3개입니다. 파이썬은 학습 구간에 4개, 검증 구간에 3개가 있고, 평가 구간에는 3개보다 적습니다. 오답은 AI가 학습 74건·검증 37건·평가 35건, 파이썬이 학습 42건·검증 12건·평가 14건입니다.

파이썬 학습 223건 중 171건은 예측 전에 공개된 과거 이력이 없습니다. 한 사람이 같은 문제를 다시 풀면 같은 문항도 여러 기록에 나올 수 있습니다. 이 171건은 빈 이력을 처리하는 실습에도 씁니다. 나중에 알게 된 결과로 빈 이력을 채우지 않습니다. 사람 수가 적어서 새 학습자에 대한 성능이나 추천 효과를 판단할 규모는 아닙니다. 학습 코드가 끝까지 실행되는지, 과적합이 보이는지 확인하는 데 씁니다.

<a id="11월-18일-뒤에-만든-ai-자료-묶음"></a>

## 11월 18일 뒤에 만든 AI 자료 묶음

같은 Drive 폴더에 AI 풀이만 담은 묶음이 두 개 더 있습니다. 둘 다 공통 입력 버전 8이고 실제 자료(`recorded`)만 들어 있습니다. 새로 실험할 때는 12월 3일 묶음을 씁니다.

| 묶음 | 담은 기록 | 학습 train | 검증 validation | 평가 test |
|---|---|---:|---:|---:|
| `common-input-f8-ai-addition-20261130.zip` | 11월 18일 묶음 뒤부터 11월 30일까지의 AI 풀이 | 2,080건 | 121건 | 231건 |
| `common-input-f8-ai-20261203.zip` | 11월 13일부터 12월 3일까지의 AI 풀이 전체 | 3,651건 | 902건 | 634건 |

11월 30일 묶음은 날짜 수의 70%와 85%에서 구간을 나눴습니다. 풀이가 몰린 날이 모두 학습 구간에 들어가 검증 구간이 121건으로 작았습니다. 12월 3일 묶음은 날짜가 바뀌는 곳 가운데 그 앞까지의 건수가 전체의 70%와 85%에 가장 가까운 곳에서 나눴습니다. `experiments/` 아래 세 폴더의 README에 적힌 2026년 12월 7일까지의 결과는 11월 30일 묶음으로 낸 값입니다. `experiments/michae18/train.py`, `experiments/kimjs85529_a11y/train_compare_intro.py`, `experiments/wamangdoo/train.py`는 [공통 코드](../experiments/common/README.md)의 기본값에 따라 12월 3일 묶음을 읽습니다. `experiments/kimjs85529_a11y`의 다른 스크립트는 11월 30일 묶음을 읽습니다.

12월 3일 묶음의 구간별 구성은 아래와 같습니다. 마지막 기록은 12월 2일입니다.

| 구간 | 기간 | AI 개론 | AI 응용 | 오답 | 모의고사 풀이 | 번호표에 없는 문제 | 가명 |
|---|---|---:|---:|---:|---:|---:|---:|
| 학습 3,651건 | 11월 13일~11월 26일 | 3,647건 | 4건 | 417건 | 30건 | 122건 | 8개 |
| 검증 902건 | 11월 27일~12월 1일 | 646건 | 256건 | 205건 | 763건 | 832건 | 6개 |
| 평가 634건 | 12월 1일~12월 2일 | 384건 | 250건 | 116건 | 620건 | 621건 | 5개 |

검증과 평가 구간은 대부분 모의고사 풀이이고, 그 문제는 학습 구간의 번호표에 없습니다. 번호표에 없는 문제는 문항 번호 입력이 UNK(1번)로 들어가므로, 이 묶음의 검증·평가 점수는 개념과 풀이 이력만으로 처음 보는 문제를 얼마나 맞히는지를 나타냅니다. 첫 시도 정답 비율은 학습 0.89, 검증 0.77, 평가 0.82입니다. AI 응용은 학습 구간에 4건뿐이라 응용만 따로 학습하기는 어렵습니다.

12월 3일 묶음은 풀이 이력을 11월 13일부터 이어서 계산했고, 번호표도 이 묶음의 학습 구간으로 다시 만들었습니다. 11월 30일 묶음으로 학습한 가중치는 이 묶음에서 쓰지 못하고 다시 학습해야 합니다. 두 묶음으로 낸 점수는 검증 구간이 달라 나란히 비교하지 않습니다.

받은 ZIP은 `programming-study` 폴더에서 아래 명령으로 풀고 확인합니다. `tracks`의 `ai`에 학습 3651, 검증 902, 평가 634가 나오면 됩니다.

```sh
python -m zipfile -e ZIP파일경로 ../study-data/common-input-f8-ai-20261203
python -m learning_server.sample check --dataset ../study-data/common-input-f8-ai-20261203/recorded
```

<a id="받은-파일을-확인합니다"></a>

## 자료 파일 검증 명령과 정상 결과

`programming-study` 폴더에서 터미널을 엽니다. SourceTree를 쓰는 사람도 Python 명령은 이 터미널에서 실행합니다. 추가 라이브러리나 GPU는 필요하지 않습니다.

```sh
python -m learning_server.sample check --dataset ../study-data/common-input-f8-20261118/recorded
```

`status`가 `verified`, `source`가 `recorded`, `synthetic`이 `false`이고 `tracks`에 위 표의 행 수가 나오면 실제 자료를 읽은 것입니다. 도구는 학습·검증·평가 파일과 번호표의 해시를 모두 확인합니다. 파일 내용이나 개별 풀이 번호는 출력하지 않습니다.

`No module named learning_server`가 나오면 현재 폴더에 `learning_server`가 있는지 확인합니다. `manifest.json`을 찾지 못하면 한 단계 더 들어가 `recorded`를 지정했는지 확인합니다. "지원하는 공통 입력 버전의 자료를 지정해 주세요."가 나오면 fork의 `main`을 공통 저장소의 `a16b247` 이후로 갱신한 뒤 다시 실행합니다.

<a id="학습-구간에서-8건을-뽑습니다"></a>

## 학습 구간에서 샘플 8건 뽑기

```sh
python -m learning_server.sample sample --dataset ../study-data/common-input-f8-20261118/recorded --track python --split train --size 8 --seed 42 --length 32 --out ../study-data/samples/python-train-s8-seed42-f8.json
```

학습 구간에서 예시 8건을 뽑고 예시마다 최근 풀이 이력을 최대 32개로 맞춥니다. 난수 시드인 `42`를 같은 값으로 지정하면 같은 자료에서 같은 샘플을 뽑습니다. 원래 학습·검증·평가 구분과 학습 자료로 만든 번호표는 유지합니다.

`status: input_checked`, `target_separation: passed`, `padding: passed`를 확인합니다. 이번 정답을 바꿔도 입력이 같고 실제 풀이와 빈 자리를 구분하는지 확인한 결과입니다. `shapes`에는 예시 수와 이력·개념 배열의 크기가 나옵니다. 난이도 항목의 크기는 검사에 사용한 샘플 수와 이력 길이로 표시합니다. `empty_histories`는 이력이 없는 예시 수, `truncated_histories`는 지정한 길이에 맞춰 이력을 자른 예시 수입니다. 모델의 예측·학습·성능을 검사한 결과는 아닙니다.

샘플은 `--out`에 지정한 비공개 JSON 파일로 저장합니다. 이미 있는 파일은 덮어쓰지 않으며 저장소 안에는 만들지 않습니다. 다시 뽑을 때는 새 파일 이름을 지정합니다. 8건보다 적은 구간에서는 `--size`를 줄입니다.

<a id="본인-코드에서-입력과-정답을-나눕니다"></a>

## 샘플에서 모델 입력과 정답 읽기

저장한 파일은 아래처럼 읽습니다. `programming-study` 폴더에서 실행합니다.

```python
import json
from pathlib import Path

path = Path("../study-data/samples/python-train-s8-seed42-f8.json")
sample = json.loads(path.read_text(encoding="utf-8"))
inputs = sample["batch"]["inputs"]
targets = sample["batch"]["targets"]
vocabulary = sample["vocabulary"]
print("예시 수:", len(targets))
print("이력 너비:", len(inputs["questions"][0]))
```

공유 폴더의 `python-train-s8-seed42.json`은 버전 4 샘플이라 난이도 항목이 없습니다. 버전 8 묶음에서 뽑은 샘플에는 `difficulties`, `difficulty_known`, `query_difficulty`, `query_difficulty_known` 네 항목도 들어갑니다. 기록이 없는 값은 `0`과 `False`입니다.

`inputs`만 모델에 전달하고 `targets`는 예측 오차를 계산할 때 사용합니다. 예전 오답의 0과 빈 자리의 0은 `mask`로 구분합니다. 각 모델에서 사용할 항목은 [담당별 미션](LEARNING_MISSIONS.md)을 따릅니다. 배열을 텐서로 바꾸고 실제 모델에 통과시키는 코드는 각자 작성합니다.

AI 과목은 `--track ai`로 바꿔 같은 묶음에서 뽑습니다.

```sh
python -m learning_server.sample sample --dataset ../study-data/common-input-f8-20261118/recorded --track ai --split train --size 8 --seed 42 --length 32 --out ../study-data/samples/ai-train-s8-seed42-f8.json
```

합성 자료로 실행할 때는 `--dataset`을 `../study-data/common-input-f8-20261118/synthetic`으로 바꿉니다. 결과는 별도 파일에 저장하고 합성 자료로 실행했다고 적습니다.

<a id="모델-학습과-평가를-이어갑니다"></a>

## 샘플 테스트 후 전체 자료로 학습·평가하기

8건 샘플로 파일 읽기와 작은 예측부터 확인합니다. 모델 비교에는 원래 학습 구간 전체를 사용하고 검증 구간으로 설정을 고릅니다. 마지막 평가 구간은 최종 비교에 사용합니다. 구간을 섞어 다시 나누거나 샘플만으로 번호표를 새로 만들지 않습니다. 전체 자료를 읽는 코드는 [공통 입력 예제](LEARNING_STARTER.md#세-모델의-공통-입력-형식)에 있습니다.

검증 구간의 풀이 ID와 정답 확률을 [공통 검증 채점기](LEARNING_STARTER.md#공통-검증-채점기)에 넘기세요. 모델 점수와 기준선 여섯 개를 한 표에서 비교할 수 있습니다. 이미 예측 파일이 있다면 [채점 명령](LEARNING_STARTER.md#예측-파일-채점)을 사용하세요. 기준선은 모델 없이 정답 비율만으로 낸 예측입니다. 값마다 표준오차 두 가지도 함께 나옵니다. 지금 실제 자료의 검증·평가 구간은 학습 구간보다 뒤 날짜에 푼 기록입니다. 푼 사람이 몇 명뿐이라서 이 점수를 새 학습자에게도 맞는다는 근거로 쓰지 않습니다. 합성 자료는 코드가 끝까지 돌아가는지 확인하는 용도라서 그 점수를 모델 비교에 쓰지 않습니다.

PR에는 코드·테스트·실행 방법과 실제 확인한 범위를 남깁니다. 예를 들면 “공통 입력 버전 8의 실제 파이썬 자료에서 train 8건, 시드 42, 이력 길이 32로 입력 확인을 통과했음. 모델 학습은 미실행임”처럼 적습니다. 자료 수신·입력 확인·모델 학습을 각각 구분합니다.

실제 기록·샘플 JSON·번호표·개별 예측·실제 자료로 학습한 가중치는 비공개로 보관합니다. 공개 PR에는 합성 자료로 재현하는 테스트를 넣습니다. 실제 자료의 상세 결과는 WaterMinCho에게 비공개로 전달합니다. [실험 기록 양식](LEARNING_EXPERIMENT_TEMPLATE.md)에 사용한 버전과 샘플 설정을 남겨 두면 같은 조건으로 다시 확인할 수 있습니다.
