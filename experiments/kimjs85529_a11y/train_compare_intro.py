import copy
import csv
import json
from pathlib import Path

import matplotlib.pyplot as plt
import torch
from sklearn.metrics import roc_auc_score
from torch import nn

from learning_server.input_example import batch, load
from experiments.michae18.model import SmallLSTM
from .inspect_gaps import get_device, set_seed
from .model import HISTORY_LENGTH, SEED, TimeGapLSTM, copy_baseline_weights, make_model_inputs


ROOT = Path(__file__).resolve().parents[2].parent / "study-data" / "common-input-f8-ai-addition-20261130"
DATA = ROOT / "recorded"
OLD = ROOT / "comparison_results"
OUT = ROOT / "comparison_results_intro_weight3_patience50"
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
    targets = torch.as_tensor(data["targets"], device=device, dtype=torch.float32)[mask]
    expected = {"train": 2076, "validation": 115}[split]
    if targets.shape != (expected,):
        raise ValueError(f"{split}: 필터 후 타깃 크기 {targets.shape}, 기대 건수 {expected}")
    print(f"{split}: {len(ids)} -> intro {len(targets)}")
    return inputs, targets, vocab


def accuracy(logits, targets):
    return ((logits >= 0) == targets.bool()).float().mean().item()


@torch.no_grad()
def auc(model, inputs, targets):
    model.eval()
    probabilities = model(inputs).sigmoid().cpu().numpy()
    return roc_auc_score(targets.cpu().numpy(), probabilities)


def train(name, model, x, train_targets, vx, vy):
    sample_weights = torch.where(train_targets == 0, 3.0, 1.0)
    train_criterion = nn.BCEWithLogitsLoss(weight=sample_weights)
    criterion = nn.BCEWithLogitsLoss()
    optimizer = torch.optim.Adam(model.parameters(), lr=LR, weight_decay=WEIGHT_DECAY)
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
                epoch=epoch, train_loss=criterion(logits, train_targets).item(),
                weighted_train_loss=train_criterion(logits, train_targets).item(),
                train_acc=accuracy(logits, train_targets), val_loss=val_loss,
                val_acc=accuracy(val_logits, vy),
            ))
        if val_loss < best_loss:
            best_loss, best_epoch = val_loss, epoch
            best_state = copy.deepcopy(model.state_dict())
        if epoch == 1 or epoch % 25 == 0:
            print(f"{name} epoch={epoch} val_loss={val_loss:.6f}", flush=True)
        if epoch - best_epoch >= PATIENCE:
            break
    if best_state is None:
        raise ValueError("유효한 검증 손실이 없습니다.")
    model.load_state_dict(best_state)
    torch.save(best_state, OUT / f"{name}_best.pt")
    with (OUT / f"{name}_history.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=history[0].keys())
        writer.writeheader()
        writer.writerows(history)
    return history, best_epoch


def main():
    device = get_device()
    x, y, vocab = load_intro("train", device)
    vx, vy, val_vocab = load_intro("validation", device)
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
        torch.testing.assert_close(small(x), timegap(x), atol=1e-6, rtol=1e-6)

    fig, axes = plt.subplots(2, 2, figsize=(12, 7))
    for row, (name, model, old_epoch) in enumerate([
        ("SmallLSTM", small, 54), ("TimeGapLSTM", timegap, 53)
    ]):
        # 기존 121건 실험의 최적 가중치를 같은 개론 115건에서 재평가
        old_model = copy.deepcopy(model)
        checkpoint = OLD / f"{name}_best.pt"
        old_model.load_state_dict(torch.load(checkpoint, map_location=device, weights_only=True))
        old_auc = auc(old_model, vx, vy)
        del old_model

        set_seed(SEED)
        history, best_epoch = train(name, model, x, y, vx, vy)
        new_auc = auc(model, vx, vy)
        print(f"\n{name} | 종료 epoch {history[-1]['epoch']}")
        print(f"최적 epoch: {old_epoch} -> {best_epoch} (차이 {best_epoch-old_epoch:+d})")
        print(f"개론 115건 ROC-AUC: {old_auc:.6f} -> {new_auc:.6f} (차이 {new_auc-old_auc:+.6f})")

        epochs = [r["epoch"] for r in history]
        for ax, keys, title in [
            (axes[row, 0], ["train_loss", "weighted_train_loss", "val_loss"], "Loss"),
            (axes[row, 1], ["train_acc", "val_acc"], "Accuracy"),
        ]:
            for key in keys:
                ax.plot(epochs, [r[key] for r in history], label=key)
            ax.axvline(best_epoch, linestyle=":", color="gray", label="best val loss epoch")
            ax.set(title=f"{name} | {title}", xlabel="Epoch", ylabel=title)
            ax.legend()
    fig.tight_layout()
    fig.savefig(OUT / "learning_curves.png", dpi=180)
    plt.close(fig)
    print("결과 폴더:", OUT)


if __name__ == "__main__":
    main()
