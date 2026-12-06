import copy
import csv
import json
from pathlib import Path

import matplotlib.pyplot as plt
import torch
from torch import nn

from learning_server.input_example import batch, load
from learning_server.score import render, score_validation
from experiments.michae18.model import SmallLSTM
from .inspect_gaps import get_device, set_seed
from .model import HISTORY_LENGTH, SEED, TimeGapLSTM, copy_baseline_weights, make_model_inputs


ROOT = Path(__file__).resolve().parents[2].parent / "study-data" / "common-input-f8-ai-addition-20261130"
DATA = ROOT / "recorded"
OLD = ROOT / "comparison_results"
OUT = ROOT / "comparison_results_intro_weight3_patience50"
PREDICTION_DIR = ROOT / "model-predictions"

LR, WEIGHT_DECAY = 0.001, 0.001
MAX_EPOCHS, PATIENCE = 500, 50


def load_intro(split, device):
    rows, vocab = load(str(DATA), "ai", split)
    data = batch(rows, vocab, length=HISTORY_LENGTH)

    # course는 원본 JSONL에서 읽고, 배치 순서에 맞춰 event_id로 마스크를 만든다.
    with (DATA / "records" / f"ai-{split}.jsonl").open(encoding="utf-8-sig") as f:
        records = [json.loads(line) for line in f if line.strip()]

    courses = {r["event_id"]: r["course"] for r in records}
    ids = list(data["event_ids"])

    if len(courses) != len(records) or len(set(ids)) != len(ids) or set(ids) != set(courses):
        raise ValueError(f"{split}: 원본과 배치의 event_id가 일치하지 않습니다.")

    mask = torch.tensor([courses[i] == "intro" for i in ids], device=device)

    inputs = {k: v[mask] for k, v in make_model_inputs(data["inputs"], device).items()}

    targets = torch.as_tensor(
        data["targets"],
        device=device,
        dtype=torch.float32
    )[mask]

    # 공통 채점기에 전달할 개론 풀이 기록 ID
    event_ids = [i for i in ids if courses[i] == "intro"]

    expected = {"train": 2076, "validation": 115}[split]

    if targets.shape != (expected,):
        raise ValueError(
            f"{split}: 필터 후 타깃 크기 {targets.shape}, 기대 건수 {expected}"
        )

    print(f"{split}: {len(ids)} -> intro {len(targets)}")

    return inputs, targets, vocab, event_ids


def accuracy(logits, targets):
    return ((logits >= 0) == targets.bool()).float().mean().item()


@torch.no_grad()
def score_model_validation(
    model,
    inputs,
    targets,
    event_ids,
    model_name
):
    model.eval()

    probabilities = model(inputs).sigmoid().cpu().tolist()

    if not (
        len(probabilities) == len(event_ids) == len(targets)
    ):
        raise ValueError(
            "Validation 예측 확률, event_id, 정답 개수가 일치하지 않습니다."
        )

    # 공통 검증 채점기를 사용하여 개론 과정만 평가
    result, run_dir = score_validation(
        dataset_path=DATA,
        track="ai",
        event_ids=event_ids,
        probabilities=probabilities,
        model_name=model_name,
        output_root=PREDICTION_DIR,
        course="intro",
    )

    print(f"\n===== {model_name} 공식 Validation 채점 =====")
    print(render(result))
    print("검증 결과 저장:", run_dir)

    # 공통 채점 결과에서 해당 모델의 ROC-AUC를 가져온다.
    model_result = next(
        row
        for row in result["table"]
        if row["name"] == result["model_version"]
    )

    roc_auc = model_result["metrics"]["roc_auc"]["value"]

    if roc_auc is None:
        raise ValueError(
            f"{model_name}: ROC-AUC를 계산할 수 없습니다."
        )

    return roc_auc


