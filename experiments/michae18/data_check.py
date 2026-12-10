
import json
from pathlib import Path
from sklearn.metrics import roc_auc_score
from collections import defaultdict
import numpy as np

path = Path(
    "../study-data/"
    "common-input-f8-ai-20261203/"
    "recorded/records/ai-validation.jsonl"
)

# 전체 데이터 최근 32개 풀이 기록에서 정답률을 계산하는 함수
def calculate_recent_accuracy(
    history,
    window_size=32,
    default=0.5
):
    recent = history[-window_size:]

    if not recent:
        return default

    return sum(recent) / len(recent)



#  사용자 별 ROC-AUC 계산 함수
def calculate_within_user_auc(
    user_ids,
    y_true,
    y_score
):
    if not (
        len(user_ids) == len(y_true) == len(y_score)
    ):
        raise ValueError("입력 데이터 길이가 다릅니다.")

    groups = defaultdict(list)

    # 1. 학습자별 데이터 분리
    for uid, label, score in zip(
        user_ids, y_true, y_score
    ):
        groups[uid].append((label, score))
        # print(f'users_result_num: {len(groups)}')

    aucs = []
    weights = []
    skipped_users = 0
    skipped_samples = 0

    print("\n===== User별 ROC-AUC =====")

    # 2. 학습자별 AUC 계산
    for uid, records in groups.items():

        labels = [r[0] for r in records]
        scores = [r[1] for r in records]

        # 정답 또는 오답만 존재하는 학습자 제외
        if len(set(labels)) < 2:
            skipped_users += 1
            skipped_samples += len(records)

            print(
                f"User: {uid} | "
                f"Samples: {len(records)} | "
                f"AUC: N/A"
            )
            continue

        user_auc = roc_auc_score(labels, scores)

        aucs.append(user_auc)
        weights.append(len(records))

        print(
            f"User: {uid} | "
            f"Samples: {len(records)} | "
            f"Correct: {sum(labels)} | "
            f"Wrong: {len(labels) - sum(labels)} | "
            f"AUC: {user_auc:.5f}"
        )

    # 3. 평가 대상 학습자가 없는 경우
    if not aucs:
        return float("nan")

    # 4. 풀이 개수 기반 가중 평균
    within_auc = np.average(
        aucs,
        weights=weights
    )

    print("\n===== User Evaluation Summary =====")
    print(f"Total Users: {len(groups)}")
    print(f"Evaluated Users: {len(aucs)}")
    print(f"Skipped Users: {skipped_users}")
    print(f"Evaluated Samples: {sum(weights)}")
    print(f"Skipped Samples: {skipped_samples}")
    print(f"Macro User AUC: {np.mean(aucs):.5f}")

    return within_auc

y_true = []
y_score = []
user_ids = []

with path.open("r", encoding="utf-8") as f:

    for line in f:
        sample = json.loads(line)
        if sample["course"] != "intro":
            continue

        # 1. 과거 풀이 기록 접근
        sequence_history = (
            sample["features"]["sequence_history"][-32:]
        )

        # 2. 과거 문제 정답 여부 추출
        history = [
            item["result"]
            for item in sequence_history
        ]

        # 3. 최근 32개 정답률 계산
        probability = calculate_recent_accuracy(history)

        # 4. 현재 문제 실제 정답
        label = sample["target"]

        # 5. 학습자 ID
        user_id = sample["participant"]

        # 6. 평가 데이터 저장
        y_true.append(label)
        y_score.append(probability)
        user_ids.append(user_id)

auc = roc_auc_score(y_true, y_score)
user_auc = calculate_within_user_auc(user_ids, y_true, y_score)

print(f"Samples: {len(y_true)}")
print(f"Global ROC-AUC: {auc:.5f}")
print(f"Within-User ROC-AUC: {user_auc:.5f}")