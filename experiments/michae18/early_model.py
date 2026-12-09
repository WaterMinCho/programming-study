import torch
import torch.nn as nn
from torch.nn.utils.rnn import pack_padded_sequence
from experiments.michae18.constants import(Modelconfig)

EPS = 1e-4
class EarlySmallLSTM(nn.Module):
    # 기존 인자 할당 방법과 Modelconfig 전달 방식 호환성 보완 
    def __init__(self,num_questions,num_concepts,
                 embedding_num = Modelconfig.embedding_num,
                 hidden_num = Modelconfig.hidden_num,
                 *,
                 config: Modelconfig | None = None,
                 use_residual: bool = False,
                 use_early_fusion: bool = False
                 ):
        super().__init__()

        # config 미전달 시 Modelconfig 생성
        if config is None:
            config = Modelconfig(
                embedding_num = embedding_num,
                hidden_num = hidden_num
            )
        
        embedding_num = config.embedding_num
        hidden_num = config.hidden_num
        dropout = config.dropout

        # 문제 번호를 컴퓨터를 위해 번역한다 nn.Embedding 사용
        self.embedding = nn.Embedding(num_questions, embedding_num,padding_idx=0)
        # 과거 기록을 읽는 기억 장치(문제 푼 순서를 따라가며 학습 상태를 계산), 학습 가능한 내부 벡터 생성한다.
        self.use_early_fusion = use_early_fusion
        input_size = embedding_num + num_concepts + 1 + int(use_early_fusion)
        self.lstm = nn.LSTM(input_size, hidden_num,batch_first=True)
        # dropout 값 변경하며 확인 필요
        self. dropout = nn.Dropout(p = dropout)
        # 점수 계산(분류기 생성한다.)
        self.fc = nn.Linear(hidden_num + embedding_num + num_concepts,1)

        self.use_residual = use_residual
        if self.use_residual:
            nn.init.zeros_(self.fc.weight)
            nn.init.zeros_(self.fc.bias)
            self.no_history_logit = nn.Parameter(torch.zeros(()))

    # 최근 최대 32개 풀이의 정답률을 계산한다. 풀이 기록이 없으면 0.5를 반환한다
    def calculate_current_accuracy(self, inputs, window_size=32, default=0.5):
        # 과거 정오답 기록 가져오기 (B, T) 
        results = inputs['results']
        # 과거 풀이 길이 가져오기 (B,)
        lengths = inputs['lengths']

        # 전체 Sequence 길이 가져오기
        seq_length = results.size(1)

        # 각 열의 위치 번호. T가 5라면 [0,1,2,3,4] 생성. (1, T)
        positions = torch.arange(
            seq_length, device=results.device
        ).unsqueeze(0)

        # 최근 window_size 개의 시작 위치
        start = (lengths - window_size).clamp(min=0)

        # 시작 위치 이상, 길이 미만인 위치만 True로 마스크 생성 (B, T)
        mask = (
            (positions >= start.unsqueeze(1)) & (positions < lengths.unsqueeze(1))
        )

        # mask 되지 않은 곳은 0으로 변경 후 정답 개수 세기
        correct_count = results.masked_fill(~mask, 0).sum(dim=1)
        # mask 내 문제 개수 세기
        valid_count = mask.sum(dim=1)
        # 정답률 계산 , valid_count가 0인 경우는 1로 처리하여 0으로 나누는 오류 방지
        accuracy = correct_count / valid_count.clamp(min=1)

        # 풀이 기록 없는 학생에게는 기본 값 적용
        return torch.where(
            valid_count > 0,
            accuracy,
            torch.full_like(accuracy, default),
        )

    # 학생 기록 읽기(과거 기록을 숫자로 변경)
    def calculate_accuracy_before_each_step(self, inputs, default=0.5):
        results = inputs["results"]
        positions = torch.arange(results.size(1), device=results.device).unsqueeze(0)
        correct_before = results.cumsum(dim=1) - results
        accuracy = correct_before / positions.clamp(min=1)
        accuracy = torch.where(positions == 0, default, accuracy)
        valid = positions < inputs["lengths"].unsqueeze(1)
        return accuracy.masked_fill(~valid, 0.0).unsqueeze(-1)

    def encode_history(self, inputs):
        # 이전 문제 번호
        questions = inputs["questions"]
        # 이전 문제 개념
        concepts = inputs["concepts"]
        # 이전 문제 정오답
        results = inputs["results"]
        #무제를 푼 개수
        lengths = inputs["lengths"]

        # 과거 풀이를 컴퓨터가 이해 가능하도록 번호를 벡터(숫자 묶음으로)로 변경
        question_emb = self.embedding(questions)

        # 번호와 개념, 정오답을 history_input으로 정의
        features = [question_emb, concepts, results.unsqueeze(-1)]
        if self.use_early_fusion:
            features.append(self.calculate_accuracy_before_each_step(inputs))
        history_input = torch.cat(features, dim=-1)

        # 과거 풀이 없는 경우
        batch_size = questions.size(0)

        # 과거 학습 상태 정의,과거 기록 없는 학생 처리 방법
        history_state = history_input.new_zeros(
            batch_size, self.lstm.hidden_size
        ) # new_zeros: history_input의 구조와 device에 맞게 0행렬 생성
        
        # 실제 과거 풀이가 있는 사람만 lstm 실행한다.
        has_history = lengths > 0
        if has_history.any().item():
            # pack_padded_sequence: padding을 제외한 값들만 가져옴
            packed = pack_padded_sequence(
                history_input[has_history],
                lengths[has_history].cpu(),
                batch_first=True,
                enforce_sorted=False
            )
            _, (h_n, _) = self.lstm(packed)
            # output , (h_n : hidden state(상태 요약), c_n : cell state(내부 벡터(기억)))
            history_state[has_history] = h_n[-1] # 마지막 풀이 이후의 h_n 가져오기
        return history_state

    # 과거 학습 상태 + 현재 문제로 확률 예측
    def forward(self, inputs):
        # 과거 학습 상태 가져오기
        history_state = self.encode_history(inputs)

        # 예측할 문제 가져와 embedding 한다
        query_emb = self.embedding(
            inputs["query_question"]
        )

        # 임베딩한 예측할 문제와 개념을 query_vector로 정의
        query_vector = torch.cat(
            [query_emb, inputs["query_concepts"]],
            dim=-1
        )
        # 과거 상태 + 예측할 문제
        combined = torch.cat(
            [history_state, query_vector],
            dim=-1
        )

        # dropout 추가하기(입력 값으로 combined 사용)
        # 과적합을 막기 위한 수단
        dropout = self.dropout(combined)
        
        #  logits 값으로 전달
        logits = self.fc(dropout).squeeze(-1)

        if self.use_residual:
            # 학생별 최근 정답률. 함수 기본값인 최근 32개, 빈 기록은 0.5를 사용한다.
            recent_accuracy = self.calculate_current_accuracy(inputs)

            # 정답률을 FC 출력과 같은 logit 단위로 바꾼다.
            recent_logits = torch.logit(recent_accuracy, eps=EPS)
            baseline_logits = torch.where(inputs["lengths"] > 0, recent_logits, self.no_history_logit)

            # FC 출력이 이번 문제에 대한 보정값 역할을 한다.
            logits = baseline_logits + logits

        return logits
        # # sigmoid로 출력
        # probabilities = torch.sigmoid(logits)

        # return probabilities