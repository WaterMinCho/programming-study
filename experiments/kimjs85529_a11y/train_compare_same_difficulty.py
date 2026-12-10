import csv
from pathlib import Path

import torch

from experiments.common import conditions as common_conditions
from experiments.common.data import load_split
from experiments.common.input_signal import measure
from experiments.common.run import parser, run
from experiments.common.training import get_device, set_seed

from .train_compare_intro import (
    build_small_lstm,
    build_timegap_lstm,
    save_history,
)

from .same_difficulty_model import (
    SmallSameDifficultyLSTM,
    TimeGapSameDifficultyLSTM,
    copy_same_difficulty_weights,
    to_inputs,
)


# ==================================================
# 1. SmallLSTM + 같은 난이도 정답 비율 모델 생성
# ==================================================

def build_small_same_difficulty_lstm(
    vocabulary,
    conditions,
):

    original = build_small_lstm(
        vocabulary,
        conditions,
    )

    model = SmallSameDifficultyLSTM(
        len(vocabulary["questions"]),
        len(vocabulary["concepts"]),
    )

    copy_same_difficulty_weights(
        original,
        model,
    )

    model.dropout.p = conditions.dropout

    return model


# ==================================================
# 2. TimeGapLSTM + 같은 난이도 정답 비율 모델 생성
# ==================================================

def build_timegap_same_difficulty_lstm(
    vocabulary,
    conditions,
):

    original = build_timegap_lstm(
        vocabulary,
        conditions,
    )

    model = TimeGapSameDifficultyLSTM(
        len(vocabulary["questions"]),
        len(vocabulary["concepts"]),
    )

    copy_same_difficulty_weights(
        original,
        model,
    )

    model.dropout.p = conditions.dropout

    return model


# ==================================================
# 3. 기존 모델과 확장 모델의 초기 출력 일치 확인
# ==================================================

def check_same_start(conditions):

    device = get_device()

    validation = load_split(
        conditions,
        "validation",
    )

    vocabulary = validation["vocabulary"]

    inputs = to_inputs(
        validation["inputs"],
        device,
    )

    pairs = [
        (
            "SmallLSTM",
            build_small_lstm,
            build_small_same_difficulty_lstm,
        ),
        (
            "TimeGapLSTM",
            build_timegap_lstm,
            build_timegap_same_difficulty_lstm,
        ),
    ]

    print("\n===== Initial Output Check =====")

    for name, build_original, build_extended in pairs:

        set_seed(conditions.seed)

        original = build_original(
            vocabulary,
            conditions,
        ).to(device).eval()

        set_seed(conditions.seed)

        extended = build_extended(
            vocabulary,
            conditions,
        ).to(device).eval()

        with torch.no_grad():

            original_output = original(inputs)
            extended_output = extended(inputs)

            torch.testing.assert_close(
                original_output,
                extended_output,
                atol=1e-6,
                rtol=1e-6,
            )

        difference = (
            original_output - extended_output
        ).abs().max().item()

        original_params = sum(
            p.numel()
            for p in original.parameters()
        )

        extended_params = sum(
            p.numel()
            for p in extended.parameters()
        )

        assert extended_params - original_params == 1

        assert torch.count_nonzero(
            extended.fc.weight[:, -1:]
        ).item() == 0

        print(
            f"{name} initial output difference: "
            f"{difference:.12g}"
        )

        print(
            f"Added parameters: "
            f"{extended_params - original_params}"
        )

    print("PASS: Initial outputs are equal")


# ==================================================
# 4. 공통 입력 특성 평가 결과 가져오기
# ==================================================

def load_signal_references(conditions):

    # 공통 input_signal.py의 measure()를 사용한다.
    # 입력별 ROC-AUC를 직접 구현하거나
    # 평가 기준값을 상수로 선언하지 않는다.

    rows = measure(
        conditions,
        [
            "past_ratio",
            "easy_score",
            "same_difficulty_ratio",
        ],
    )

    references = {
        (row["signal"], row["part"]): row
        for row in rows
    }

    print("\n===== Common Input Signal Evaluation =====")

    print(
        "Signal | Split | Rows | "
        "Overall AUC | Within-person AUC"
    )

    for row in rows:

        print(
            f"{row['signal']} | "
            f"{row['part']} | "
            f"{row['rows']} | "
            f"{format_value(row['overall'])} | "
            f"{format_value(row['within'])}"
        )

    return references, rows


