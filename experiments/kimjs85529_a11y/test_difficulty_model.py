import tempfile
from pathlib import Path

import torch
import torch.nn as nn

from experiments.common.conditions import Conditions
from experiments.common.data import load_split
from experiments.common.training import set_seed
from experiments.michae18.model import SmallLSTM

from .model import (
    TimeGapLSTM,
    make_model_inputs,
    copy_baseline_weights,
)

from .difficulty_model import (
    TimeGapDifficultyLSTM,
    build_difficulty_features,
    make_difficulty_model_inputs,
    copy_timegap_weights,
)


DEVICE = torch.device("cpu")
SEED = 42

NUM_QUESTIONS = 10
NUM_CONCEPTS = 4


def make_test_inputs():
    """
    기능 검증에 사용할 인공 입력을 생성한다.

    첫 번째 행: 과거 풀이 2개
    두 번째 행: 과거 풀이 없음
    """

    return {
        "questions": torch.tensor(
            [
                [1, 2, 0],
                [0, 0, 0],
            ],
            dtype=torch.long,
            device=DEVICE,
        ),

        "concepts": torch.tensor(
            [
                [
                    [0, 0, 1, 0],
                    [0, 0, 0, 1],
                    [0, 0, 0, 0],
                ],
                [
                    [0, 0, 0, 0],
                    [0, 0, 0, 0],
                    [0, 0, 0, 0],
                ],
            ],
            dtype=torch.float32,
            device=DEVICE,
        ),

        "results": torch.tensor(
            [
                [1, 0, 0],
                [0, 0, 0],
            ],
            dtype=torch.float32,
            device=DEVICE,
        ),

        "lengths": torch.tensor(
            [2, 0],
            dtype=torch.long,
            device=DEVICE,
        ),

        "query_question": torch.tensor(
            [4, 5],
            dtype=torch.long,
            device=DEVICE,
        ),

        "query_concepts": torch.tensor(
            [
                [0, 0, 1, 0],
                [0, 0, 0, 1],
            ],
            dtype=torch.float32,
            device=DEVICE,
        ),

        "time_features": torch.tensor(
            [
                [0.6931472, 1.0],
                [0.0, 0.0],
            ],
            dtype=torch.float32,
            device=DEVICE,
        ),

        "difficulty_features": torch.tensor(
            [
                [0.0, 1.0],
                [1.0, 1.0],
            ],
            dtype=torch.float32,
            device=DEVICE,
        ),
    }


def clone_inputs(inputs):
    return {
        key: value.clone()
        for key, value in inputs.items()
    }


def make_models(
    num_questions=NUM_QUESTIONS,
    num_concepts=NUM_CONCEPTS,
):

    set_seed(SEED)

    baseline = SmallLSTM(
        num_questions,
        num_concepts,
    ).to(DEVICE)

    timegap = TimeGapLSTM(
        num_questions,
        num_concepts,
    ).to(DEVICE)

    difficulty = TimeGapDifficultyLSTM(
        num_questions,
        num_concepts,
    ).to(DEVICE)

    # 기본 모델의 공통 가중치를 복사한다.
    copy_baseline_weights(
        baseline,
        timegap,
    )

    # 기존 TimeGapLSTM 가중치를 신규 모델에 복사한다.
    copy_timegap_weights(
        timegap,
        difficulty,
    )

    return baseline, timegap, difficulty


def assert_value_error(function):

    try:
        function()

    except ValueError:
        return

    raise AssertionError(
        "ValueError was expected."
    )


def test_1_normalization():

    print("\n===== Test 1. Difficulty Normalization =====")

    raw = {
        "query_difficulty": [1, 2, 3],
        "query_difficulty_known": [
            True,
            True,
            True,
        ],
    }

    output = build_difficulty_features(
        raw,
        DEVICE,
    )

    expected = torch.tensor(
        [
            [0.0, 1.0],
            [0.5, 1.0],
            [1.0, 1.0],
        ],
        dtype=torch.float32,
        device=DEVICE,
    )

    torch.testing.assert_close(
        output,
        expected,
    )

    assert output.shape == (3, 2)

    assert output.dtype == torch.float32

    assert output.device == DEVICE

    print(output)

    print("PASS: Difficulty 1, 2, 3 normalized correctly")


def test_2_unknown_difficulty():

    print("\n===== Test 2. Unknown Difficulty =====")

    raw = {
        "query_difficulty": [1, 0],
        "query_difficulty_known": [
            True,
            False,
        ],
    }

    output = build_difficulty_features(
        raw,
        DEVICE,
    )

    expected = torch.tensor(
        [
            [0.0, 1.0],
            [0.0, 0.0],
        ],
        dtype=torch.float32,
        device=DEVICE,
    )

    torch.testing.assert_close(
        output,
        expected,
    )

    print(output)

    print("PASS: Difficulty 1 and unknown are distinct")


