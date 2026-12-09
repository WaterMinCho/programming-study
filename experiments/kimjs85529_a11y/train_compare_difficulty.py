"""공통 학습·채점 순서로 난이도 추가 모델을 비교한다."""
import csv
import json
from dataclasses import asdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import torch

from experiments.common import conditions as common_conditions
from experiments.common.data import load_split
from experiments.common.run import parser, run
from experiments.common.training import get_device, set_seed
from .train_compare_intro import build_small_lstm, build_timegap_lstm, save_history
from .model import make_model_inputs
from .difficulty_model import (
    TimeGapDifficultyLSTM, make_difficulty_model_inputs, copy_timegap_weights,
)
from .difficulty_scoring import (
    REFERENCE_AUC, load_validation_groups, calculate_within_person_auc,
)


def build_timegap_difficulty_lstm(vocabulary, conditions):
    timegap = build_timegap_lstm(vocabulary, conditions)
    model = TimeGapDifficultyLSTM(
        len(vocabulary["questions"]), len(vocabulary["concepts"])
    )
    copy_timegap_weights(timegap, model)
    model.dropout.p = conditions.dropout
    return model


def check_same_start(conditions):
    device = get_device()
    validation = load_split(conditions, "validation")
    vocabulary = validation["vocabulary"]
    inputs = make_difficulty_model_inputs(validation["inputs"], device)
    outputs = []
    for build in (build_small_lstm, build_timegap_lstm, build_timegap_difficulty_lstm):
        set_seed(conditions.seed)
        model = build(vocabulary, conditions).to(device)
        model.eval()
        with torch.no_grad():
            outputs.append(model(inputs))
    for left, right in zip(outputs, outputs[1:]):
        torch.testing.assert_close(left, right, atol=1e-6, rtol=1e-6)
        print("Initial output max difference:", (left - right).abs().max().item())
    print("PASS: Initial outputs are equal")


def get_model_metrics(result):
    return next(row["metrics"] for row in result["table"]
                if row["name"] == result["model_version"])


def get_unseen_auc(result):
    for row in (result.get("unseen") or {}).get("table", []):
        if row["name"] == result["model_version"]:
            return row["metrics"]["roc_auc"]["value"]
    return None


def build_summary_row(name, conditions, outcome, within):
    # 전체 지표는 공통 공식 채점 결과에서만 가져온다.
    metrics = get_model_metrics(outcome["result"])
    overall_auc = metrics["roc_auc"]["value"]
    within_auc = within["within_person_auc"]
    return {
        "seed": conditions.seed,
        "model": name,
        "best_epoch": outcome["best_epoch"],
        "stop_epoch": outcome["history"][-1]["epoch"],
        "train_rows": len(outcome["train"]["targets"]),
        "validation_rows": len(outcome["validation"]["targets"]),
        "log_loss": metrics["log_loss"]["value"],
        "brier": metrics["brier"]["value"],
        "roc_auc": overall_auc,
        "roc_auc_se_row": metrics["roc_auc"]["se_row"],
        "roc_auc_se_group": metrics["roc_auc"]["se_group"],
        "accuracy": metrics["accuracy"]["value"],
        "unseen_roc_auc": get_unseen_auc(outcome["result"]),
        "within_person_roc_auc": within_auc,
        "within_person_valid_rows": within["valid_rows"],
        "within_person_excluded_rows": within["excluded_rows"],
        "reference_auc": REFERENCE_AUC,
        "difference_from_reference": None if overall_auc is None else overall_auc - REFERENCE_AUC,
        "difference_from_within_random": None if within_auc is None else within_auc - 0.5,
        "parameter_count": sum(p.numel() for p in outcome["model"].parameters()),
    }


def save_csv(path, rows):
    if rows:
        with path.open("w", newline="", encoding="utf-8-sig") as file:
            writer = csv.DictWriter(file, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)


