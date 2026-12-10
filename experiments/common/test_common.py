"""공통 코드의 동작을 가상 자료와 작은 모델로 확인함. torch 가 없으면 건너뜀.

    python -m unittest experiments.common.test_common
"""
import argparse
import tempfile
import unittest
from pathlib import Path

try:
    import torch
    from torch import nn
except ImportError:
    raise unittest.SkipTest("torch 가 설치돼 있지 않아 공통 코드 테스트를 건너뜁니다")

from learning_server import dataset, starter

from experiments.common import input_signal
from experiments.common.conditions import Conditions, add_arguments, describe, from_args
from experiments.common.data import load_split
from experiments.common.run import compare
from experiments.common.scoring import past_ratio, predict, roc_auc_within_person, threshold_rows
from experiments.common.training import fit, set_seed


class Tiny(nn.Module):
    def __init__(self):
        super().__init__()
        self.fc = nn.Linear(2, 1)
        self.dropout = nn.Dropout(0.5)

    def forward(self, inputs):
        return self.fc(self.dropout(inputs["x"])).squeeze(-1)


def tiny_data():
    x = torch.tensor([[0., 0.], [0., 1.], [1., 0.], [1., 1.]] * 4)
    y = torch.tensor([0., 0., 1., 1.] * 4)
    return {"x": x}, y


