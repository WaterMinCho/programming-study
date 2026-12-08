from experiments.michae18.model import SmallLSTM
from experiments.michae18.input_check import data_to_tensor

from experiments.michae18.constants import SEED, Trainconfig, Modelconfig
from experiments.michae18.error_analysis import analyze_wrong_predictions, analyze_fp_case
from experiments.common import conditions as common_conditions
from experiments.common.run import parser, run
from experiments.common.training import fit, get_device, set_seed as common_set_seed
from pathlib import Path
import json
import numpy as np
import torch
import matplotlib.pyplot as plt


def set_seed():
    common_set_seed(SEED)
    return SEED


# 공통 실행 순서(experiments/common/run.py)가 부르는 함수 둘: 모델 만들기와 입력 바꾸기
def build(vocabulary, conditions):
    return SmallLSTM(
        len(vocabulary["questions"]),
        len(vocabulary["concepts"]),
        config=Modelconfig(dropout=conditions.dropout)
    )


def to_inputs(raw, device):
    inputs, _ = data_to_tensor({"inputs": raw, "targets": []})
    return {key: value.to(device) for key, value in inputs.items()}


# 과적합 방지를 위한 수단: early_stopping, weight_decay, dropout, embeding_num, hidden_num 수정
# SmallLSTM 학습 모델 생성. 학습 루프는 세 모델이 같이 쓰는 experiments/common/training.py 의 fit 을 부름
def train_model(
    train_inputs,
    train_targets,
    val_inputs,
    val_targets,
    num_questions: int,
    num_concepts: int,
    device: torch.device,
    config: Trainconfig,
    model_config: Modelconfig
):
    train_inputs = {key: value.to(device) for key, value in train_inputs.items()}
    train_targets = train_targets.to(device)
    val_inputs = {key: value.to(device) for key, value in val_inputs.items()}
    val_targets = val_targets.to(device)

    if (train_targets == 1).sum().item() == 0 or (train_targets == 0).sum().item() == 0:
        raise ValueError("Train 데이터에 두 클래스가 모두 필요합니다.")

    model = SmallLSTM(num_questions, num_concepts, config = model_config).to(device)

    conditions = common_conditions.Conditions(
        lr=config.lr,
        weight_decay=config.weight_decay,
        max_epochs=config.max_epoch,
        patience=config.patience,
        wrong_weight=config.wrong_weight,
        dropout=model_config.dropout
    )
    history, best_epoch = fit(model, train_inputs, train_targets, val_inputs, val_targets, conditions)

    return model, history, history[best_epoch - 1]

# eval () 전후 비교 명령
def compare_train_eval(model, inputs, device):
    inputs = {
        key: value.to(device)
        for key, value in inputs.items()
    }

    # Train 모드
    model.train()

    with torch.no_grad():
        train_logits = model(inputs)

    # Eval 모드
    model.eval()

    with torch.no_grad():
        eval_logits = model(inputs)

    difference = (
        train_logits - eval_logits
    ).abs()

    print("=== Train vs Eval ===")
    print("Train:", train_logits[:5])
    print("Eval :", eval_logits[:5])
    print("Max difference:", difference.max().item())
    print("Mean difference:", difference.mean().item())
    print()

    return train_logits, eval_logits

def predict_probabilities(model, inputs, device):
    model.eval()

    inputs = {
        key: value.to(device)
        for key, value in inputs.items()
    }

    with torch.no_grad():
        logits = model(inputs)
        probabilities = torch.sigmoid(logits)
        
    return probabilities.cpu().numpy()

def make_plt(history):
    history_name = ['epoch', 'train_loss', 'weighted_train_loss', 'val_loss', 'train_acc', 'val_acc']
    key_name = {name: [record[name] for record in history] for name in history_name}

    plt.figure(figsize=(10,6))
    plt.subplot(1,2,1)
    plt.plot(key_name["epoch"],key_name["train_loss"],label="Train Loss")
    plt.plot(key_name["epoch"],key_name["weighted_train_loss"],label="Weighted Train Loss")
    plt.plot(key_name["epoch"],key_name["val_loss"],label="validation loss")
    plt.title("Train and Validation Loss")
    plt.xlabel("Epoch")
    plt.ylabel("Loss")
    plt.legend()

    plt.subplot(1,2,2)
    plt.plot(key_name["epoch"],key_name["train_acc"],label="Train acc")
    plt.plot(key_name["epoch"],key_name["val_acc"],label="validation acc")
    plt.title("Train and Validation acc")
    plt.xlabel("Epoch")
    plt.ylabel("accuracy")
    plt.legend()

    plt.tight_layout()
    plt.show()

