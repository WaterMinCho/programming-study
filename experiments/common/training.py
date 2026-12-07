"""세 모델이 같이 쓰는 장치 고르기, 난수 시드, 학습 루프."""
import copy
import random

import numpy as np
import torch
from torch import nn


def get_device():
    if torch.cuda.is_available():
        return torch.device("cuda")
    if torch.backends.mps.is_available():
        return torch.device("mps")
    return torch.device("cpu")


def set_seed(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    if torch.backends.mps.is_available():
        torch.mps.manual_seed(seed)


def accuracy(logits, targets):
    return ((logits >= 0) == targets.bool()).float().mean().item()


def fit(model, inputs, targets, val_inputs, val_targets, conditions, log=print):
    """전체 배치로 학습함(1 epoch 이 optimizer 1 step). 학습 손실에는 오답 가중치를 주고 검증 손실에는 주지 않음.
    검증 손실이 patience epoch 동안 낮아지지 않으면 멈추고, 가장 낮았던 epoch 의 가중치를 모델에 되돌림.
    epoch 별 기록과 최적 epoch 을 돌려줌."""
    weights = torch.where(targets == 0, conditions.wrong_weight, 1.0)
    train_criterion = nn.BCEWithLogitsLoss(weight=weights)
    criterion = nn.BCEWithLogitsLoss()
    optimizer = torch.optim.Adam(model.parameters(), lr=conditions.lr, weight_decay=conditions.weight_decay)
    best_loss, best_epoch, best_state, history = float("inf"), 0, None, []
    for epoch in range(1, conditions.max_epochs + 1):
        model.train()
        optimizer.zero_grad()
        train_criterion(model(inputs), targets).backward()
        optimizer.step()

        model.eval()
        with torch.no_grad():
            logits, val_logits = model(inputs), model(val_inputs)
            val_loss = criterion(val_logits, val_targets).item()
            history.append({"epoch": epoch, "train_loss": criterion(logits, targets).item(),
                            "weighted_train_loss": train_criterion(logits, targets).item(),
                            "train_acc": accuracy(logits, targets), "val_loss": val_loss,
                            "val_acc": accuracy(val_logits, val_targets)})
        if val_loss < best_loss:
            best_loss, best_epoch, best_state = val_loss, epoch, copy.deepcopy(model.state_dict())
        if epoch == 1 or epoch % 50 == 0:
            log("epoch %3d | train_loss %.4f | val_loss %.4f" % (epoch, history[-1]["train_loss"], val_loss))
        if epoch - best_epoch >= conditions.patience:
            break
    if best_state is None:
        raise ValueError("검증 손실이 한 번도 계산되지 않았습니다.")
    model.load_state_dict(best_state)
    return history, best_epoch
