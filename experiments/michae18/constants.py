from dataclasses import dataclass

from experiments.common.conditions import Conditions

# 세 모델이 같이 쓰는 조건은 experiments/common/conditions.py 의 값을 그대로 가져옴.
# 값을 바꿔 실험할 때는 여기를 고치지 않고 train 을 실행할 때 옵션으로 넘김(예: --wrong-weight 1)
COMMON = Conditions()

# 공통 사용 상수
SEED = COMMON.seed

# input_check.py 에서 사용하는 상수
DATASET_PATH = COMMON.dataset
TRACK = COMMON.track
SEQUENCE_LENGTH = COMMON.length

# 자주 변경될 값이라 dataclass로 상수 모듈 생성
@dataclass(frozen=True)
class Modelconfig:
    embedding_num : int = 16
    hidden_num : int = 16
    dropout : float = COMMON.dropout

# train.py 는 아래 값과 Modelconfig.dropout 을 쓰지 않고 실행 옵션(기본값은 공통 코드의 값)을 씀.
# test_model.py 가 부르는 train_model 만 아래 값을 씀
@dataclass(frozen=True)
class Trainconfig:
    lr : float = COMMON.lr
    weight_decay : float = COMMON.weight_decay
    max_epoch: int = COMMON.max_epochs
    patience : int = COMMON.patience
    prediction_threshold : float = 0.7
    wrong_weight : float = COMMON.wrong_weight
