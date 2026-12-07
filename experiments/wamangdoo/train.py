import dataclasses
from pathlib import Path

import torch
from torch import nn

from experiments.common import conditions as common_conditions
from experiments.common.data import load_split
from experiments.common.run import parser, run
from experiments.common.scoring import predict
from experiments.wamangdoo.model import SmallTransformer
from experiments.wamangdoo.run import get_device, set_seed, to_model_inputs
from learning_server.input_example import batch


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


# 공통 실행 순서(experiments/common/run.py)가 부르는 함수 둘: 모델 만들기와 입력 바꾸기
def build(vocabulary, conditions):
    return SmallTransformer(
        num_questions=len(vocabulary["questions"]),
        num_concepts=len(vocabulary["concepts"]),
        dropout=conditions.dropout,
    )


def to_inputs(raw, device):
    return {key: value.to(device) for key, value in to_model_inputs(raw).items()}


def parse_args():
    """공통 조건 옵션(--dataset, --course, --seed, --wrong-weight, --patience, --dropout, --hide-rate 등)에 이 스크립트의 옵션을 더함."""
    result = parser("SmallTransformer 를 공통 조건으로 학습하고 검증 구간을 채점합니다.")
    result.add_argument("--model-name", default="small-transformer")
    result.add_argument("--skip-overfit-check", action="store_true")
    return result.parse_args()


def main():
    args = parse_args()
    conditions = common_conditions.from_args(args)
    base_dir = Path(__file__).resolve().parents[3]
    loss_fn = nn.BCEWithLogitsLoss()

    # 1) 소량(최대 32건) 과적합 확인 (학습 종료 후 평가 모드로 재측정)
    if not args.skip_overfit_check:
        set_seed(conditions.seed)
        device = get_device()
        # 이 확인은 전처럼 문제 번호를 가리지 않은 학습 구간의 앞 32건으로 함
        train = load_split(dataclasses.replace(conditions, hide_rate=0.0), "train")
        vocabulary = train["vocabulary"]
        small_inputs = {key: value[:32] for key, value in to_inputs(train["inputs"], device).items()}
        small_targets = torch.as_tensor(train["targets"][:32], dtype=torch.float32, device=device)
        check_model = build(vocabulary, conditions).to(device)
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
            f"[1] 소량({int(small_targets.size(0))}건) 과적합 확인: "
            f"epoch 1 손실 {first_loss:.6f} -> epoch 200 학습 손실 {last_loss:.6f}"
        )
        print(f"    학습 종료 후 평가 모드(eval) 손실: {eval_check_loss:.6f} (acc={eval_check_acc:.4f})")

    # 2) 전체 학습·검증과 공통 채점. 자료 읽기, 학습 루프, 채점은 세 모델이 같이 쓰는 experiments/common 의 순서를 따름
    print("\n[2] 학습·검증과 공통 채점")
    outcome = run(args.model_name, build, to_inputs, conditions)
    model, vocabulary = outcome["model"], outcome["train"]["vocabulary"]

    # 3) 저장·불러오기 확인 (같은 CPU·평가 모드에서 최대 오차 <= 1e-6 확인)
    cpu_device = torch.device("cpu")
    model_cpu = model.to(cpu_device)
    val_inputs_cpu = to_inputs(outcome["validation"]["inputs"], cpu_device)
    before_probs = torch.as_tensor(predict(model_cpu, val_inputs_cpu))

    num_questions, num_concepts = len(vocabulary["questions"]), len(vocabulary["concepts"])
    checkpoint_path = base_dir / "temp_small_transformer.pt"
    save_model(checkpoint_path, model_cpu, num_questions, num_concepts, dropout=conditions.dropout)
    loaded_model = load_model(checkpoint_path, device=cpu_device)
    after_probs = torch.as_tensor(predict(loaded_model, val_inputs_cpu))
    checkpoint_path.unlink()

    max_diff = float((before_probs - after_probs).abs().max().item())
    preview_before = [round(float(p), 6) for p in before_probs[:5]]
    preview_after = [round(float(p), 6) for p in after_probs[:5]]
    print("\n[3] 저장·불러오기 확인 (CPU, eval 모드)")
    print(f"  저장 전 예측 확률 (앞 {len(preview_before)}건 / 전체 {len(before_probs)}건): {preview_before}")
    print(f"  불러온 뒤 예측 확률 (앞 {len(preview_after)}건 / 전체 {len(after_probs)}건): {preview_after}")
    print(f"  최대 절대 차이: {max_diff:.8f} (기준 <= 0.000001)")


if __name__ == "__main__":
    main()
