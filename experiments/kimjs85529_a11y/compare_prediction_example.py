import csv
import math

from learning_server.input_example import batch, load
from experiments.kimjs85529_a11y.inspect_gaps import select_query_gaps
from experiments.kimjs85529_a11y.model import (
    DATASET_PATH,
    HISTORY_LENGTH,
    TRACK,
    make_model_inputs,
)


SPLIT = "validation"
PREDICTION_DIR = DATASET_PATH.parent.parent / "model-predictions"


def read_predictions(path, expected_version):
    predictions = {}

    with path.open(encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            event_id = row["event_id"]
            probability = float(row["probability"])

            if not event_id or event_id in predictions:
                raise ValueError(
                    f"{path.name}: 비어 있거나 중복된 event_id {event_id!r}"
                )
            if row["model_version"] != expected_version:
                raise ValueError(f"{path.name}: 모델 버전을 확인하세요.")
            if not math.isfinite(probability) or not 0 <= probability <= 1:
                raise ValueError(f"{event_id}: 잘못된 확률 {probability}")

            predictions[event_id] = probability

    return predictions


def print_concept_gaps(concepts, seconds, known, names):
    selected = select_query_gaps(concepts, seconds, known, names)

    print("등록 개념별 풀이 간격:")

    # 모델과 동일하게 PAD(0), UNK(1)를 제외합니다.
    for j in range(2, len(concepts)):
        if concepts[j] == 1:
            if known[j]:
                print(f"  [{j}] {names[j]}: {seconds[j]:g}초 (확인됨)")
            else:
                print(f"  [{j}] {names[j]}: 미확인")

    if not selected:
        print("  등록 개념 없음")
    elif selected[0]["known"]:
        print(f"선택된 개념: {selected[0]['concept_name']}")
    else:
        print("확인된 간격 없음")


def main():
    small = read_predictions(
        PREDICTION_DIR / f"small-lstm-retrained-{SPLIT}.csv",
        "small-lstm-retrained-v1",
    )
    timegap = read_predictions(
        PREDICTION_DIR / f"timegap-lstm-{SPLIT}.csv",
        "timegap-lstm-v1",
    )

    _, vocabulary = load(str(DATASET_PATH), TRACK, "train")
    rows, eval_vocabulary = load(str(DATASET_PATH), TRACK, SPLIT)
    if vocabulary != eval_vocabulary:
        raise ValueError("Train과 validation의 vocabulary가 다릅니다.")

    data = batch(rows, vocabulary, length=HISTORY_LENGTH)
    event_ids = data["event_ids"]

    if not event_ids or len(event_ids) != len(set(event_ids)):
        raise ValueError("평가 데이터가 비어 있거나 event_id가 중복되었습니다.")
    if set(event_ids) != set(small) or set(event_ids) != set(timegap):
        raise ValueError("두 예측 CSV와 원본 평가 데이터의 event_id 집합이 다릅니다.")

    differences = [abs(small[e] - timegap[e]) for e in event_ids]
    largest = max(differences)
    top_indices = [i for i, diff in enumerate(differences) if diff == largest]

    inputs = data["inputs"]

    # 평가 때와 같은 전처리 함수로 모델의 시간 입력을 재구성합니다.
    time_features = make_model_inputs(inputs, device="cpu")["time_features"]

    print(f"평가 구간: {SPLIT}")
    print(f"두 CSV와 원본이 1:1로 일치한 풀이: {len(event_ids)}건")
    print(f"최대 정답 확률 차이: {largest * 100:.6f}%p")
    print(f"최대 차이를 기록한 풀이: {len(top_indices)}건")

    for i in top_indices:
        event_id = event_ids[i]
        actual = int(data["targets"][i])
        p_small = small[event_id]
        p_timegap = timegap[event_id]

        print(f"\n===== 풀이 {event_id} =====")
        print(f"실제 결과: {actual} ({'정답' if actual == 1 else '오답'})")
        print(f"SmallLSTM 정답 확률:   {p_small:.8f} ({p_small:.4%})")
        print(f"TimeGapLSTM 정답 확률: {p_timegap:.8f} ({p_timegap:.4%})")

        print_concept_gaps(
            inputs["query_concepts"][i],
            inputs["query_gap_seconds"][i],
            inputs["query_gap_known"][i],
            vocabulary["concepts"],
        )
        print(f"모델 시간 입력 [gap_log, gap_known]: {time_features[i].tolist()}")

        small_error = abs(actual - p_small)
        timegap_error = abs(actual - p_timegap)
        print(f"SmallLSTM 절대오차:   {small_error:.8f}")
        print(f"TimeGapLSTM 절대오차: {timegap_error:.8f}")

        if small_error < timegap_error:
            closer = "SmallLSTM"
        elif timegap_error < small_error:
            closer = "TimeGapLSTM"
        else:
            closer = "두 모델 동일"

        print(f"이 풀이에서 실제 결과에 더 가까운 예측: {closer}")


if __name__ == "__main__":
    main()