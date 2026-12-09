import torch
import torch.nn as nn

from .model import TimeGapLSTM, make_model_inputs


def build_difficulty_features(raw_inputs, device):
    """
    현재 문제의 난이도를 두 개의 특성으로 변환한다.

    난이도 1: [0.0, 1.0]
    난이도 2: [0.5, 1.0]
    난이도 3: [1.0, 1.0]
    미확인:   [0.0, 0.0]
    """

    device = torch.device(device)

    difficulty = torch.as_tensor(
        raw_inputs["query_difficulty"],
        dtype=torch.float32,
        device=device,
    )

    known = torch.as_tensor(
        raw_inputs["query_difficulty_known"],
        dtype=torch.bool,
        device=device,
    )

    # 입력 형상 확인
    if difficulty.ndim != 1 or known.ndim != 1:
        raise ValueError(
            "난이도 입력은 (batch_size,) 형태여야 합니다."
        )

    if difficulty.shape != known.shape:
        raise ValueError(
            "난이도와 확인 여부의 크기가 다릅니다."
        )

    # 확인된 난이도는 1, 2, 3만 허용
    valid = (
        (difficulty == 1)
        | (difficulty == 2)
        | (difficulty == 3)
    )

    if (known & ~valid).any().item():
        raise ValueError(
            "확인된 난이도는 1, 2, 3이어야 합니다."
        )

    # 난이도 미확인 값은 0이어야 함
    if ((~known) & (difficulty != 0)).any().item():
        raise ValueError(
            "미확인 난이도는 0이어야 합니다."
        )

    # 난이도 1~3을 0~1 범위로 정규화
    normalized = torch.where(
        known,
        (difficulty - 1.0) / 2.0,
        torch.zeros_like(difficulty),
    )

    # 난이도 값과 확인 여부를 결합
    return torch.stack(
        [
            normalized,
            known.float(),
        ],
        dim=1,
    )


def make_difficulty_model_inputs(raw_inputs, device):
    """
    기존 TimeGapLSTM 입력에 난이도 특성을 추가한다.
    """

    # 기존 모델의 입력 변환을 그대로 사용
    inputs = make_model_inputs(
        raw_inputs,
        device,
    )

    # 새로운 난이도 특성 생성
    difficulty_features = build_difficulty_features(
        raw_inputs,
        device,
    )

    # 배치 크기 일치 여부 확인
    if (
        difficulty_features.shape[0]
        != inputs["query_question"].shape[0]
    ):
        raise ValueError(
            "난이도 특성과 문제 입력의 배치 크기가 다릅니다."
        )

    inputs["difficulty_features"] = difficulty_features

    return inputs


class TimeGapDifficultyLSTM(TimeGapLSTM):

    def __init__(
        self,
        num_questions,
        num_concepts,
        embeding_num=16,
        hidden_num=16,
    ):

        # 기존 TimeGapLSTM 구조 유지
        super().__init__(
            num_questions,
            num_concepts,
            embeding_num,
            hidden_num,
        )

        self.difficulty_feature_num = 2

        # 기존 최종 예측 계층에 난이도 특성 2개 추가
        self.fc = nn.Linear(
            self.fc.in_features
            + self.difficulty_feature_num,
            1,
        )

    def forward(self, inputs):

        # 기존 LSTM을 사용하여 과거 학습 상태 생성
        history_state = self.encode_history(inputs)

        # 현재 문제 임베딩
        query_emb = self.embedding(
            inputs["query_question"]
        )

        # 현재 문제 번호와 개념 결합
        query_vector = torch.cat(
            [
                query_emb,
                inputs["query_concepts"],
            ],
            dim=-1,
        )

        # 기존 풀이 간격 특성
        time_features = inputs["time_features"]

        # 새로운 난이도 특성
        difficulty_features = inputs["difficulty_features"]

        batch_size = query_vector.size(0)

        # 기존 시간 특성 검증
        if (
            not isinstance(time_features, torch.Tensor)
            or time_features.shape != (batch_size, 2)
        ):
            raise ValueError(
                "시간 특성은 (batch_size, 2) 형태여야 합니다."
            )

        if time_features.dtype != torch.float32:
            raise ValueError(
                "시간 특성은 torch.float32여야 합니다."
            )

        if time_features.device != query_vector.device:
            raise ValueError(
                "시간 특성과 모델 입력의 장치가 다릅니다."
            )

        # 새로운 난이도 특성 검증
        if (
            not isinstance(
                difficulty_features,
                torch.Tensor,
            )
            or difficulty_features.shape != (batch_size, 2)
        ):
            raise ValueError(
                "난이도 특성은 (batch_size, 2) 형태여야 합니다."
            )

        if difficulty_features.dtype != torch.float32:
            raise ValueError(
                "난이도 특성은 torch.float32여야 합니다."
            )

        if (
            difficulty_features.device
            != query_vector.device
        ):
            raise ValueError(
                "난이도 특성과 모델 입력의 장치가 다릅니다."
            )

        # 기존 입력에 난이도 특성을 추가하여 결합
        combined = torch.cat(
            [
                history_state,
                query_vector,
                time_features,
                difficulty_features,
            ],
            dim=-1,
        )

        # 기존 모델과 동일한 Dropout 적용
        combined = self.dropout(combined)

        # 정답 확률 계산 전 Logit 출력
        return self.fc(combined).squeeze(-1)


def copy_timegap_weights(
    timegap_model,
    difficulty_model,
):
    """
    기존 TimeGapLSTM의 가중치를 신규 모델에 복사한다.
    추가된 난이도 가중치는 0으로 초기화한다.
    """

    if not isinstance(timegap_model, TimeGapLSTM):
        raise TypeError(
            "TimeGapLSTM을 전달해야 합니다."
        )

    if not isinstance(
        difficulty_model,
        TimeGapDifficultyLSTM,
    ):
        raise TypeError(
            "TimeGapDifficultyLSTM을 전달해야 합니다."
        )

    if (
        difficulty_model.fc.in_features
        != timegap_model.fc.in_features + 2
    ):
        raise ValueError(
            "두 모델의 예측 계층 차원이 일치하지 않습니다."
        )

    with torch.no_grad():

        # 기존 문제 임베딩 가중치 복사
        difficulty_model.embedding.load_state_dict(
            timegap_model.embedding.state_dict()
        )

        # 기존 LSTM 가중치 복사
        difficulty_model.lstm.load_state_dict(
            timegap_model.lstm.state_dict()
        )

        # 기존 예측 계층 가중치 복사
        difficulty_model.fc.weight[:, :-2].copy_(
            timegap_model.fc.weight
        )

        # 신규 난이도 특성의 초기 가중치는 0
        difficulty_model.fc.weight[:, -2:].zero_()

        # 기존 Bias 복사
        difficulty_model.fc.bias.copy_(
            timegap_model.fc.bias
        )

    return difficulty_model