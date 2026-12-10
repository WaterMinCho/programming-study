import torch
from torch import nn


def _same_concept_mask(concepts, mask, query_concepts):
    """0번(<PAD>)·1번(<UNK>) 칸을 제외한 등록 개념(2번 칸 이후)끼리 겹치는 유효 과거 자리 마스크 `[B, L]`을 반환함."""
    mask_float = mask.to(concepts.dtype)
    known_concepts = concepts[..., 2:]
    known_query = query_concepts[..., 2:]
    overlap_count = (known_concepts * known_query.unsqueeze(1)).sum(dim=-1)
    return ((overlap_count > 0).to(concepts.dtype)) * mask_float


def same_concept_rate(concepts, results, mask, query_concepts):
    """문제 번호 없이 최근 유효 이력 중 이번 문제와 등록 개념(2번 칸 이후)이 겹치는 풀이의 맞힌 비율을 계산함.

    0번(<PAD>)·1번(<UNK>) 칸은 서로 다른 미등록 개념이 겹칠 수 있어 제외하며,
    공통 맞힌 비율 기준선과 같은 스무딩 공식 `(맞힌 수 + 0.8) / (푼 수 + 1)`을 사용한다.
    반환 모양은 `[B, 1]`이다.
    """
    same_mask = _same_concept_mask(concepts, mask, query_concepts)

    same_attempts = same_mask.sum(dim=1)
    same_correct = (same_mask * results).sum(dim=1)
    rate = (same_correct + 0.8) / (same_attempts + 1.0)
    return rate.unsqueeze(-1)


def seen_concept(concepts, mask, query_concepts):
    """문제 번호 없이 최근 유효 이력에 이번 문제와 등록 개념(2번 칸 이후)이 겹치는 풀이가 있으면 0.6, 없으면 0.4를 반환함.

    0번(<PAD>)·1번(<UNK>) 칸은 제외하며, 반환 모양은 `[B, 1]`이다.
    """
    same_mask = _same_concept_mask(concepts, mask, query_concepts)
    seen = torch.where(
        same_mask.sum(dim=1) > 0,
        torch.full((concepts.size(0),), 0.6, device=concepts.device, dtype=concepts.dtype),
        torch.full((concepts.size(0),), 0.4, device=concepts.device, dtype=concepts.dtype),
    )
    return seen.unsqueeze(-1)