# ==================================================
# 5. 기준값 대비 차이 계산
# ==================================================

def difference(value, reference):

    if value is None or reference is None:
        return None

    return value - reference


# ==================================================
# 6. 공통 채점 결과에서 비교표 생성
# ==================================================

def build_summary_rows(
    name,
    conditions,
    outcome,
    references,
):

    rows = []

    for compared in outcome["compared"]:

        # 모델 ROC-AUC는 공통 run()의 결과를 사용한다.

        overall = compared["model"]

        within = compared["model_within"]

        split = compared["name"]

        # 과거 정답 비율 기준선도 공통 run() 결과를 사용한다.

        past_overall = compared["past_ratio"]

        past_within = compared["past_ratio_within"]

        # 입력 자체의 평가 결과는 공통 measure()에서 가져온다.

        easy_reference = references.get(
            ("easy_score", split),
            {},
        )

        same_reference = references.get(
            ("same_difficulty_ratio", split),
            {},
        )

        easy_overall = easy_reference.get(
            "overall"
        )

        easy_within = easy_reference.get(
            "within"
        )

        same_overall = same_reference.get(
            "overall"
        )

        same_within = same_reference.get(
            "within"
        )

        rows.append({

            "seed": conditions.seed,

            "model": name,

            "split": split,

            "rows": compared["rows"],

            "wrong": compared["wrong"],

            "people_used": compared["people_used"],

            "best_epoch": outcome["best_epoch"],

            "stop_epoch": outcome["history"][-1]["epoch"],

            "roc_auc": overall,

            "within_person_roc_auc": within,

            "past_ratio_auc": past_overall,

            "past_ratio_within_auc": past_within,

            "easy_score_auc": easy_overall,

            "easy_score_within_auc": easy_within,

            "same_difficulty_ratio_auc": same_overall,

            "same_difficulty_ratio_within_auc": same_within,

            "difference_from_past_ratio": difference(
                overall,
                past_overall,
            ),

            "difference_from_past_ratio_within": difference(
                within,
                past_within,
            ),

            "difference_from_easy_score": difference(
                overall,
                easy_overall,
            ),

            "difference_from_easy_score_within": difference(
                within,
                easy_within,
            ),

            "difference_from_same_difficulty": difference(
                overall,
                same_overall,
            ),

            "difference_from_same_difficulty_within": difference(
                within,
                same_within,
            ),
        })

    return rows


# ==================================================
# 7. CSV 저장
# ==================================================

def save_csv(path, rows):

    if not rows:
        return

    with path.open(
        "w",
        newline="",
        encoding="utf-8-sig",
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=list(rows[0]),
        )

        writer.writeheader()
        writer.writerows(rows)


# ==================================================
# 8. 출력 형식
# ==================================================

def format_value(value):

    if value is None:
        return "N/A"

    return f"{value:.6f}"


# ==================================================
# 9. 최종 모델 성능 비교
# ==================================================

