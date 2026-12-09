"""검증 예측을 공통 채점기에 넘기고, 기준 확률별로 오답을 몇 건 잡는지 셈."""
import torch

from learning_server.score import score_validation
from learning_server.starter import metrics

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


def roc_auc(targets, probabilities):
    """공통 채점기와 같은 함수로 ROC-AUC 를 셈. 정답이나 오답 한쪽만 있으면 None."""
    return metrics([int(target) for target in targets], [float(value) for value in probabilities])["roc_auc"]


def roc_auc_within_person(targets, probabilities, people):
    """한 사람의 행만 모아 ROC-AUC 를 내고, 사람마다 낸 값을 그 사람의 행 수로 가중 평균함.
    정답과 오답이 모두 있는 사람만 셈. 그런 사람이 없으면 값은 None. 센 사람 수를 같이 돌려줌."""
    groups = {}
    for target, probability, person in zip(targets, probabilities, people):
        groups.setdefault(person, ([], []))
        groups[person][0].append(target)
        groups[person][1].append(probability)
    total = count = used = 0
    for person_targets, person_probabilities in groups.values():
        value = roc_auc(person_targets, person_probabilities)
        if value is None:
            continue
        total += value * len(person_targets)
        count += len(person_targets)
        used += 1
    return (total / count if count else None), used


def past_ratio(inputs):
    """입력에 든 지난 풀이(최근 length 개)에서 맞힌 비율. (맞힌 수 + 0.8) / (푼 수 + 1) 로 계산함.
    모델과 비교하는 기준선이며, 지난 풀이가 없는 행은 0.8 이 됨."""
    return [(sum(results[:size]) + 0.8) / (size + 1) for results, size in zip(inputs["results"], inputs["lengths"])]


def compare_rows(name, split, probabilities):
    """구간 하나에서 모델과 맞힌 비율 기준선의 전체·같은 사람 안 ROC-AUC 를 한 줄로 모음."""
    targets, people = split["targets"], split["participants"]
    ratio = past_ratio(split["inputs"])
    model_within, people_used = roc_auc_within_person(targets, probabilities, people)
    ratio_within, _ = roc_auc_within_person(targets, ratio, people)
    return {"name": name, "rows": len(targets), "wrong": sum(1 for target in targets if target == 0), "people_used": people_used,
            "model": roc_auc(targets, probabilities), "model_within": model_within,
            "past_ratio": roc_auc(targets, ratio), "past_ratio_within": ratio_within}


def render_compare(rows, length):
    def cell(value):
        return "-" if value is None else "%.4f" % value
    lines = ["모델과 맞힌 비율 기준선의 ROC-AUC (맞힌 비율은 지난 풀이 최근 %d개에서 맞힌 비율을 정답 확률로 넣은 값입니다)" % length,
             "구간 | 행(오답) | 같은 사람 안을 센 사람 | 모델 전체 | 모델 같은 사람 안 | 맞힌 비율 전체 | 맞힌 비율 같은 사람 안"]
    for row in rows:
        lines.append("%s | %d(%d) | %d명 | %s | %s | %s | %s" % (
            row["name"], row["rows"], row["wrong"], row["people_used"], cell(row["model"]), cell(row["model_within"]),
            cell(row["past_ratio"]), cell(row["past_ratio_within"])))
    return "\n".join(lines)