def test_3_invalid_inputs():

    print("\n===== Test 3. Invalid Inputs =====")

    invalid_cases = [

        # 범위를 벗어난 난이도
        {
            "query_difficulty": [4],
            "query_difficulty_known": [True],
        },

        # 확인된 난이도가 0인 경우
        {
            "query_difficulty": [0],
            "query_difficulty_known": [True],
        },

        # 미확인인데 난이도가 존재하는 경우
        {
            "query_difficulty": [2],
            "query_difficulty_known": [False],
        },

        # 음수 난이도
        {
            "query_difficulty": [-1],
            "query_difficulty_known": [True],
        },

        # Shape 불일치
        {
            "query_difficulty": [1, 2],
            "query_difficulty_known": [True],
        },

        # 2차원 입력
        {
            "query_difficulty": [[1, 2]],
            "query_difficulty_known": [[True, True]],
        },

        # NaN 입력
        {
            "query_difficulty": [float("nan")],
            "query_difficulty_known": [True],
        },

        # 무한대 입력
        {
            "query_difficulty": [float("inf")],
            "query_difficulty_known": [True],
        },
    ]

    for raw in invalid_cases:

        assert_value_error(
            lambda: build_difficulty_features(
                raw,
                DEVICE,
            )
        )

    print(
        "PASS: Invalid cases rejected:",
        len(invalid_cases),
    )


def test_4_initial_output():

    print("\n===== Test 4. Initial Output Equality =====")

    baseline, timegap, difficulty = make_models()

    inputs = make_test_inputs()

    baseline.eval()
    timegap.eval()
    difficulty.eval()

    with torch.no_grad():

        baseline_output = baseline(inputs)

        timegap_output = timegap(inputs)

        difficulty_output = difficulty(inputs)

    torch.testing.assert_close(
        baseline_output,
        timegap_output,
        atol=1e-6,
        rtol=1e-6,
    )

    torch.testing.assert_close(
        timegap_output,
        difficulty_output,
        atol=1e-6,
        rtol=1e-6,
    )

    assert torch.count_nonzero(
        difficulty.fc.weight[:, -2:]
    ).item() == 0

    timegap_params = sum(
        p.numel()
        for p in timegap.parameters()
    )

    difficulty_params = sum(
        p.numel()
        for p in difficulty.parameters()
    )

    assert difficulty_params - timegap_params == 2

    assert difficulty.dropout.p == timegap.dropout.p

    print(
        "Baseline vs TimeGap max difference:",
        (
            baseline_output - timegap_output
        ).abs().max().item(),
    )

    print(
        "TimeGap vs Difficulty max difference:",
        (
            timegap_output - difficulty_output
        ).abs().max().item(),
    )

    print(
        "Added parameters:",
        difficulty_params - timegap_params,
    )

    print("Dropout:", difficulty.dropout.p)

    print("PASS: Initial outputs and parameters verified")


def test_5_difficulty_effect():

    print("\n===== Test 5. Difficulty Effect on Logit =====")

    _, _, model = make_models()

    model.eval()

    inputs = make_test_inputs()

    easy = clone_inputs(inputs)
    medium = clone_inputs(inputs)
    hard = clone_inputs(inputs)

    # 기존 입력은 유지하고 난이도 값만 변경한다.
    easy["difficulty_features"][:, 0] = 0.0
    medium["difficulty_features"][:, 0] = 0.5
    hard["difficulty_features"][:, 0] = 1.0

    with torch.no_grad():

        # 정규화 난이도의 가중치를 1로 설정
        model.fc.weight[:, -2] = 1.0

        # 난이도 확인 여부의 영향은 제거
        model.fc.weight[:, -1] = 0.0

        easy_output = model(easy)

        medium_output = model(medium)

        hard_output = model(hard)

    torch.testing.assert_close(
        medium_output - easy_output,
        torch.full_like(easy_output, 0.5),
        atol=1e-6,
        rtol=1e-6,
    )

    torch.testing.assert_close(
        hard_output - easy_output,
        torch.ones_like(easy_output),
        atol=1e-6,
        rtol=1e-6,
    )

    print(
        "Medium - Easy:",
        medium_output - easy_output,
    )

    print(
        "Hard - Easy:",
        hard_output - easy_output,
    )

    print("PASS: Difficulty changes model logits")