def save_json(path, data):
    with path.open("w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2, allow_nan=False)


def plot_history(axes, row, name, history, best_epoch):
    epochs = [item["epoch"] for item in history]
    for ax, keys, title in (
        (axes[row, 0], ["train_loss", "weighted_train_loss", "val_loss"], "Loss"),
        (axes[row, 1], ["train_acc", "val_acc"], "Accuracy"),
    ):
        for key in keys:
            ax.plot(epochs, [item[key] for item in history], label=key)
        ax.axvline(best_epoch, linestyle=":", color="gray", label="Best validation loss epoch")
        ax.set(title=f"{name} | {title}", xlabel="Epoch", ylabel=title)
        ax.legend()
        ax.grid(alpha=0.2)


def format_value(value):
    return "N/A" if value is None else f"{value:.6f}"


def print_summary(rows):
    print("\n===== Final Model Comparison =====")
    print("Model | Best Epoch | Stop Epoch | Log Loss | Overall AUC | Within-person AUC | Unseen AUC")
    for row in rows:
        print(" | ".join([row["model"], str(row["best_epoch"]), str(row["stop_epoch"])]
                         + [format_value(row[k]) for k in ("log_loss", "roc_auc", "within_person_roc_auc", "unseen_roc_auc")]))
        for key, reference in (("roc_auc", REFERENCE_AUC), ("within_person_roc_auc", 0.5)):
            value = row[key]
            print(f"  {key} > {reference}: " + ("N/A" if value is None else f"{value > reference} (difference {value-reference:+.6f})"))
    print("Reference comparisons are descriptive, not significance tests.")
    old, new = rows[1], rows[2]
    print("\n===== TimeGapDifficultyLSTM - TimeGapLSTM =====")
    for key in ("log_loss", "roc_auc", "within_person_roc_auc", "unseen_roc_auc"):
        a, b = old[key], new[key]
        print(f"{key}: " + ("N/A" if a is None or b is None else f"{b-a:+.6f}"))


def main():
    args = parser("Compare three LSTM models under common training conditions.").parse_args()
    conditions = common_conditions.from_args(args)
    out = Path(conditions.dataset).parent / "comparison_results_difficulty" / f"seed-{conditions.seed}"
    out.mkdir(parents=True, exist_ok=True)
    print(common_conditions.describe(conditions))
    print("Device:", get_device())
    print("Overall reference AUC:", REFERENCE_AUC)
    print("Within-person reference AUC:", 0.5)
    saved_conditions = asdict(conditions)
    saved_conditions["dataset"] = Path(conditions.dataset).parent.name
    save_json(out / "conditions.json", saved_conditions)
    check_same_start(conditions)
    models = [
        ("SmallLSTM", f"small-lstm-difficulty-compare-seed-{conditions.seed}", build_small_lstm, make_model_inputs),
        ("TimeGapLSTM", f"timegap-lstm-difficulty-compare-seed-{conditions.seed}", build_timegap_lstm, make_model_inputs),
        ("TimeGapDifficultyLSTM", f"timegap-difficulty-lstm-seed-{conditions.seed}", build_timegap_difficulty_lstm, make_difficulty_model_inputs),
    ]
    fig, axes = plt.subplots(3, 2, figsize=(12, 11))
    summary_rows, threshold_results = [], []
    for row, (name, model_name, build, to_inputs) in enumerate(models):
        print(f"\n===== Training {name} =====")
        outcome = run(model_name, build, to_inputs, conditions)
        save_history(out, name, outcome)
        validation = outcome["validation"]
        groups = load_validation_groups(conditions, validation)
        within = calculate_within_person_auc(validation["targets"], outcome["probabilities"], groups)
        summary = build_summary_row(name, conditions, outcome, within)
        summary_rows.append(summary)
        print("Official overall ROC-AUC:", format_value(summary["roc_auc"]))
        print("Within-person ROC-AUC:", format_value(within["within_person_auc"]))
        print("Within-person evaluated rows:", within["valid_rows"])
        print("Within-person excluded rows:", within["excluded_rows"])
        for threshold in outcome["thresholds"]:
            threshold_results.append({
                "seed": conditions.seed, "model": name,
                "threshold": threshold["threshold"], "wrong_total": threshold["wrong_total"],
                "tn": threshold["wrong_caught"], "right_total": threshold["right_total"],
                "fn": threshold["right_flagged"],
            })
        save_json(out / f"{name}_additional_metrics.json", summary)
        save_csv(out / "model_comparison.csv", summary_rows)
        save_csv(out / "threshold_comparison.csv", threshold_results)
        plot_history(axes, row, name, outcome["history"], outcome["best_epoch"])
        print("Official score directory:", outcome["run_dir"])
        del outcome, validation, groups
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    fig.tight_layout()
    fig.savefig(out / "learning_curves.png", dpi=180)
    plt.close(fig)
    save_json(out / "model_comparison.json", {"seed": conditions.seed,
              "reference_auc": REFERENCE_AUC, "within_person_reference": 0.5, "models": summary_rows})
    print_summary(summary_rows)
    print("\n===== EXPERIMENT COMPLETED =====")
    print("Output directory:", out)
    print("Validation was used for both epoch selection and evaluation.")
    print("Independent Test evaluation was not performed.")


if __name__ == "__main__":
    main()