def train(name, model, x, train_targets, vx, vy):
    sample_weights = torch.where(train_targets == 0, 3.0, 1.0)
    train_criterion = nn.BCEWithLogitsLoss(weight=sample_weights)
    criterion = nn.BCEWithLogitsLoss()

    optimizer = torch.optim.Adam(
        model.parameters(),
        lr=LR,
        weight_decay=WEIGHT_DECAY
    )

    best_loss, best_epoch, best_state = float("inf"), 0, None
    history = []

    for epoch in range(1, MAX_EPOCHS + 1):
        model.train()
        optimizer.zero_grad()

        train_criterion(model(x), train_targets).backward()

        optimizer.step()

        # 두 Train Loss를 같은 업데이트 후, 같은 예측값에서 비교한다.
        model.eval()

        with torch.no_grad():
            logits, val_logits = model(x), model(vx)

            val_loss = criterion(val_logits, vy).item()

            history.append(dict(
                epoch=epoch,
                train_loss=criterion(logits, train_targets).item(),
                weighted_train_loss=train_criterion(
                    logits, train_targets
                ).item(),
                train_acc=accuracy(logits, train_targets),
                val_loss=val_loss,
                val_acc=accuracy(val_logits, vy),
            ))

        if val_loss < best_loss:
            best_loss, best_epoch = val_loss, epoch
            best_state = copy.deepcopy(model.state_dict())

        if epoch == 1 or epoch % 25 == 0:
            print(
                f"{name} epoch={epoch} val_loss={val_loss:.6f}",
                flush=True
            )

        if epoch - best_epoch >= PATIENCE:
            break

    if best_state is None:
        raise ValueError("유효한 검증 손실이 없습니다.")

    model.load_state_dict(best_state)

    torch.save(
        best_state,
        OUT / f"{name}_best.pt"
    )

    with (OUT / f"{name}_history.csv").open(
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as f:
        writer = csv.DictWriter(
            f,
            fieldnames=history[0].keys()
        )

        writer.writeheader()
        writer.writerows(history)

    return history, best_epoch


def main():
    device = get_device()

    x, y, vocab, _ = load_intro("train", device)

    vx, vy, val_vocab, val_event_ids = load_intro(
        "validation",
        device
    )

    if vocab != val_vocab:
        raise ValueError("Train과 Validation의 vocabulary가 다릅니다.")

    OUT.mkdir(parents=True, exist_ok=True)

    dims = len(vocab["questions"]), len(vocab["concepts"])

    set_seed(SEED)

    small = SmallLSTM(*dims).to(device)
    timegap = TimeGapLSTM(*dims).to(device)

    copy_baseline_weights(small, timegap)

    small.eval()
    timegap.eval()

    with torch.no_grad():
        torch.testing.assert_close(
            small(x),
            timegap(x),
            atol=1e-6,
            rtol=1e-6
        )

    fig, axes = plt.subplots(2, 2, figsize=(12, 7))

    for row, (name, model, old_epoch) in enumerate([
        ("SmallLSTM", small, 54),
        ("TimeGapLSTM", timegap, 53)
    ]):

        model_name = (
            "small-lstm"
            if name == "SmallLSTM"
            else "timegap-lstm"
        )

        # 기존 121건 실험의 최적 가중치를 같은 개론 115건에서 재평가
        old_model = copy.deepcopy(model)

        checkpoint = OLD / f"{name}_best.pt"

        old_model.load_state_dict(
            torch.load(
                checkpoint,
                map_location=device,
                weights_only=True
            )
        )

        # 기존 모델의 개론 115건 공식 Validation 채점
        old_auc = score_model_validation(
            model=old_model,
            inputs=vx,
            targets=vy,
            event_ids=val_event_ids,
            model_name=f"{model_name}-original-intro",
        )

        del old_model

        set_seed(SEED)

        history, best_epoch = train(
            name,
            model,
            x,
            y,
            vx,
            vy
        )

        # 재학습 모델의 개론 115건 공식 Validation 채점
        new_auc = score_model_validation(
            model=model,
            inputs=vx,
            targets=vy,
            event_ids=val_event_ids,
            model_name=f"{model_name}-retrained-intro",
        )

        print(f"\n{name} | 종료 epoch {history[-1]['epoch']}")

        print(
            f"최적 epoch: {old_epoch} -> {best_epoch} "
            f"(차이 {best_epoch-old_epoch:+d})"
        )

        print(
            f"개론 115건 ROC-AUC: {old_auc:.6f} -> "
            f"{new_auc:.6f} "
            f"(차이 {new_auc-old_auc:+.6f})"
        )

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

    fig.tight_layout()

    fig.savefig(
        OUT / "learning_curves.png",
        dpi=180
    )

    plt.close(fig)

    print("결과 폴더:", OUT)
    print("공식 채점 결과 폴더:", PREDICTION_DIR)


if __name__ == "__main__":
    main()