def main():

    print("PyTorch:", torch.__version__)
    print("CUDA 사용 가능:", torch.cuda.is_available())
    print("PyTorch CUDA 버전:", torch.version.cuda)

    # 공통 조건은 옵션으로 바꿈. 예: python -m experiments.michae18.train --seed 43 --wrong-weight 1
    args = parser("SmallLSTM 을 공통 조건으로 학습하고 검증 구간을 채점합니다.").parse_args()
    conditions = common_conditions.from_args(args)
    train_config = Trainconfig()

    # 자료 읽기, 학습, 공통 채점, 기준 확률별 오답 건수 출력까지 공통 순서로 함
    outcome = run("small-lstm", build, to_inputs, conditions)

    model, history, device = outcome["model"], outcome["history"], outcome["device"]
    best_history = history[outcome["best_epoch"] - 1]
    train_inputs, val_inputs = outcome["inputs"], outcome["val_inputs"]
    train_targets = torch.as_tensor(outcome["train"]["targets"], dtype=torch.float32)
    val_targets = torch.as_tensor(outcome["validation"]["targets"], dtype=torch.float32)
    val_event_ids = outcome["validation"]["event_ids"]

    # 데이터 불균형 확인 코드
    for name, targets in [
    ("Train", train_targets),
    ("Validation", val_targets)
    ]:
        total = targets.numel()
        correct = (targets == 1).sum().item()
        wrong = (targets == 0).sum().item()

        print(f"\n=== {name} Distribution ===")
        print("전체:", total)
        print("정답:", correct)
        print("오답:", wrong)
        print(f"정답률: {correct / total:.4%}")
        print(f"오답률: {wrong / total:.4%}")

    # Train 데이터도 모두 정답으로 예측하는지 확인
    train_probabilities = predict_probabilities(
        model,
        train_inputs,
        device
    )

    train_predictions = (
        train_probabilities >= train_config.prediction_threshold
    ).astype(int)

    print("\n=== Train Prediction Analysis ===")
    print("전체:", len(train_predictions))
    print("정답 예측:", (train_predictions == 1).sum())
    print("오답 예측:", (train_predictions == 0).sum())
    print("최소 확률:", train_probabilities.min())
    print("최대 확률:", train_probabilities.max())
    print("평균 확률:", train_probabilities.mean())


    compare_train_eval(
        model,
        val_inputs,
        device
    )

    # Validation 확률은 공통 순서가 채점에 쓴 값을 그대로 씀
    probabilities = np.asarray(outcome["probabilities"])

    assert len(probabilities) == len(val_event_ids)
    assert len(probabilities) == len(val_targets)

    fp_indices = analyze_wrong_predictions(
    probabilities=probabilities,
    targets=val_targets,
    threshold=train_config.prediction_threshold
    )

    case_result = analyze_fp_case(
        fp_indices=fp_indices,
        probabilities=probabilities,
        inputs=val_inputs,
        event_ids=val_event_ids,
        threshold=train_config.prediction_threshold
    )

    print("\n=== FP Case Analysis ===")
    print(case_result)

    print('\n',model, history[-1])
    print(f"Best Epoch : {best_history['epoch']}")
    print(f"Best valid loss : {best_history['val_loss']}")

    print("예측 확률 shape:", probabilities.shape)
    print("예측 확률 상위 5개:", probabilities[:5])
    print("Validation 정답 개수:", len(val_targets))

    print("예측 확률 개수:", len(probabilities))
    print("event_id 개수:", len(val_event_ids))


    # 학습 이력 저장
    save_dir = Path(".local/seed-weight-comparison")
    save_dir.mkdir(parents=True, exist_ok=True)

    save_path = save_dir / (
        f"seed{conditions.seed}_"
        f"weight{conditions.wrong_weight}_history.json"
    )

    with open(save_path, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2)

    print("History 저장:", save_path)


    make_plt(history)

    return model, history, best_history

if __name__ == "__main__":
    main()