def test_6_known_effect():

    print("\n===== Test 6. Difficulty Known Effect =====")

    _, _, model = make_models()

    model.eval()

    inputs = make_test_inputs()

    known = clone_inputs(inputs)

    unknown = clone_inputs(inputs)

    # 정규화 난이도는 동일하게 유지한다.
    known["difficulty_features"][:, 0] = 0.0
    unknown["difficulty_features"][:, 0] = 0.0

    # 확인 여부만 다르게 설정한다.
    known["difficulty_features"][:, 1] = 1.0
    unknown["difficulty_features"][:, 1] = 0.0

    with torch.no_grad():

        model.fc.weight[:, -2] = 0.0

        model.fc.weight[:, -1] = 1.0

        known_output = model(known)

        unknown_output = model(unknown)

    difference = known_output - unknown_output

    torch.testing.assert_close(
        difference,
        torch.ones_like(difference),
        atol=1e-6,
        rtol=1e-6,
    )

    print("Known - Unknown:", difference)

    print("PASS: Difficulty known flag affects logits")


def test_7_unk_question():

    print("\n===== Test 7. UNK Question Difficulty =====")

    _, _, model = make_models()

    model.eval()

    inputs = make_test_inputs()

    # 모든 현재 문제 번호를 UNK로 변경한다.
    inputs["query_question"].fill_(1)

    easy = clone_inputs(inputs)

    hard = clone_inputs(inputs)

    easy["difficulty_features"][:, 0] = 0.0

    hard["difficulty_features"][:, 0] = 1.0

    with torch.no_grad():

        model.fc.weight[:, -2] = 1.0

        model.fc.weight[:, -1] = 0.0

        easy_output = model(easy)

        hard_output = model(hard)

    difference = hard_output - easy_output

    torch.testing.assert_close(
        difference,
        torch.ones_like(difference),
        atol=1e-6,
        rtol=1e-6,
    )

    print(
        "Query question IDs:",
        inputs["query_question"],
    )

    print("Hard - Easy:", difference)

    print("PASS: Difficulty works with UNK question IDs")


def test_8_backward_and_update():

    print("\n===== Test 8. Backward and Weight Update =====")

    _, _, model = make_models()

    # 이 검증에서는 Dropout을 비활성화한다.
    # 실제 학습에서는 기존 Dropout 설정을 유지한다.
    model.train()

    original_dropout = model.dropout.p

    model.dropout.p = 0.0

    inputs = make_test_inputs()

    targets = torch.zeros(
        2,
        dtype=torch.float32,
        device=DEVICE,
    )

    optimizer = torch.optim.SGD(
        model.parameters(),
        lr=0.1,
    )

    criterion = nn.BCEWithLogitsLoss()

    before = model.fc.weight[:, -2:].detach().clone()

    optimizer.zero_grad()

    logits = model(inputs)

    loss = criterion(
        logits,
        targets,
    )

    loss.backward()

    gradients = model.fc.weight.grad[:, -2:]

    assert torch.isfinite(
        gradients
    ).all().item()

    assert (
        gradients.abs() > 0
    ).all().item()

    optimizer.step()

    after = model.fc.weight[:, -2:].detach().clone()

    assert (
        (after - before).abs() > 0
    ).all().item()

    model.dropout.p = original_dropout

    print("Loss:", loss.item())

    print("Difficulty gradients:", gradients)

    print("Weights before:", before)

    print("Weights after:", after)

    print("PASS: Difficulty weights updated by backpropagation")