class SmallTransformer(nn.Module):

    def __init__(
        self,
        num_questions,
        num_concepts,
        embed_num = 16,
        hidden_num = 16,
        nhead = 4,          # 16의 약수 중에 골라야함
        num_layers = 2,
        max_len = 128,
        dropout = 0.2,
    ):
        super().__init__()
        self.hidden_num = hidden_num

        # 1) embed_num 차원 벡터로 변환
        # padding_idx=0: 빈 자리 0 벡터로 고정
        self.embedding = nn.Embedding(num_questions, embed_num, padding_idx=0)

        # 2) 과거 결합 벡터를 Transformer 차원으로 Linear
        self.input_proj = nn.Linear(embed_num + num_concepts + 1, hidden_num)

        # 3) 풀이 순서 정보 임베딩 (위치 정보)
        self.position_embedding = nn.Embedding(max_len, hidden_num)

        # 4) TransformerEncoder 층 구성
        # 전체 이력을 한 번에 요약한 뒤 이진 예측 점수 1개만 뽑으면 되기 때문에 Encoder만 썼다
        encoder_layer = nn.TransformerEncoderLayer(
            d_model = hidden_num,
            nhead = nhead,
            dim_feedforward = hidden_num * 2,   ## 기본 배율은 4배, 데이터가 작아서 파라미터가 많아지면 과적합 위험이 있어서 2배
            dropout = dropout,
            batch_first = True,
        )

        self.transformer = nn.TransformerEncoder(
            encoder_layer,
            num_layers = num_layers,
            enable_nested_tensor = False,   ## enable_nested_tensor=False: PyTorch 2.x에서 src_key_padding_mask를 쓸 때 경고나 미세 오차가 날 수 있어, 이를 꺼서 패딩 값을 바꿔도 예측값이 완전히 똑같이(0.0 오차) 나오게 보장합니다.
        )

        # 5) logit 계산 (기존 결합 벡터 + 같은 개념 맞힌 비율, 같은 개념 풀이 여부 2칸)
        self.fc = nn.Linear(hidden_num + embed_num + num_concepts + 2, 1)
        with torch.no_grad():
            self.fc.weight[:, -2:] = 0.0

    def encode_history(self, inputs):
        # 과거 풀이 기록을 읽어 빈 이력(lengths==0)과 빈 자리(패딩)를 제외한 요약 상태를 반환함
        questions = inputs["questions"]
        concepts = inputs["concepts"]
        results = inputs["results"]
        mask = inputs["mask"]

        # 과거 문제 번호 임베딩 후 개념, 정오답과 하나로 결합
        ## unsqueeze 옆으로 이어 붙일 수 있게.
        question_embedding = self.embedding(questions)
        history_input = torch.cat(
            [question_embedding, concepts, results.unsqueeze(-1)],
            dim=-1,
        )

        # 위치(순서) 인덱스 생성 후 투영된 과거 특성에 위치 임베딩을 더함
        positions = torch.arange(questions.size(1), device=questions.device).unsqueeze(0)
        history_embedding = self.input_proj(history_input) + self.position_embedding(positions)

        # 과거 풀이 기록이 없는 학생을 위해 기본 상태 벡터를 0으로 먼저 초기화함
        batch_size = questions.size(0)
        history_state = history_embedding.new_zeros(batch_size, self.hidden_num)

        # 실제 과거 풀이가 1개라도 있는 학생만 골라서 Transformer
        has_history = mask.any(dim=1)
        if has_history.any().item():
            valid_embedding = history_embedding[has_history]
            valid_mask = mask[has_history]

            # 공통 입력의 mask=True는 '실제 자리'이지만, PyTorch src_key_padding_mask=True는 '가릴 자리'이므로 ~valid_mask로 반전시킴
            padding_mask = ~valid_mask
            encoded = self.transformer(valid_embedding, src_key_padding_mask=padding_mask)

            ## 그냥 평균을 내면 뒤쪽 빈 칸 자리에서 나온 가짜 값들까지 평균에 섞입니다.
            ## 빈 칸(False=0)을 곱해 0으로 날린 뒤, 실제 푼 개수(mask_float.sum)로만 나누어 순수한 요약 벡터를 만듭니다.
            mask_float = valid_mask.unsqueeze(-1).to(encoded.dtype)
            history_state[has_history] = (encoded * mask_float).sum(dim=1) / mask_float.sum(dim=1)

        return history_state

    def forward(self, inputs):
        history_state = self.encode_history(inputs)

        # 이번에 풀 문제(Query) 정보 변환 (이번 정오답 targets는 데이터 누수 방지를 위해 절대 입력에 포함하지 않음)
        query_question = inputs["query_question"]
        query_concepts = inputs["query_concepts"]

        query_embedding = self.embedding(query_question)
        query_vector = torch.cat([query_embedding, query_concepts], dim=-1)

        # 문제 번호 없이 과거 개념·정오답 이력과 이번 문제 개념만으로 같은 개념 맞힌 비율·풀이 여부 계산
        concept_rate = same_concept_rate(
            inputs["concepts"], inputs["results"], inputs["mask"], query_concepts
        )
        concept_seen = seen_concept(inputs["concepts"], inputs["mask"], query_concepts)

        # logits 계산
        ## 추후 학습 시 nn.BCEWithLogitsLoss가 내부에서 시그모이드를 처리하므로 여기서는 logit 그대로 반환함.
        ## 모양 맞추기 squeeze
        combined = torch.cat([history_state, query_vector, concept_rate, concept_seen], dim=-1)
        logits = self.fc(combined).squeeze(-1)
        return logits
