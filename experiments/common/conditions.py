"""세 모델이 같이 쓰는 학습 조건과 명령줄 옵션.

값을 바꿔 실험할 때는 이 파일을 고치지 않고 실행할 때 옵션으로 넘김(예: --wrong-weight 1 --seed 43).
"""
from dataclasses import dataclass, fields
from pathlib import Path

# 저장소 폴더 옆의 study-data 에 풀어 둔 12월 3일 묶음을 기본 자료로 씀
DEFAULT_DATASET = Path(__file__).resolve().parents[2].parent / "study-data" / "common-input-f8-ai-20261203" / "recorded"


@dataclass(frozen=True)
class Conditions:
    dataset: str = str(DEFAULT_DATASET)
    track: str = "ai"
    # 이 과정의 행만 학습하고 채점함. all 이면 과정을 거르지 않음
    course: str = "intro"
    seed: int = 42
    # 모델에 넣는 과거 풀이 이력의 최대 길이
    length: int = 32
    lr: float = 1e-3
    weight_decay: float = 1e-3
    # 학습 손실에서 오답 행에 주는 가중치. 정답 행은 1 이고 검증 손실에는 가중치를 주지 않음
    wrong_weight: float = 3.0
    # 검증 손실이 이 epoch 수만큼 낮아지지 않으면 멈춤
    patience: int = 50
    max_epochs: int = 500
    dropout: float = 0.2
    # 학습 구간에서 문제 번호를 <UNK> 로 가리는 문항의 비율. 1 이면 모두 가리고 0 이면 가리지 않음
    hide_rate: float = 0.3


def add_arguments(parser):
    """조건마다 같은 이름의 옵션을 만듦. 밑줄은 하이픈으로 바꿈(wrong_weight 는 --wrong-weight)."""
    defaults = Conditions()
    for field in fields(Conditions):
        parser.add_argument("--" + field.name.replace("_", "-"), type=field.type, default=getattr(defaults, field.name))


def from_args(args):
    return Conditions(**{field.name: getattr(args, field.name) for field in fields(Conditions)})


def describe(conditions):
    """조건을 한 줄로 적음. 자료 폴더는 계정 이름이 든 전체 경로 대신 묶음 폴더 이름만 적음."""
    values = {field.name: getattr(conditions, field.name) for field in fields(Conditions)}
    values["dataset"] = Path(conditions.dataset).parent.name
    return ", ".join("%s=%s" % item for item in values.items())
