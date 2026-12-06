import argparse
import copy
from pathlib import Path

import torch
from torch import nn

from experiments.wamangdoo.model import SmallTransformer
from experiments.wamangdoo.run import get_device, set_seed, to_model_inputs
from learning_server.input_example import batch, load
from learning_server.score import render, score_validation


def prepare_tensors(rows, vocabulary, length, device):
    """공통 batch() 변환과 device 이동을 에포크 시작 전 1회만 수행."""
    if not rows:
        raise ValueError("데이터(rows)가 비어 있습니다.")

    example = batch(rows, vocabulary, length=length)
    inputs = to_model_inputs(example["inputs"])
    inputs = {key: value.to(device) for key, value in inputs.items()}
    targets = torch.as_tensor(example["targets"], dtype=torch.float32, device=device)
    return inputs, targets


def train_one_epoch(model, rows, vocabulary, loss_fn, optimizer, device, batch_size=4, length=32):
    if not rows:
        raise ValueError("학습 데이터(rows)가 비어 있습니다.")

    inputs, targets = prepare_tensors(rows, vocabulary, length, device)
    return train_one_epoch_tensors(model, inputs, targets, loss_fn, optimizer, batch_size=batch_size)


def train_one_epoch_tensors(model, inputs, targets, loss_fn, optimizer, batch_size=0, wrong_weight=1.0):
    """batch_size <= 0이면 전체 배치(1 epoch = 1 optimizer step)로 학습."""
    total_count = int(targets.size(0))
    if total_count == 0:
        raise ValueError("학습 데이터가 비어 있습니다.")

    step_size = total_count if batch_size <= 0 else batch_size
    model.train()
    total_loss = 0.0

    for start in range(0, total_count, step_size):
        end = min(start + step_size, total_count)
        batch_inputs = {key: value[start:end] for key, value in inputs.items()}
        batch_targets = targets[start:end]

        optimizer.zero_grad()
        logits = model(batch_inputs)
        if wrong_weight != 1.0:
            batch_weights = torch.where(batch_targets == 0, wrong_weight, 1.0)
            loss = nn.functional.binary_cross_entropy_with_logits(
                logits, batch_targets, weight=batch_weights
            )
        else:
            loss = loss_fn(logits, batch_targets)
        loss.backward()
        optimizer.step()

        total_loss += float(loss.item()) * (end - start)

    return total_loss / total_count


def evaluate_one_epoch(model, rows, vocabulary, loss_fn, device, batch_size=4, length=32):
    if not rows:
        raise ValueError("평가 데이터(rows)가 비어 있습니다.")

    inputs, targets = prepare_tensors(rows, vocabulary, length, device)
    loss, _ = evaluate_one_epoch_tensors(model, inputs, targets, loss_fn, batch_size=batch_size)
    return loss


def evaluate_one_epoch_tensors(model, inputs, targets, loss_fn, batch_size=0):
    """평가 모드(Dropout 끄기, no_grad)에서 손실과 정확도를 계산."""
    total_count = int(targets.size(0))
    if total_count == 0:
        raise ValueError("평가 데이터가 비어 있습니다.")

    step_size = total_count if batch_size <= 0 else batch_size
    model.eval()
    total_loss = 0.0
    total_correct = 0

    with torch.no_grad():
        for start in range(0, total_count, step_size):
            end = min(start + step_size, total_count)
            batch_inputs = {key: value[start:end] for key, value in inputs.items()}
            batch_targets = targets[start:end]

            logits = model(batch_inputs)
            loss = loss_fn(logits, batch_targets)
            total_loss += float(loss.item()) * (end - start)

            preds = (torch.sigmoid(logits) >= 0.5).float()
            total_correct += int((preds == batch_targets).sum().item())

    return total_loss / total_count, total_correct / total_count


def predict_probabilities(model, rows, vocabulary, device, batch_size=4, length=32):
    if not rows:
        raise ValueError("예측 데이터(rows)가 비어 있습니다.")

    inputs, targets = prepare_tensors(rows, vocabulary, length, device)
    total_count = int(targets.size(0))
    step_size = total_count if batch_size <= 0 else batch_size
    model.eval()
    all_probabilities = []

    with torch.no_grad():
        for start in range(0, total_count, step_size):
            end = min(start + step_size, total_count)
            batch_inputs = {key: value[start:end] for key, value in inputs.items()}
            logits = model(batch_inputs)
            all_probabilities.append(torch.sigmoid(logits).cpu())

    return torch.cat(all_probabilities, dim=0)


