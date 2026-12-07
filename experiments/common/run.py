"""모델 하나를 공통 조건으로 학습하고 검증 구간을 채점하는 순서.

모델을 만드는 함수와 입력을 바꾸는 함수는 각자 폴더의 학습 스크립트가 넘김. 이 파일은 모델 종류를 알지 못함.
"""
import argparse

import torch

from learning_server.score import render

from experiments.common import conditions as common_conditions
from experiments.common.data import load_split
from experiments.common.scoring import predict, render_thresholds, score, threshold_rows
from experiments.common.training import fit, get_device, set_seed


def parser(description):
    """공통 조건 옵션이 들어 있는 명령줄 해석기를 돌려줌. 폴더마다 필요한 옵션은 여기에 더함."""
    result = argparse.ArgumentParser(description=description)
    common_conditions.add_arguments(result)
    return result


def run(name, build, to_inputs, conditions, log=print):
    """build(vocabulary, conditions) 는 모델을 만들고, to_inputs(raw, device) 는 공통 입력 배열을 그 모델의 입력으로 바꿈.
    시드를 넣고 모델을 만든 뒤 같은 시드를 다시 넣고 학습함. 모델을 만들 때 쓴 난수가 학습 중 dropout 에 영향을 주지 않게 하려는 순서임."""
    device = get_device()
    train, validation = load_split(conditions, "train"), load_split(conditions, "validation")
    if train["vocabulary"] != validation["vocabulary"]:
        raise ValueError("학습 구간과 검증 구간의 번호표가 다릅니다.")
    log("조건: %s" % common_conditions.describe(conditions))
    log("모델 %s, 장치 %s, 학습 %d행, 검증 %d행" % (name, device, len(train["targets"]), len(validation["targets"])))

    set_seed(conditions.seed)
    model = build(train["vocabulary"], conditions).to(device)
    inputs, val_inputs = to_inputs(train["inputs"], device), to_inputs(validation["inputs"], device)
    targets = torch.as_tensor(train["targets"], dtype=torch.float32, device=device)
    val_targets = torch.as_tensor(validation["targets"], dtype=torch.float32, device=device)
    set_seed(conditions.seed)
    history, best_epoch = fit(model, inputs, targets, val_inputs, val_targets, conditions, log=log)
    log("최적 epoch %d (종료 epoch %d), 검증 손실 %.6f" % (
        best_epoch, history[-1]["epoch"], history[best_epoch - 1]["val_loss"]))

    probabilities = predict(model, val_inputs)
    result, run_dir = score(conditions, name, validation["event_ids"], probabilities)
    log(render(result))
    log("검증 결과 저장: %s" % run_dir)
    thresholds = threshold_rows(probabilities, validation["targets"])
    log(render_thresholds(thresholds))
    return {"model": model, "device": device, "history": history, "best_epoch": best_epoch,
            "probabilities": probabilities, "train": train, "validation": validation,
            "inputs": inputs, "val_inputs": val_inputs, "result": result, "run_dir": run_dir, "thresholds": thresholds}