class CommonTest(unittest.TestCase):
    def test_options_carry_the_same_names_and_defaults_as_conditions(self):
        parser = argparse.ArgumentParser()
        add_arguments(parser)
        self.assertEqual(Conditions(), from_args(parser.parse_args([])))
        changed = from_args(parser.parse_args(["--wrong-weight", "1", "--seed", "43", "--hide-rate", "0", "--course", "all"]))
        self.assertEqual(Conditions(wrong_weight=1.0, seed=43, hide_rate=0.0, course="all"), changed)

    def test_threshold_rows_count_rows_below_each_threshold(self):
        rows = threshold_rows([0.9, 0.62, 0.3, 0.71], [1, 0, 0, 1], thresholds=(0.65, 0.75))
        self.assertEqual({"threshold": 0.65, "wrong_total": 2, "wrong_caught": 2, "right_total": 2, "right_flagged": 0}, rows[0])
        self.assertEqual({"threshold": 0.75, "wrong_total": 2, "wrong_caught": 2, "right_total": 2, "right_flagged": 1}, rows[1])

    def test_only_the_training_split_hides_question_numbers(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "starter"
            starter.write_starter(dataset.synthetic_events(), root)
            plain = Conditions(dataset=str(root), course="all", hide_rate=0.0)
            hidden = Conditions(dataset=str(root), course="all", hide_rate=1.0)
            train, hidden_train = load_split(plain, "train"), load_split(hidden, "train")
            self.assertTrue(any(number > 1 for number in train["inputs"]["query_question"]))
            self.assertEqual({1}, set(hidden_train["inputs"]["query_question"]))
            past = [number for row, mask in zip(hidden_train["inputs"]["questions"], hidden_train["inputs"]["mask"])
                    for number, real in zip(row, mask) if real]
            self.assertTrue(past)
            self.assertEqual({1}, set(past))
            self.assertEqual(train["targets"], hidden_train["targets"])
            self.assertEqual(load_split(plain, "validation"), load_split(hidden, "validation"))
            with self.assertRaises(ValueError):
                load_split(Conditions(dataset=str(root), course="intro"), "train")

    def test_fit_stops_after_patience_and_restores_the_best_weights(self):
        inputs, targets = tiny_data()
        # 검증 정답을 학습 정답과 반대로 두면 학습할수록 검증 손실이 커져 첫 epoch 이 최적이 됨
        conditions = Conditions(patience=5, max_epochs=100, lr=0.1, wrong_weight=1.0)
        set_seed(1)
        model = Tiny()
        set_seed(1)
        history, best_epoch = fit(model, inputs, targets, inputs, 1 - targets, conditions, log=lambda line: None)
        self.assertEqual(1, best_epoch)
        self.assertEqual(best_epoch + conditions.patience, len(history))
        criterion = nn.BCEWithLogitsLoss()
        model.eval()
        with torch.no_grad():
            restored = criterion(model(inputs), 1 - targets).item()
        self.assertAlmostEqual(history[best_epoch - 1]["val_loss"], restored, places=6)
        self.assertEqual(len(targets), len(predict(model, inputs)))

    def test_same_seed_gives_the_same_history(self):
        inputs, targets = tiny_data()
        conditions = Conditions(patience=3, max_epochs=20)
        runs = []
        for _ in range(2):
            set_seed(7)
            model = Tiny()
            set_seed(7)
            runs.append(fit(model, inputs, targets, inputs, targets, conditions, log=lambda line: None))
        self.assertEqual(runs[0], runs[1])

    def test_wrong_weight_applies_to_wrong_rows_only_and_not_to_validation(self):
        inputs, targets = tiny_data()
        conditions = Conditions(max_epochs=1, wrong_weight=3.0)
        for value, ratio in ((0.0, 3.0), (1.0, 1.0)):
            same = torch.full_like(targets, value)
            set_seed(3)
            history, _ = fit(Tiny(), inputs, same, inputs, same, conditions, log=lambda line: None)
            self.assertAlmostEqual(ratio * history[0]["train_loss"], history[0]["weighted_train_loss"], places=5)
            self.assertAlmostEqual(history[0]["train_loss"], history[0]["val_loss"], places=6)

    def test_hide_rate_outside_zero_to_one_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "starter"
            starter.write_starter(dataset.synthetic_events(), root)
            for rate in (-0.1, 1.5):
                with self.assertRaises(ValueError):
                    load_split(Conditions(dataset=str(root), course="all", hide_rate=rate), "train")

    def test_within_person_auc_weights_each_person_by_rows_and_skips_one_class_people(self):
        targets = [1, 0, 1, 0, 1, 0, 1, 1]
        probabilities = [0.9, 0.1, 0.8, 0.2, 0.2, 0.8, 0.5, 0.4]
        people = ["a", "a", "a", "a", "b", "b", "c", "c"]
        value, used = roc_auc_within_person(targets, probabilities, people)
        # a 는 4행에서 1.0, b 는 2행에서 0.0, c 는 정답만 있어 빠짐
        self.assertEqual(2, used)
        self.assertAlmostEqual((1.0 * 4 + 0.0 * 2) / 6, value)
        self.assertEqual((None, 0), roc_auc_within_person([1, 1], [0.3, 0.7], ["a", "b"]))

    def test_past_ratio_counts_only_real_history(self):
        inputs = {"results": [[1, 0, 1, 0], [0, 0, 0, 0], [1, 1, 0, 0]], "lengths": [3, 0, 2]}
        self.assertEqual([(2 + 0.8) / 4, 0.8, (2 + 0.8) / 3], past_ratio(inputs))

    def test_compare_skips_applied_rows_when_the_bundle_has_no_app_course(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "starter"
            starter.write_starter(dataset.synthetic_events(), root)
            plain = Conditions(dataset=str(root), course="all", hide_rate=0.0)
            train, validation = load_split(plain, "train"), load_split(plain, "validation")
            self.assertEqual(len(validation["targets"]), len(validation["participants"]))
            probabilities = [0.5] * len(validation["targets"])
            lines = []
            rows, applied = compare(None, "cpu", None, plain, train, validation, probabilities, log=lines.append)
            self.assertEqual(["validation all"], [row["name"] for row in rows])
            self.assertIsNone(applied)
            intro_only = Conditions(dataset=str(root), course="intro", hide_rate=0.0)
            rows, applied = compare(None, "cpu", None, intro_only, train, validation, probabilities, log=lines.append)
            self.assertEqual(1, len(rows))
            self.assertIsNone(applied)
            self.assertTrue(any("응용" in line for line in lines))

    def test_input_signals_use_only_real_history_and_matching_rows(self):
        raw = {"results": [[1, 0, 1], [0, 0, 0]], "lengths": [3, 0], "mask": [[1, 1, 1], [0, 0, 0]],
               "query_difficulty": [1, 3], "difficulties": [[1, 2, 1], [0, 0, 0]], "difficulty_known": [[1, 1, 0], [0, 0, 0]],
               "query_concepts": [[0, 1], [1, 0]], "concepts": [[[0, 1], [1, 0], [0, 1]], [[0, 0], [0, 0], [0, 0]]]}
        self.assertEqual([0.7, 0.8], input_signal.past_ratio(raw).round(4).tolist())
        self.assertEqual([0.6, 0.2], input_signal.easy_score(raw).round(4).tolist())
        self.assertEqual([0.9, 0.8], input_signal.same_difficulty_ratio(raw).round(4).tolist())
        self.assertEqual([round(2.8 / 3, 4), 0.8], input_signal.same_concept_ratio(raw).round(4).tolist())
        self.assertEqual([0.6, 0.4], input_signal.seen_concept(raw).tolist())

    def test_input_signal_reports_parts_without_rows_as_empty(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "starter"
            starter.write_starter(dataset.synthetic_events(), root)
            rows = input_signal.measure(Conditions(dataset=str(root)), ["past_ratio"])
            self.assertEqual(["train intro", "validation intro", "validation app"], [row["part"] for row in rows])
            self.assertEqual([0, 0, 0], [row["rows"] for row in rows])
            self.assertIn("past_ratio | validation app | 0 | - | -", input_signal.render(rows))

    def test_condition_line_names_the_bundle_folder_not_the_full_path(self):
        line = describe(Conditions(dataset="/Users/someone/study-data/common-input-f8-ai-20261203/recorded"))
        self.assertIn("dataset=common-input-f8-ai-20261203", line)
        self.assertNotIn("someone", line)


if __name__ == "__main__":
    unittest.main()