def save_model(path, model, num_questions, num_concepts, dropout=0.1):
    checkpoint = {
        "model_state_dict": model.state_dict(),
        "num_questions": num_questions,
        "num_concepts": num_concepts,
        "dropout": dropout,
    }
    torch.save(checkpoint, path)


def load_model(path, device=None):
    if device is None:
        device = torch.device("cpu")

    checkpoint = torch.load(path, map_location=device, weights_only=True)
    model = SmallTransformer(
        num_questions=checkpoint["num_questions"],
        num_concepts=checkpoint["num_concepts"],
        dropout=checkpoint.get("dropout", 0.1),
    ).to(device)
    model.load_state_dict(checkpoint["model_state_dict"])
    model.eval()
    return model


def parse_args():
    base_dir = Path(__file__).resolve().parents[3]
    parser = argparse.ArgumentParser(description="SmallTransformer 학습·검증 및 공통 채점(score_validation)")
    parser.add_argument(
        "--dataset",
        default=str(base_dir / "study-data" / "common-input-f8-ai-addition-20261130" / "recorded"),
    )
    parser.add_argument("--track", choices=("python", "ai"), default="ai")
    parser.add_argument("--epochs", type=int, default=500)
    parser.add_argument(
        "--batch-size",
        type=int,
        default=0,
        help="0이면 전체 배치(1 epoch = 1 step, michae18 LSTM과 동일 스텝 기준)",
    )
    parser.add_argument("--length", type=int, default=32)
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--weight-decay", type=float, default=1e-3)
    parser.add_argument("--patience", type=int, default=50)
    parser.add_argument("--wrong-weight", type=float, default=3.0)
    parser.add_argument("--course", default="intro", help="특정 과정만 필터링 (전체 사용 시 all)")
    parser.add_argument("--dropout", type=float, default=0.1)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--model-name", default="small-transformer")
    parser.add_argument("--skip-overfit-check", action="store_true")
    return parser.parse_args()


