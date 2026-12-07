# -*- coding: utf-8 -*-
"""제목의 형식·줄바꿈·셸 기호를 실행 없이 확인함."""
import unittest
from unittest import mock

from tools import pr_title
from tools.pr_title import valid


class TitleTest(unittest.TestCase):
    def test_commit_and_pr_scope_rules_match(self):
        from tools import check_style
        for title in ("fix(learning): 저장 처리", "fix(model/lstm): 입력 확인", "fix(학습): 저장 처리"):
            errors = check_style.check(title, commit=True)
            rejected = any(rule.startswith("커밋 제목 형식") for rule, _ in errors)
            self.assertEqual(valid(title), not rejected, title)

    def test_types_and_optional_scope(self):
        for title in ("docs(model): 공통 입력 확인", "fix: 빈 이력 처리", "feat(model/lstm): 학습·평가 추가"):
            self.assertTrue(valid(title))

    def test_typo_missing_description_and_extra_lines_are_rejected(self):
        for title in ("dosc: 기록", "docs: ", "docs:x", "docs: 제목\n추가", "Merge branch", "x"*121):
            self.assertFalse(valid(title))

    def test_shell_characters_remain_plain_title_text(self):
        self.assertTrue(valid("test(model): `mask`와 $value 확인"))

    def test_issue_line_is_read_only_at_line_start_with_refs_or_closes(self):
        for body, numbers in (("Refs WaterMinCho/programming-study#119\n\n학습 코드를 고쳤음.", [119]),
                              ("만든 내용\r\n\r\n- Closes #121", [121]),
                              ("refs: https://github.com/WaterMinCho/programming-study/issues/120", [120]),
                              ("Refs #119\nRefs #122", [119, 122])):
            self.assertEqual(numbers, pr_title.issue_numbers(body), body)
        for body in ("", None, "관련 이슈 WaterMinCho/programming-study#119", "지난 PR 은 Refs #119 를 적었음",
                     "Refs other/repository#119", "Refs #0", "Refs 119"):
            self.assertEqual([], pr_title.issue_numbers(body), body)

    def test_only_model_folder_changes_need_an_issue(self):
        self.assertTrue(pr_title.needs_issue(["docs/PR_GUIDE.md", "experiments/michae18/train.py"]))
        self.assertFalse(pr_title.needs_issue(["docs/experiments/note.md", "tools/pr_title.py", ""]))

    def test_link_passes_without_model_files_and_fails_for_missing_or_wrong_number(self):
        def run(files, issues):
            def call(path, *args):
                if path.startswith("pulls/"):
                    return mock.Mock(returncode=0, stdout="\n".join(files), stderr="")
                kind = issues.get(int(path.split("/")[1]))
                if kind is None:
                    return mock.Mock(returncode=1, stdout="", stderr="gh: Not Found (HTTP 404)")
                return mock.Mock(returncode=0, stdout='{"pull_request": {}}' if kind == "pr" else "{}", stderr="")
            return mock.patch.object(pr_title, "api", side_effect=call)
        model = ["experiments/wamangdoo/train.py"]
        with run(["docs/PR_GUIDE.md"], {}):
            self.assertTrue(pr_title.linked("7", ""))
        with run(model, {120: "issue", 427: "pr"}):
            self.assertTrue(pr_title.linked("7", "Refs WaterMinCho/programming-study#120"))
            self.assertFalse(pr_title.linked("7", "학습 코드를 고쳤음."))
            self.assertFalse(pr_title.linked("7", "Refs #427"))
            self.assertFalse(pr_title.linked("7", "Refs #999"))
            self.assertTrue(pr_title.linked("", "학습 코드를 고쳤음."))

    def test_lookup_failure_does_not_block(self):
        failed = mock.Mock(returncode=1, stdout="", stderr="gh: Server Error (HTTP 502)")
        with mock.patch.object(pr_title, "api", return_value=failed):
            self.assertTrue(pr_title.linked("7", ""))
        files = mock.Mock(returncode=0, stdout="experiments/michae18/model.py", stderr="")
        with mock.patch.object(pr_title, "api", side_effect=[files, failed]):
            self.assertTrue(pr_title.linked("7", "Refs #119"))

    def test_only_the_owner_changes_the_shared_model_code(self):
        files = ["experiments/common/training.py", "experiments/michae18/train.py"]
        self.assertTrue(pr_title.touches_common("michae18", files))
        self.assertFalse(pr_title.touches_common("WaterMinCho", files))
        self.assertFalse(pr_title.touches_common("waterMINcho", files))
        self.assertFalse(pr_title.touches_common("michae18", ["experiments/michae18/train.py", "docs/experiments/common/x.md"]))
        self.assertFalse(pr_title.touches_common("", files))

    def test_shared_code_change_by_another_author_is_reported_before_the_issue_line(self):
        def files(*paths):
            return mock.patch.object(pr_title, "changed_files", return_value=list(paths))
        with files("experiments/common/data.py"), mock.patch.object(pr_title, "is_issue", return_value=True):
            self.assertEqual(pr_title.COMMON_HELP, pr_title.body_problem("7", "Refs #119", "wamangdoo"))
            self.assertIsNone(pr_title.body_problem("7", "Refs #122", "WaterMinCho"))
            self.assertEqual(pr_title.ISSUE_HELP, pr_title.body_problem("7", "본문", "WaterMinCho"))
            self.assertTrue(pr_title.linked("7", "Refs #119"))
        with mock.patch.object(pr_title, "changed_files", return_value=None):
            self.assertIsNone(pr_title.body_problem("7", "", "wamangdoo"))