def print_summary(rows):

    print("\n===== Final Model Comparison =====")

    print(
        "Seed | Model | Split | Best Epoch | "
        "Overall AUC | Within-person AUC"
    )

    for row in rows:

        print(
            f"{row['seed']} | "
            f"{row['model']} | "
            f"{row['split']} | "
            f"{row['best_epoch']} | "
            f"{format_value(row['roc_auc'])} | "
            f"{format_value(row['within_person_roc_auc'])}"
        )

    intro_rows = {
        row["model"]: row
        for row in rows
        if row["split"] == "validation intro"
    }

    pairs = [
        (
            "SmallLSTM",
            "SmallSameDifficultyLSTM",
        ),
        (
            "TimeGapLSTM",
            "TimeGapSameDifficultyLSTM",
        ),
    ]

    print(
        "\n===== Effect of Same Difficulty Ratio ====="
    )

    for original, extended in pairs:

        if (
            original not in intro_rows
            or extended not in intro_rows
        ):
            continue

        old = intro_rows[original]
        new = intro_rows[extended]

        print(f"\n{extended} - {original}")

        for key in (
            "roc_auc",
            "within_person_roc_auc",
        ):

            value = difference(
                new[key],
                old[key],
            )

            print(
                f"{key}: "
                + (
                    "N/A"
                    if value is None
                    else f"{value:+.6f}"
                )
            )

    print("\n===== Reference Comparison =====")

    for name, row in intro_rows.items():

        print(f"\n{name}")

        print(
            "Model:",
            format_value(row["roc_auc"]),
            "/",
            format_value(
                row["within_person_roc_auc"]
            ),
        )

        print(
            "Past ratio:",
            format_value(row["past_ratio_auc"]),
            "/",
            format_value(
                row["past_ratio_within_auc"]
            ),
        )

        print(
            "Easy score:",
            format_value(row["easy_score_auc"]),
            "/",
            format_value(
                row["easy_score_within_auc"]
            ),
        )

        print(
            "Same difficulty ratio:",
            format_value(
                row["same_difficulty_ratio_auc"]
            ),
            "/",
            format_value(
                row["same_difficulty_ratio_within_auc"]
            ),
        )

        for key in (
            "difference_from_past_ratio",
            "difference_from_past_ratio_within",
            "difference_from_easy_score",
            "difference_from_easy_score_within",
            "difference_from_same_difficulty",
            "difference_from_same_difficulty_within",
        ):

            value = row[key]

            print(
                f"{key}: "
                + (
                    "N/A"
                    if value is None
                    else f"{value:+.6f}"
                )
            )


# ==================================================
# 10. 전체 비교 학습 실행
# ==================================================

def main():

    # 공통 실행 옵션 및 학습 조건을 사용한다.

    args = parser(
        "Compare four LSTM models with same difficulty ratio."
    ).parse_args()

    conditions = common_conditions.from_args(args)

    out = (
        Path(conditions.dataset).parent
        / "comparison_results_same_difficulty"
        / f"seed-{conditions.seed}"
    )

    out.mkdir(
        parents=True,
        exist_ok=True,
    )

    print(common_conditions.describe(conditions))

    print("Device:", get_device())

    # 공통 입력 특성 평가 결과 확보

    references, signal_rows = load_signal_references(
        conditions
    )

    save_csv(
        out / "input_signal_comparison.csv",
        signal_rows,
    )

    # 기존 모델과 확장 모델의 초기 출력 검증

    check_same_start(conditions)

    # 비교 대상 모델

    models = [
        (
            "SmallLSTM",
            build_small_lstm,
        ),
        (
            "SmallSameDifficultyLSTM",
            build_small_same_difficulty_lstm,
        ),
        (
            "TimeGapLSTM",
            build_timegap_lstm,
        ),
        (
            "TimeGapSameDifficultyLSTM",
            build_timegap_same_difficulty_lstm,
        ),
    ]

    summary_rows = []

    for name, build in models:

        print(f"\n===== Training {name} =====")

        model_name = (
            f"{name.lower()}"
            f"-same-difficulty-seed-{conditions.seed}"
        )

        # 학습, 예측, 공식 채점, ROC-AUC 계산,
        # 기준 확률별 오답 집계 및 응용 평가까지
        # 공통 run() 함수에서 처리한다.

        outcome = run(
            model_name,
            build,
            to_inputs,
            conditions,
        )

        # 기존 담당 코드의 저장 함수를 재사용한다.

        save_history(
            out,
            name,
            outcome,
        )

        # 공통 채점 결과를 그대로 가져와 비교표를 만든다.

        summary_rows.extend(
            build_summary_rows(
                name,
                conditions,
                outcome,
                references,
            )
        )

        save_csv(
            out / "model_comparison.csv",
            summary_rows,
        )

        del outcome

        if torch.cuda.is_available():
            torch.cuda.empty_cache()

    print_summary(summary_rows)

    print("\n===== EXPERIMENT COMPLETED =====")

    print("Output directory:", out)

    print(
        "Independent Test evaluation "
        "was not performed."
    )


if __name__ == "__main__":

    main()