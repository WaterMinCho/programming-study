import torch

from experiments.michae18.model import SmallLSTM
from experiments.michae18.residual_model import ResidualSmallLSTM
from experiments.michae18.early_model import EarlySmallLSTM


def test_recent_accuracy():
    model = ResidualSmallLSTM(num_questions=5, num_concepts=2, use_residual=True)

    inputs = {
        "results": torch.tensor([
            [1, 1, 0, 0, 0],  # 실제 4개, 최근 2개 [0, 0] → 1/4
            [0, 1, 1, 1, 0],  # 실제 4개, 최근 2개 [1, 1] → 3/4
            [1, 0, 0, 0, 0],  # 실제 1개, 최근 풀이 [1]   → 2/3
            [0, 0, 0, 0, 0],  # 빈 이력 → 기본값 0.5
        ], dtype=torch.float32),
        "lengths": torch.tensor([4, 4, 1, 0]),
    }

    actual = model.calculate_current_accuracy(inputs, window_size=2)
    expected = torch.tensor([1 / 4, 3 / 4, 2 / 3, 0.5])

    print("평활화된 최근 정답률:", actual.tolist())
    torch.testing.assert_close(actual, expected)
    print("최근 정답률 테스트 통과")

def test_residual_forward():
    model = ResidualSmallLSTM(num_questions=5, num_concepts=2, use_residual=True)
    model.eval()

    inputs = {
        "questions": torch.tensor([[1, 2, 3, 4], [0, 0, 0, 0]]),
        "concepts": torch.zeros(2, 4, 2),
        "results": torch.tensor([
            [1, 1, 0, 1],
            [0, 0, 0, 0],
        ], dtype=torch.float32),
        "lengths": torch.tensor([4, 0]),
        "query_question": torch.tensor([2, 3]),
        "query_concepts": torch.zeros(2, 2),
    }

    with torch.no_grad():
        # 이 테스트에서 생성한 모델의 FC 출력만 2.0으로 고정한다.
        model.fc.weight.zero_()
        model.fc.bias.fill_(2.0)

        # 빈 이력 전용 분기를 실제로 사용하는지도 확인한다.
        model.no_history_logit.fill_(0.4)

        actual_logits = model(inputs)

    expected_baseline = torch.stack([
        torch.logit(torch.tensor(2 / 3)),  # 이력 있음: (3 + 1) / (4 + 2)
        torch.tensor(0.4),                # 빈 이력: no_history_logit
    ])
    expected_logits = expected_baseline + 0.1 * 2.0

    torch.testing.assert_close(actual_logits, expected_logits)
    print("테스트 조건의 최종 정답 확률:", actual_logits.sigmoid().tolist())
    print("Residual forward 테스트 통과")

    
def test_early_fusion():
    model = EarlySmallLSTM(num_questions=5, num_concepts=2, use_early_fusion=True)
    model.eval()

    inputs = {
        "questions": torch.tensor([[1, 2, 3, 4], [1, 2, 0, 0], [0, 0, 0, 0]]),
        "concepts": torch.zeros(3, 4, 2),
        "results": torch.tensor([
            [1, 0, 1, 1],
            [0, 1, 0, 0],
            [0, 0, 0, 0],
        ], dtype=torch.float32),
        "lengths": torch.tensor([4, 2, 0]),
        "query_question": torch.tensor([2, 3, 1]),
        "query_concepts": torch.zeros(3, 2),
    }

    expected = torch.tensor([
        [0.5, 1.0, 0.5, 2 / 3],
        [0.5, 0.0, 0.0, 0.0],
        [0.0, 0.0, 0.0, 0.0],
    ])

    with torch.no_grad():
        actual = model.calculate_accuracy_before_each_step(inputs)
        logits = model(inputs)

    torch.testing.assert_close(actual.squeeze(-1), expected)
    assert logits.shape == (3,)
    assert torch.isfinite(logits).all()
    print("Early Fusion 시점별 정답률 및 forward 테스트 통과")


# 여기부터는 함수 밖이므로 맨 왼쪽에서 시작
if __name__ == "__main__":
    test_recent_accuracy()
    test_residual_forward()
    test_early_fusion()