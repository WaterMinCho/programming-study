"""문제 번호 없이 계산되는 입력 하나를 학습 없이 그대로 정답 확률로 넣어 ROC-AUC 를 셈.

모델에 넣기 전에 그 입력만으로 정답과 오답이 갈리는지 보려는 것임. 개론 train, 개론 validation, 응용 validation 에서
전체와 같은 사람 안 값을 출력함. 학습 구간의 문제 번호는 가리지 않음(여기 입력은 문제 번호를 쓰지 않음). 평가(test) 구간은 읽지 않음.

    python -m experiments.common.input_signal
    python -m experiments.common.input_signal --dataset <자료 폴더> --signals easy_score same_difficulty_ratio
"""
import argparse
import dataclasses

import numpy as np

from experiments.common.conditions import Conditions
from experiments.common.data import load_split
from experiments.common.scoring import roc_auc, roc_auc_within_person

PARTS = (("train", "intro"), ("validation", "intro"), ("validation", "app"))


def past_ratio(raw):
    """지난 풀이(최근 length 개)에서 맞힌 비율. 맞힌 비율 기준선(scoring.past_ratio)과 같은 식임."""
    results, lengths = np.asarray(raw["results"], dtype=float), np.asarray(raw["lengths"], dtype=float)
    return (results.sum(axis=1) + 0.8) / (lengths + 1)


def easy_score(raw):
    """이번 문제가 쉬울수록 큰 값. 난이도 1·2·3 이 0.6·0.4·0.2 가 됨."""
    return (4 - np.asarray(raw["query_difficulty"], dtype=float)) / 5


def same_difficulty_ratio(raw):
    """지난 풀이 가운데 이번 문제와 난이도가 같은 문제에서 맞힌 비율. 난이도를 모르는 지난 풀이는 세지 않음."""
    results = np.asarray(raw["results"], dtype=float)
    same = np.asarray(raw["difficulties"]) == np.asarray(raw["query_difficulty"])[:, None]
    same &= np.asarray(raw["difficulty_known"], dtype=bool)
    return ((results * same).sum(axis=1) + 0.8) / (same.sum(axis=1) + 1)


def _same_concept(raw):
    concepts, query = np.asarray(raw["concepts"], dtype=float), np.asarray(raw["query_concepts"], dtype=float)
    return ((concepts * query[:, None, :]).sum(axis=2) > 0) & np.asarray(raw["mask"], dtype=bool)


def same_concept_ratio(raw):
    """지난 풀이 가운데 이번 문제와 개념이 하나라도 같은 문제에서 맞힌 비율.
    번호표에 없는 개념은 모두 <UNK> 한 칸으로 들어가므로, <UNK> 끼리도 같은 개념으로 셈."""
    results = np.asarray(raw["results"], dtype=float)
    same = _same_concept(raw)
    return ((results * same).sum(axis=1) + 0.8) / (same.sum(axis=1) + 1)


def seen_concept(raw):
    """이번 문제와 같은 개념을 지난 풀이에서 본 적이 있으면 0.6, 없으면 0.4."""
    return np.where(_same_concept(raw).any(axis=1), 0.6, 0.4)


SIGNALS = {function.__name__: function for function in (past_ratio, easy_score, same_difficulty_ratio, same_concept_ratio, seen_concept)}


def measure(conditions, names):
    """구간과 입력마다 전체·같은 사람 안 ROC-AUC 를 모음. 학습 구간도 문제 번호를 가리지 않고 읽음.
    자료에 그 과정의 행이 없는 구간은 행 수 0 으로 적고 넘어감."""
    rows = []
    for split, course in PARTS:
        try:
            part = load_split(dataclasses.replace(conditions, course=course, hide_rate=0), split)
        except ValueError:
            rows.extend({"signal": name, "part": "%s %s" % (split, course), "rows": 0, "overall": None, "within": None} for name in names)
            continue
        targets, people = part["targets"], part["participants"]
        for name in names:
            score = SIGNALS[name](part["inputs"]).tolist()
            within, _ = roc_auc_within_person(targets, score, people)
            rows.append({"signal": name, "part": "%s %s" % (split, course), "rows": len(targets),
                         "overall": roc_auc(targets, score), "within": within})
    return rows


def render(rows):
    def cell(value):
        return "-" if value is None else "%.3f" % value
    lines = ["입력 | 구간 | 행 | 전체 | 같은 사람 안"]
    for row in rows:
        lines.append("%s | %s | %d | %s | %s" % (row["signal"], row["part"], row["rows"], cell(row["overall"]), cell(row["within"])))
    return "\n".join(lines)


def main():
    defaults = Conditions()
    parser = argparse.ArgumentParser(description="입력 하나를 그대로 정답 확률로 넣어 ROC-AUC 를 셉니다.")
    parser.add_argument("--dataset", default=defaults.dataset)
    parser.add_argument("--track", default=defaults.track)
    parser.add_argument("--length", type=int, default=defaults.length)
    parser.add_argument("--signals", nargs="+", choices=sorted(SIGNALS), default=list(SIGNALS))
    args = parser.parse_args()
    conditions = dataclasses.replace(defaults, dataset=args.dataset, track=args.track, length=args.length)
    print(render(measure(conditions, args.signals)))


if __name__ == "__main__":
    main()
