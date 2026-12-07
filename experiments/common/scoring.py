"""검증 예측을 공통 채점기에 넘기고, 기준 확률별로 오답을 몇 건 잡는지 셈."""
import torch

from learning_server.score import score_validation

THRESHOLDS = (0.6, 0.65, 0.7, 0.75)


def predict(model, inputs):
    """평가 모드에서 정답 확률을 계산해 파이썬 수의 목록으로 돌려줌."""
    model.eval()
    with torch.no_grad():
        return model(inputs).sigmoid().cpu().tolist()


def score(conditions, model_name, event_ids, probabilities):
    """공통 채점기로 검증 구간을 채점함. 과정을 거른 학습이면 채점도 그 과정 행만 함."""
    return score_validation(dataset_path=conditions.dataset, track=conditions.track, event_ids=event_ids,
                            probabilities=probabilities, model_name=model_name,
                            course=None if conditions.course == "all" else conditions.course)


def threshold_rows(probabilities, targets, thresholds=THRESHOLDS):
    """정답 확률이 기준보다 낮으면 오답으로 예측했다고 보고, 실제 오답과 실제 정답에서 각각 몇 건이 그렇게 됐는지 셈."""
    pairs = list(zip(probabilities, targets))
    wrong = [p for p, target in pairs if target == 0]
    right = [p for p, target in pairs if target == 1]
    return [{"threshold": threshold, "wrong_total": len(wrong), "wrong_caught": sum(p < threshold for p in wrong),
             "right_total": len(right), "right_flagged": sum(p < threshold for p in right)} for threshold in thresholds]


def render_thresholds(rows):
    lines = ["기준 확률 | 오답 중 오답으로 예측 | 정답 중 오답으로 예측"]
    for row in rows:
        lines.append("%.2f | %d건 중 %d건 | %d건 중 %d건" % (
            row["threshold"], row["wrong_total"], row["wrong_caught"], row["right_total"], row["right_flagged"]))
    return "\n".join(lines)