def main():
    args = parse_args()
    set_seed(args.seed)
    device = get_device()

    base_dir = Path(__file__).resolve().parents[3]
    dataset_path = Path(args.dataset)
    train_rows, vocabulary = load(str(dataset_path), args.track, "train")
    val_rows, _ = load(str(dataset_path), args.track, "validation")

    # AI 개론만 (course="all"이면 전체 과정 사용)
    score_course = None
    if args.course != "all":
        filtered_train = [row for row in train_rows if row.get("course") == args.course]
        filtered_val = [row for row in val_rows if row.get("course") == args.course]
        if filtered_train and filtered_val:
            train_rows = filtered_train
            val_rows = filtered_val
            score_course = args.course

    num_questions = len(vocabulary["questions"])
    num_concepts = len(vocabulary["concepts"])
    loss_fn = nn.BCEWithLogitsLoss()

    # 1) 소량(최대 32건) 과적합 확인 (학습 종료 후 평가 모드로 재측정)
    if not args.skip_overfit_check:
        small_rows = train_rows[:32]
        small_inputs, small_targets = prepare_tensors(small_rows, vocabulary, args.length, device)
        check_model = SmallTransformer(
            num_questions=num_questions, num_concepts=num_concepts, dropout=args.dropout
        ).to(device)
        check_optimizer = torch.optim.Adam(check_model.parameters(), lr=3e-3)

        first_loss = None
        last_loss = None
        for epoch in range(1, 201):
            loss = train_one_epoch_tensors(
                check_model, small_inputs, small_targets, loss_fn, check_optimizer, batch_size=4
            )
            if epoch == 1:
                first_loss = loss
            last_loss = loss

        eval_check_loss, eval_check_acc = evaluate_one_epoch_tensors(
            check_model, small_inputs, small_targets, loss_fn, batch_size=0
        )
        print(
            f"[1] 소량({len(small_rows)}건) 과적합 확인: "
            f"epoch 1 손실 {first_loss:.6f} -> epoch 200 학습 손실 {last_loss:.6f}"
        )
        print(f"    학습 종료 후 평가 모드(eval) 손실: {eval_check_loss:.6f} (acc={eval_check_acc:.4f})")

    # 2) 전체 학습·검증 루프 (michae18과 동일하게 전체 배치 1 epoch = 1 step 기본 + Early Stopping)
    set_seed(args.seed)
    train_inputs, train_targets = prepare_tensors(train_rows, vocabulary, args.length, device)
    val_inputs, val_targets = prepare_tensors(val_rows, vocabulary, args.length, device)

    model = SmallTransformer(
        num_questions=num_questions, num_concepts=num_concepts, dropout=args.dropout
    ).to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=args.lr, weight_decay=args.weight_decay)

    best_val_loss = float("inf")
    best_epoch = 0
    best_state = None
    no_improve = 0
    history = []

    step_mode = "full-batch (1 epoch = 1 step)" if args.batch_size <= 0 else f"batch_size={args.batch_size}"
    course_label = score_course if score_course is not None else "all"
    print(
        f"\n[2] 학습·검증 시작 (track={args.track}, course={course_label}, device={device}, {step_mode}, "
        f"train={len(train_rows)}건, validation={len(val_rows)}건, "
        f"lr={args.lr}, weight_decay={args.weight_decay}, wrong_weight={args.wrong_weight}, "
        f"dropout={args.dropout}, patience={args.patience})"
    )

    for epoch in range(1, args.epochs + 1):
        w_tr_loss = train_one_epoch_tensors(
            model,
            train_inputs,
            train_targets,
            loss_fn,
            optimizer,
            batch_size=args.batch_size,
            wrong_weight=args.wrong_weight,
        )
        train_loss, train_acc = evaluate_one_epoch_tensors(model, train_inputs, train_targets, loss_fn, batch_size=0)
        val_loss, val_acc = evaluate_one_epoch_tensors(model, val_inputs, val_targets, loss_fn, batch_size=0)
        history.append((epoch, train_loss, train_acc, val_loss, val_acc, w_tr_loss))

        if val_loss < best_val_loss:
            best_val_loss = val_loss
            best_epoch = epoch
            best_state = copy.deepcopy(model.state_dict())
            no_improve = 0
        else:
            no_improve += 1

        if no_improve >= args.patience:
            print(f"  early stopping at epoch {epoch} (best_epoch={best_epoch}, best_val_loss={best_val_loss:.6f})")
            break

    if best_state is not None:
        model.load_state_dict(best_state)

    for ep, tr_l, tr_a, va_l, va_a, w_tr_l in history:
        if ep in (1, best_epoch, history[-1][0]) or ep % 50 == 0:
            print(
                f"  epoch {ep:3d} | w_train_loss: {w_tr_l:.6f} | "
                f"train_loss: {tr_l:.6f} (acc={tr_a:.4f}) | val_loss: {va_l:.6f} (acc={va_a:.4f})"
            )

    # 3) 저장·불러오기 확인 (같은 CPU·평가 모드에서 최대 오차 <= 1e-6 확인)
    cpu_device = torch.device("cpu")
    model_cpu = model.to(cpu_device)
    before_probs = predict_probabilities(
        model_cpu, val_rows, vocabulary, cpu_device, batch_size=args.batch_size, length=args.length
    )

    checkpoint_path = base_dir / "temp_small_transformer.pt"
    save_model(checkpoint_path, model_cpu, num_questions, num_concepts, dropout=args.dropout)
    loaded_model = load_model(checkpoint_path, device=cpu_device)
    after_probs = predict_probabilities(
        loaded_model, val_rows, vocabulary, cpu_device, batch_size=args.batch_size, length=args.length
    )
    checkpoint_path.unlink()

    max_diff = float((before_probs - after_probs).abs().max().item())
    preview_before = [round(float(p), 6) for p in before_probs[:5]]
    preview_after = [round(float(p), 6) for p in after_probs[:5]]
    print("\n[3] 저장·불러오기 확인 (CPU, eval 모드)")
    print(f"  저장 전 예측 확률 (앞 {len(preview_before)}건 / 전체 {len(before_probs)}건): {preview_before}")
    print(f"  불러온 뒤 예측 확률 (앞 {len(preview_after)}건 / 전체 {len(after_probs)}건): {preview_after}")
    print(f"  최대 절대 차이: {max_diff:.8f} (기준 <= 0.000001)")

    # 4) 공통 검증 채점 (예측 CSV, 채점 JSON 자동 저장 및 기준선 비교표 출력)
    val_event_ids = [row["event_id"] for row in val_rows]
    val_probabilities = [float(p) for p in after_probs]
    result, run_dir = score_validation(
        dataset_path=dataset_path,
        track=args.track,
        event_ids=val_event_ids,
        probabilities=val_probabilities,
        model_name=args.model_name,
        course=score_course,
    )
    print("\n[4] 공통 검증 채점 결과")
    print(render(result))
    print(f"검증 결과 저장: {run_dir}")


if __name__ == "__main__":
    main()