def test_9_real_data():

    print("\n===== Test 9. Real Data Full Batch =====")

    conditions = Conditions(
        seed=SEED,
        course="intro",
        hide_rate=0.3,
    )

    train = load_split(
        conditions,
        "train",
    )

    validation = load_split(
        conditions,
        "validation",
    )

    assert (
        train["vocabulary"]
        == validation["vocabulary"]
    )

    vocabulary = train["vocabulary"]

    num_questions = len(
        vocabulary["questions"]
    )

    num_concepts = len(
        vocabulary["concepts"]
    )

    baseline, timegap, difficulty = make_models(
        num_questions,
        num_concepts,
    )

    baseline.eval()
    timegap.eval()
    difficulty.eval()

    for split, data in [
        ("train", train),
        ("validation", validation),
    ]:

        raw = data["inputs"]

        row_count = len(data["targets"])

        old_inputs = make_model_inputs(
            raw,
            DEVICE,
        )

        inputs = make_difficulty_model_inputs(
            raw,
            DEVICE,
        )

        # 난이도 추가 이전의 입력이 변경되지 않았는지 검증
        for key, value in old_inputs.items():

            torch.testing.assert_close(
                inputs[key],
                value,
            )

        features = inputs["difficulty_features"]

        assert features.shape == (row_count, 2)

        assert features.dtype == torch.float32

        assert torch.isfinite(
            features
        ).all().item()

        # 알려진 난이도가 정확히 정규화됐는지 확인
        raw_difficulty = torch.as_tensor(
            raw["query_difficulty"],
            dtype=torch.float32,
            device=DEVICE,
        )

        known = torch.as_tensor(
            raw["query_difficulty_known"],
            dtype=torch.bool,
            device=DEVICE,
        )

        expected = torch.where(
            known,
            (raw_difficulty - 1.0) / 2.0,
            torch.zeros_like(raw_difficulty),
        )

        torch.testing.assert_close(
            features[:, 0],
            expected,
        )

        torch.testing.assert_close(
            features[:, 1],
            known.float(),
        )

        # 미등록 문제의 난이도도 유지되는지 확인
        unk_mask = (
            inputs["query_question"] == 1
        )

        unk_count = int(
            unk_mask.sum().item()
        )

        unk_known_count = int(
            (unk_mask & known).sum().item()
        )

        with torch.no_grad():

            baseline_output = baseline(inputs)

            timegap_output = timegap(inputs)

            difficulty_output = difficulty(inputs)

        assert difficulty_output.shape == (
            row_count,
        )

        assert torch.isfinite(
            difficulty_output
        ).all().item()

        torch.testing.assert_close(
            baseline_output,
            timegap_output,
            atol=1e-6,
            rtol=1e-6,
        )

        torch.testing.assert_close(
            timegap_output,
            difficulty_output,
            atol=1e-6,
            rtol=1e-6,
        )

        probabilities = difficulty_output.sigmoid()

        assert (
            (probabilities >= 0)
            & (probabilities <= 1)
        ).all().item()

        print(f"\n--- {split.upper()} ---")

        print("Rows:", row_count)

        print(
            "Difficulty features:",
            tuple(features.shape),
        )

        print(
            "Known difficulty:",
            int(known.sum().item()),
        )

        print("UNK rows:", unk_count)

        print(
            "UNK rows with known difficulty:",
            unk_known_count,
        )

        print(
            "Output shape:",
            tuple(difficulty_output.shape),
        )

        print(
            "TimeGap vs Difficulty max difference:",
            (
                timegap_output - difficulty_output
            ).abs().max().item(),
        )

        print("PASS: Real data Full Batch")

    print("\nPASS: Train and Validation verified")


def test_10_save_and_load():

    print("\n===== Test 10. Save and Load =====")

    _, _, model = make_models()

    model.eval()

    inputs = make_test_inputs()

    # 신규 난이도 가중치도 정상적으로 저장되는지 확인
    with torch.no_grad():

        model.fc.weight[:, -2] = 0.7

        model.fc.weight[:, -1] = -0.3

        before = model(inputs)

    with tempfile.TemporaryDirectory() as temp_dir:

        path = (
            Path(temp_dir)
            / "difficulty_test.pt"
        )

        torch.save(
            model.state_dict(),
            path,
        )

        restored = TimeGapDifficultyLSTM(
            NUM_QUESTIONS,
            NUM_CONCEPTS,
        ).to(DEVICE)

        restored.load_state_dict(
            torch.load(
                path,
                map_location=DEVICE,
                weights_only=True,
            )
        )

        restored.eval()

        with torch.no_grad():

            after = restored(inputs)

        torch.testing.assert_close(
            before,
            after,
            atol=1e-6,
            rtol=1e-6,
        )

        torch.testing.assert_close(
            model.fc.weight[:, -2:],
            restored.fc.weight[:, -2:],
        )

    print(
        "Restored output max difference:",
        (before - after).abs().max().item(),
    )

    print("PASS: Model and difficulty weights restored")


def main():

    set_seed(SEED)

    print("===== Difficulty Model Tests =====")

    print("Device:", DEVICE)

    print("Seed:", SEED)

    tests = [
        test_1_normalization,
        test_2_unknown_difficulty,
        test_3_invalid_inputs,
        test_4_initial_output,
        test_5_difficulty_effect,
        test_6_known_effect,
        test_7_unk_question,
        test_8_backward_and_update,
        test_9_real_data,
        test_10_save_and_load,
    ]

    for test in tests:

        test()

    print("\n===== ALL 10 TESTS PASSED =====")

    print("Actual model training was not performed.")


if __name__ == "__main__":

    main()