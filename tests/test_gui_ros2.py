"""ROS 2 과목 이동, 선택지 순서, 채점·복습과 사용자별 기록을 확인함."""
from unittest import mock

from tests import guikit
from tests.test_gui_hub import HubTest
from PyQt6.QtCore import QSettings
from PyQt6.QtWidgets import QLabel, QPushButton

from gui import theme
from gui.ai_learn import RichPara
from gui.ros2_page import QUESTIONS
from ros2prep import LESSONS


class Ros2Test(HubTest):
    def test_bank(self):
        self.assertEqual([len(item.questions) for item in LESSONS], [4] * 12 + [4, 7, 6])
        self.assertEqual(len({q.key for q in QUESTIONS}), len(QUESTIONS))
        self.assertEqual(len({q.prompt for q in QUESTIONS}), len(QUESTIONS))
        for lesson in LESSONS:
            for q in lesson.questions:
                with self.subTest(key=q.key):
                    self.assertEqual(len(q.choices), 4)
                    self.assertEqual(len(set(q.choices)), 4)
                    self.assertIn(q.answer, range(4))
                    self.assertTrue(q.explanation)
                    self.assertTrue(q.source.startswith(lesson.title))
                    self.assertRegex(q.source, r"과제 \d+번|교안 .*쪽")

    def test_grade_and_review(self):
        win = self.boot()
        guikit.click(win.hub.ros2_row)
        page = win.ros2_page
        self.assertIs(self.page(), page)
        self.assertEqual(len(page.lessons), 5)
        self.assertFalse(page.review.isEnabled())
        with mock.patch("gui.ros2_page.random.shuffle", side_effect=lambda items: items.reverse()), \
                mock.patch.object(win.privacy, "activity_mark") as mark:
            guikit.click(page.lessons[0])
            self.assertFalse(page.action.isEnabled())
            mark.assert_not_called()
            for i, q in enumerate(LESSONS[0].questions):
                self.assertEqual(page.source.text(), "")
                picked = page.order.index(q.answer if i else (q.answer + 1) % 4)
                guikit.click(page.choices.rows[picked])
                guikit.click(page.action)
                self.assertTrue(page.feedback.isVisible())
                self.assertEqual(page.source.text(), q.source)
                self.assertFalse(page.choices.rows[picked].box.isEnabled())
                self.assertEqual(page.choices.rows[page.order.index(q.answer)].tag.text(), "정답")
                guikit.click(page.action)
            self.assertEqual(mark.call_count, 4)
            self.assertEqual(page.counts(), (3, len(QUESTIONS), 1))
            self.assertEqual(page.score, 3)
            retry = next(b for b in page.content.findChildren(QPushButton) if b.text() == "틀린 1문제 다시 풀기")
            guikit.click(retry)
            self.assertEqual(page.questions, (QUESTIONS[0],))
            guikit.click(page.top.back)
            guikit.click(page.review)
            guikit.click(page.choices.rows[page.order.index(QUESTIONS[0].answer)])
            mark.side_effect = OSError()
            guikit.click(page.action)
            self.assertEqual(page.counts(), (4, len(QUESTIONS), 0))
            guikit.click(page.top.back)
            self.assertFalse(page.review.isEnabled())
            guikit.click(page.top.back)
            self.assertEqual(win.area, "hub")
            self.assertEqual(win.hub.ros2_row.meter.value(), 4)

    def test_weekly_settings_are_local_to_user(self):
        win = self.boot()
        win.go_ros2()
        page = win.ros2_page
        guikit.click(page.tabs.buttons[2])
        self.assertEqual(len(page.lessons), 3)
        guikit.click(page.lessons[-1])
        q = LESSONS[-1].questions[0]
        self.assertEqual(page.questions[0], q)
        self.assertFalse(page.feedback.isVisible())
        self.assertFalse(win.workspace.submissions.isVisible())
        page.choices.rows[page.order.index(q.answer)].box.setChecked(True)
        win.go_home()
        win.go_ros2()
        self.assertEqual(page.choices.picked(), [page.order.index(q.answer)])
        win._stay_here()
        self.assertIs(self.page(), page)
        page.advance()
        win.settings.sync()
        copy = QSettings(win.settings.fileName(), QSettings.Format.IniFormat)
        self.assertEqual(copy.value(page.key(q)), "correct")
        with mock.patch.object(win, "user", "second"):
            self.assertEqual(page.counts(), (0, len(QUESTIONS), 0))
        win.go_hub()
        win.go_ros2()
        self.assertEqual(page.counts(), (1, len(QUESTIONS), 0))
        with mock.patch.object(win, "user", "second"):
            win.go_ros2()
            self.assertFalse(page.in_lesson)
            self.assertFalse(page.review.isEnabled())
            self.assertEqual(page.tabs.group.checkedId(), 0)

    def test_small_window_keeps_actions_and_distinguishes_group_from_all(self):
        self.addCleanup(theme.set_mode, theme.state["mode"])
        self.addCleanup(theme.set_text, theme.state["text"])
        win = self.boot()
        win.resize(900, 650)
        win.set_theme("dark")
        win.set_text("larger")
        win.go_ros2()
        page = win.ros2_page
        guikit.click(page.tabs.buttons[1])
        self.assertEqual(len(page.lessons), 7)
        self.assertIn("입문 28문제", page.summary.text())
        guikit.click(page.lessons[0])
        q = LESSONS[5].questions[0]
        page.choices.rows[page.order.index((q.answer + 1) % 4)].box.setChecked(True)
        guikit.click(page.action)
        self.assertIn("1 / 4", page.top.title.text())
        self.assertEqual(page.scroll.horizontalScrollBar().maximum(), 0)
        self.assertTrue(page.source.isVisible())
        self.assertTrue(page.action.isVisible())
        self.assertLess(page.scroll.geometry().bottom(), page.footer.geometry().top())
        self.assertLess(page.footer.geometry().bottom(), page.height())
        guikit.click(page.top.back)
        self.assertEqual(page.tabs.group.checkedId(), 1)
        self.assertIn("오답 1개", page.summary.text())
        guikit.click(page.tabs.buttons[2])
        self.assertIn("주차별 복습 17문제", page.summary.text())
        self.assertIn("오답 0개", page.summary.text())
        self.assertIn("전체 오답 1개", page.review.text())
        guikit.click(page.review)
        self.assertEqual(page.questions, (q,))

    def test_theme_repaints_code_without_resetting_selection_or_feedback(self):
        self.addCleanup(theme.set_mode, theme.state["mode"])
        win = self.boot()
        win.set_theme("light")
        win.go_ros2()
        page = win.ros2_page
        page.start("복습", (LESSONS[0].questions[3],))
        guikit.click(page.choices.rows[1])
        order = page.order[:]
        codes = [p for p in page.choices.findChildren(RichPara) if "`" in p.text()]
        self.assertEqual(len(codes), 4)
        for mode in ("dark", "light"):
            win.set_theme(mode)
            guikit.pump()
            self.assertEqual(page.order, order)
            self.assertEqual(page.choices.picked(), [1])
            for label in codes:
                self.assertIn(theme.color("code_bg"), QLabel.text(label))
            if mode == "dark":
                guikit.click(page.action)
        self.assertTrue(page.feedback.isVisible())
        self.assertEqual(page.action.text(), "결과 보기")

    def test_write_failure_does_not_hide_feedback(self):
        win = self.boot()
        win.go_ros2()
        page = win.ros2_page
        page.start("복습", QUESTIONS[:1])
        page.choices.rows[0].box.setChecked(True)
        with mock.patch.object(win.settings, "status", return_value=QSettings.Status.AccessError):
            page.advance()
        self.assertIn("저장하지 못했습니다", page.feedback_box.itemAt(0).widget().text())
        self.assertEqual(QUESTIONS[0].source, page.source.text())
