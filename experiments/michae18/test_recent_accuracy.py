import torch

from experiments.michae18.model import SmallLSTM
from experiments.michae18.early_model import EarlySmallLSTM


def test_recent_accuracy():
    model = SmallLSTM(num_questions=5, num_concepts=2)

    inputs = {
        "results": torch.tensor([
            [1, 1, 0, 0, 0],  # 실제 4개 → 최근 2개 [0, 0]
            [0, 1, 1, 1, 0],  # 실제 3개 → 최근 2개 [1, 1]
            [1, 0, 0, 0, 0],  # 실제 1개 → [1]
            [0, 0, 0, 0, 0],  # 실제 0개 → 기본값
        ], dtype=torch.float32),
        "lengths": torch.tensor([4, 4, 1, 0]),
    }

    actual = model.calculate_current_accuracy(inputs, window_size=2)
    expected = torch.tensor([0.0, 1.0, 1.0, 0.5])

    print("실제 정답률:", actual.tolist())
    print("기대 정답률:", expected.tolist())
    torch.testing.assert_close(actual, expected)
    print("최근 정답률 테스트 통과")

def test_residual_forward():
    model = SmallLSTM(num_questions=5, num_concepts=2, use_residual=True)
    model.eval()

    inputs = {
        "questions": torch.tensor([[1, 2, 3, 4], [0, 0, 0, 0]]),
        "concepts": torch.zeros(2, 4, 2),
        "results": torch.tensor([[1, 1, 0, 1], [0, 0, 0, 0]], dtype=torch.float32),
        "lengths": torch.tensor([4, 0]),
        "query_question": torch.tensor([2, 3]),
        "query_concepts": torch.zeros(2, 2),
    }

    with torch.no_grad():
        probabilities = torch.sigmoid(model(inputs))

    # 첫 학생은 4개 중 3개 정답, 두 번째 학생은 풀이 기록 없음
    expected = torch.tensor([0.75, 0.5])
    print("학습 전 예측 확률:", probabilities.tolist())
    torch.testing.assert_close(probabilities, expected)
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
    # test_recent_accuracy()
    # test_residual_forward()
    test_early_fusion()