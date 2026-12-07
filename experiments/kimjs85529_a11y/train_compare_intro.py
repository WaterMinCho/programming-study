import csv
from pathlib import Path

import matplotlib.pyplot as plt
import torch

from experiments.common import conditions as common_conditions
from experiments.common.data import load_split
from experiments.common.run import parser, run
from experiments.common.training import get_device, set_seed
from experiments.michae18.constants import Modelconfig
from experiments.michae18.model import SmallLSTM
from .model import TimeGapLSTM, copy_baseline_weights, make_model_inputs


# 공통 실행 순서(experiments/common/run.py)가 부르는 함수: 모델 만들기와 입력 바꾸기
def build_small_lstm(vocabulary, conditions):
    return SmallLSTM(
        len(vocabulary["questions"]),
        len(vocabulary["concepts"]),
        config=Modelconfig(dropout=conditions.dropout)
    )


def build_timegap_lstm(vocabulary, conditions):
    # 비교 시작 시 두 모델의 공통 가중치를 동일하게 설정
    baseline = SmallLSTM(len(vocabulary["questions"]), len(vocabulary["concepts"]))
    model = TimeGapLSTM(len(vocabulary["questions"]), len(vocabulary["concepts"]))
    copy_baseline_weights(baseline, model)
    model.dropout.p = conditions.dropout
    return model


def to_inputs(raw, device):
    # SmallLSTM 은 시간 특성을 읽지 않으므로 두 모델에 같은 입력을 넘김
    return make_model_inputs(raw, device)


def check_same_start(conditions):
    """학습 전에는 두 모델이 같은 예측을 내는지 확인함. 시간 특성의 초기 가중치가 0 이라 같아야 함."""
    device = get_device()
    validation = load_split(conditions, "validation")
    vocabulary = validation["vocabulary"]
    inputs = to_inputs(validation["inputs"], device)

    set_seed(conditions.seed)
    small = SmallLSTM(len(vocabulary["questions"]), len(vocabulary["concepts"])).to(device)
    timegap = TimeGapLSTM(len(vocabulary["questions"]), len(vocabulary["concepts"])).to(device)
    copy_baseline_weights(small, timegap)

    small.eval()
    timegap.eval()

    with torch.no_grad():
        torch.testing.assert_close(
            small(inputs),
            timegap(inputs),
            atol=1e-6,
            rtol=1e-6
        )


def roc_auc(result):
    # 공통 채점 결과에서 해당 모델의 ROC-AUC를 가져옴
    row = next(
        row
        for row in result["table"]
        if row["name"] == result["model_version"]
    )
    return row["metrics"]["roc_auc"]["value"]


def save_history(out, name, outcome):
    torch.save(outcome["model"].state_dict(), out / f"{name}_best.pt")

    with (out / f"{name}_history.csv").open(
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as f:
        writer = csv.DictWriter(
            f,
            fieldnames=outcome["history"][0].keys()
        )

        writer.writeheader()
        writer.writerows(outcome["history"])


def main():
    # 공통 조건은 옵션으로 바꿈. 예: python -m experiments.kimjs85529_a11y.train_compare_intro --seed 43
    args = parser("SmallLSTM 과 TimeGapLSTM 을 공통 조건으로 학습하고 검증 구간을 채점합니다.").parse_args()
    conditions = common_conditions.from_args(args)

    # 시드를 바꿔 돌려도 앞 결과를 덮어쓰지 않게 시드마다 폴더를 나눔
    out = Path(conditions.dataset).parent / "comparison_results_common" / f"seed-{conditions.seed}"
    out.mkdir(parents=True, exist_ok=True)

    check_same_start(conditions)

    fig, axes = plt.subplots(2, 2, figsize=(12, 7))
    outcomes = {}

    for row, (name, model_name, build) in enumerate([
        ("SmallLSTM", "small-lstm-retrained-intro", build_small_lstm),
        ("TimeGapLSTM", "timegap-lstm-retrained-intro", build_timegap_lstm)
    ]):
        # 자료 읽기, 학습, 공통 채점, 기준 확률별 오답 건수 출력까지 공통 순서로 함
        outcome = run(model_name, build, to_inputs, conditions)
        outcomes[name] = outcome
        save_history(out, name, outcome)

        history, best_epoch = outcome["history"], outcome["best_epoch"]
        print(f"\n{name} | 최적 epoch {best_epoch} | 종료 epoch {history[-1]['epoch']}")

        epochs = [r["epoch"] for r in history]

        for ax, keys, title in [
            (
                axes[row, 0],
                ["train_loss", "weighted_train_loss", "val_loss"],
                "Loss"
            ),
            (
                axes[row, 1],
                ["train_acc", "val_acc"],
                "Accuracy"
            ),
        ]:
            for key in keys:
                ax.plot(
                    epochs,
                    [r[key] for r in history],
                    label=key
                )

            ax.axvline(
                best_epoch,
                linestyle=":",
                color="gray",
                label="best val loss epoch"
            )

            ax.set(
                title=f"{name} | {title}",
                xlabel="Epoch",
                ylabel=title
            )

            ax.legend()

    small_auc = roc_auc(outcomes["SmallLSTM"]["result"])
    timegap_auc = roc_auc(outcomes["TimeGapLSTM"]["result"])

    if small_auc is not None and timegap_auc is not None:
        print(
            f"\nValidation ROC-AUC: SmallLSTM {small_auc:.6f}, "
            f"TimeGapLSTM {timegap_auc:.6f} "
            f"(차이 {timegap_auc-small_auc:+.6f})"
        )
    else:
        print("\nValidation ROC-AUC 를 계산할 수 없어 두 모델을 비교하지 않았습니다.")

    fig.tight_layout()

    fig.savefig(
        out / "learning_curves.png",
        dpi=180
    )

    plt.close(fig)

    print("결과 폴더:", out)


if __name__ == "__main__":
    main()
