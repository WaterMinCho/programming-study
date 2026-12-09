"""공통 지표 계산을 재사용한 같은 사람 ROC-AUC 집계."""
import math
from collections import defaultdict

from learning_server import starter
from learning_server.input_example import load

REFERENCE_AUC = 0.647


def load_validation_groups(conditions, validation):
    rows, vocabulary = load(str(conditions.dataset), conditions.track, "validation")
    if conditions.course != "all":
        rows = [row for row in rows if row.get("course") == conditions.course]
    if vocabulary != validation["vocabulary"]:
        raise ValueError("Validation vocabulary mismatch")
    by_id = {row["event_id"]: row for row in rows}
    event_ids = list(validation["event_ids"])
    targets = list(validation["targets"])
    if (len(by_id) != len(rows) or len(event_ids) != len(targets)
            or len(set(event_ids)) != len(event_ids)
            or set(event_ids) != set(by_id)):
        raise ValueError("Validation event ID mismatch")
    groups = []
    for event_id, target in zip(event_ids, targets):
        row = by_id[event_id]
        if row["target"] != target:
            raise ValueError("Validation target mismatch")
        group = row["participant"]
        if not isinstance(group, str) or not group:
            raise ValueError("Invalid participant")
        groups.append(group)
    return groups


def calculate_within_person_auc(targets, probabilities, groups):
    targets = list(targets)
    probabilities = [float(p) for p in probabilities]
    groups = list(groups)
    if not len(targets) == len(probabilities) == len(groups):
        raise ValueError("Input lengths differ")
    if any(t not in (0, 1) for t in targets):
        raise ValueError("Targets must be binary")
    if any(not math.isfinite(p) or not 0 <= p <= 1 for p in probabilities):
        raise ValueError("Invalid probability")
    indices = defaultdict(list)
    for i, group in enumerate(groups):
        indices[group].append(i)
    weighted_sum = 0.0
    valid_rows = 0
    for positions in indices.values():
        person_targets = [targets[i] for i in positions]
        if len(set(person_targets)) < 2:
            continue
        # ROC-AUC 공식은 새로 구현하지 않고 공통 함수를 호출한다.
        auc = starter.metrics(person_targets, [probabilities[i] for i in positions])["roc_auc"]
        if auc is None:
            raise ValueError("Common metric returned no AUC for a mixed-class group")
        weighted_sum += auc * len(positions)
        valid_rows += len(positions)
    return {
        "within_person_auc": weighted_sum / valid_rows if valid_rows else None,
        "valid_rows": valid_rows,
        "excluded_rows": len(targets) - valid_rows,
    }
