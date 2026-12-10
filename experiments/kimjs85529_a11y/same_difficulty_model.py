import torch
import torch.nn as nn

from experiments.common.input_signal import same_difficulty_ratio
from experiments.michae18.model import SmallLSTM

from .model import TimeGapLSTM, make_model_inputs

def to_inputs(raw, device):
    """기존 모델 입력에 같은 난이도의 과거 정답 비율을 추가한다."""

    inputs = make_model_inputs(raw, device)

    ratio = same_difficulty_ratio(raw)

    ratio = torch.as_tensor(
        ratio,
        dtype=torch.float32,
        device=device,
    ).reshape(-1, 1)

    batch_size = inputs["query_question"].shape[0]

    if ratio.shape != (batch_size, 1):
        raise ValueError(
            "같은 난이도 정답 비율의 입력 크기가 올바르지 않습니다."
        )

    if not torch.isfinite(ratio).all().item():
        raise ValueError(
            "같은 난이도 정답 비율에 유효하지 않은 값이 있습니다."
        )

    if ((ratio < 0) | (ratio > 1)).any().item():
        raise ValueError(
            "같은 난이도 정답 비율은 0~1 범위여야 합니다."
        )

    inputs["same_difficulty_ratio"] = ratio

    return inputs

class SmallSameDifficultyLSTM(SmallLSTM):

    def __init__(self, num_questions, num_concepts):

        super().__init__(
            num_questions,
            num_concepts,
        )

        self.fc = nn.Linear(
            self.fc.in_features + 1,
            1,
        )

    def forward(self, inputs):

        history_state = self.encode_history(inputs)

        query_emb = self.embedding(
            inputs["query_question"]
        )

        query_vector = torch.cat(
            [
                query_emb,
                inputs["query_concepts"],
            ],
            dim=-1,
        )

        combined = torch.cat(
            [
                history_state,
                query_vector,
                inputs["same_difficulty_ratio"],
            ],
            dim=-1,
        )

        combined = self.dropout(combined)

        return self.fc(combined).squeeze(-1)

class TimeGapSameDifficultyLSTM(TimeGapLSTM):

    def __init__(self, num_questions, num_concepts):

        super().__init__(
            num_questions,
            num_concepts,
        )

        self.fc = nn.Linear(
            self.fc.in_features + 1,
            1,
        )

    def forward(self, inputs):

        history_state = self.encode_history(inputs)

        query_emb = self.embedding(
            inputs["query_question"]
        )

        query_vector = torch.cat(
            [
                query_emb,
                inputs["query_concepts"],
            ],
            dim=-1,
        )

        combined = torch.cat(
            [
                history_state,
                query_vector,
                inputs["time_features"],
                inputs["same_difficulty_ratio"],
            ],
            dim=-1,
        )

        combined = self.dropout(combined)

        return self.fc(combined).squeeze(-1)

def copy_same_difficulty_weights(
    original_model,
    extended_model,
):
    """기존 가중치를 복사하고 추가 입력 가중치를 0으로 설정한다."""

    if (
        extended_model.fc.in_features
        != original_model.fc.in_features + 1
    ):
        raise ValueError(
            "두 모델의 FC 입력 크기가 일치하지 않습니다."
        )

    with torch.no_grad():

        extended_model.embedding.load_state_dict(
            original_model.embedding.state_dict()
        )

        extended_model.lstm.load_state_dict(
            original_model.lstm.state_dict()
        )

        extended_model.fc.weight[:, :-1].copy_(
            original_model.fc.weight
        )

        extended_model.fc.weight[:, -1:].zero_()

        extended_model.fc.bias.copy_(
            original_model.fc.bias
        )

    return extended_model