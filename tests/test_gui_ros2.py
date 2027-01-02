"""ROS 2 과목 이동, 선택지 순서, 채점·복습과 사용자별 기록을 확인함."""
from collections import Counter
from unittest import mock

from tests import guikit
from tests.test_gui_hub import HubTest, USER
from PyQt6.QtCore import QSettings, Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QLabel, QPushButton

from gui import theme
from gui.ai_learn import CodeLines, RichPara, rich
from gui.ros2_page import QUESTIONS
from ros2prep import EXAMS, LESSONS, PREVIOUS_QUESTIONS, RETIRED

TABS = ["기초", "입문", "실습", "주차별 복습", "모의고사"]
UNITS = [f"{course} {i}차시" for course, count in (("기초", 5), ("입문", 9), ("실습", 6))
         for i in range(1, count + 1)]


class Ros2Test(HubTest):
    def test_ai_and_ros2_share_navigation_cards_and_grading_controls(self):
        from PyQt6.QtCore import QPoint
        from gui import kit
        from gui.section_browser import SectionBrowser

        self.addCleanup(theme.set_mode, theme.state["mode"])
        self.addCleanup(theme.set_text, theme.state["text"])
        win = self.boot()
        ai, ros = win.ai_home, win.ros2_page

        def bounds(widget):
            return widget.mapTo(win, QPoint()).x(), widget.width()

        for width, height, scheme, size in ((1280, 800, "light", "normal"), (900, 650, "dark", "larger")):
            win.resize(width, height)
            win.set_theme(scheme)
            win.set_text(size)
            win.go_ai()
            ai.browser.select("books")
            guikit.pump()
            tabs = bounds(ai.course_tabs), ai.course_tabs.mapTo(win, QPoint()).y(), ai.course_tabs.height()
            book = ai.books.rows[0]
            reference = bounds(book), book.least, book.pad, book.text_box.spacing()
            win.go_ros2()
            guikit.pump()
            self.assertIsInstance(ros.tabs, type(ai.course_tabs))
            self.assertIsInstance(ros.browser, SectionBrowser)
            self.assertEqual((bounds(ros.tabs), ros.tabs.mapTo(win, QPoint()).y(), ros.tabs.height()), tabs)
            row = ros.lessons[0]
            self.assertEqual((bounds(row), row.least, row.pad, row.text_box.spacing()), reference)
            self.assertTrue(row.property("separate"))
            self.assertIsInstance(row.mark, kit.Dot)
            self.assertTrue(row.second.isVisible())
            self.assertEqual(ros.browser.scroll.horizontalScrollBar().maximum(), 0)
            guikit.click(ros.tabs.buttons[TABS.index("모의고사")])
            self.assertEqual(ros.lessons[0].end.objectName(), "badge")
            guikit.click(ros.tabs.buttons[0])
            guikit.click(ros.lessons[0])
            self.assertIsInstance(ros.footer, kit.BottomBar)
            guikit.click(ros.top.back)

    def test_existing_consent_only_collects_new_grades(self):
        win = self.boot()
        win.go_ros2()
        page = win.ros2_page
        old = LESSONS[0].questions[0]
        self.settings.setValue(page.key(old), "wrong")
        self.settings.setValue(page.score_key(EXAMS[0].title), 7)
        store = win.privacy.consent.collections["ros2"]
        self.assertEqual(store.status()["events"], 0)
        guikit.click(page.lessons[1])
        q = page.questions[0]
        guikit.click(page.choices.rows[page.order.index(q.answer)])
        self.assertEqual(store.status()["events"], 0)
        guikit.click(page.action)
        rows = [r for r in store.snapshot(include_answers=True) if r["kind"] == "answer"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["track"], "ros2")
        data = rows[0]["data"]
        self.assertEqual((data["card"], data["result"], data["mode"]), (q.key, "pass", "lesson"))
        self.assertGreaterEqual(data["elapsed_ms"], 0)
        self.assertNotIn("response", data)
        self.assertNotIn(q.prompt, str(rows))
        self.assertEqual(page.status(old), "wrong")
        self.assertEqual(page.status(q), "correct")
        self.assertEqual(self.settings.value(page.score_key(EXAMS[0].title), type=int), 7)

    def test_decline_reconsent_and_withdraw_keep_local_results(self):
        win = self.boot()
        consent = win.privacy.consent
        store = consent.collections["ros2"]
        win.go_ros2()
        page = win.ros2_page
        exam = EXAMS[0]
        self.settings.setValue(page.score_key(exam.title), 7)
        consent.choose(False)
        guikit.click(page.tabs.buttons[TABS.index("주차별 복습")])
        guikit.click(page.lessons[0])
        first, second, third = page.questions[:3]

        def submit(q, wrong=False):
            page.choices.rows[page.order.index((q.answer + wrong) % 4)].box.setChecked(True)
            page.action.click()

        submit(first, True)
        self.assertEqual(page.status(first), "wrong")
        self.assertEqual(store.status()["events"], 0)
        page.action.click()
        consent.choose(True)  # 이미 열었던 두 번째 문항에는 소급하지 않음.
        submit(second)
        self.assertEqual(store.status()["events"], 0)
        page.action.click()
        submit(third)
        self.assertEqual(store.status()["events"], 1)
        self.assertEqual(store.snapshot()[-1]["data"]["mode"], "weekly")
        consent.withdraw()
        self.assertEqual(store.status()["events"], 0)
        self.assertEqual(page.status(first), "wrong")
        self.assertEqual(page.status(second), "correct")
        self.assertEqual(self.settings.value(page.score_key(exam.title), type=int), 7)

    def test_time_away_from_the_question_is_not_counted(self):
        from learning_data.ros2 import Attempt
        attempt = Attempt("lesson")
        attempt.contexts[0] = {"elapsed_ms": 0}
        with mock.patch("learning_data.ros2.time.monotonic", side_effect=[10, 12, 220, 223]):
            attempt.resume()
            attempt.leave(0)
            attempt.leave(0)
            attempt.resume()
            attempt.leave(0)
        self.assertEqual(attempt.contexts[0]["elapsed_ms"], 5000)

    def test_research_failure_does_not_change_exam_or_review(self):
        win = self.boot()
        page = self.open_exams()
        store = win.privacy.consent.collections["ros2"]
        guikit.click(page.lessons[0])
        with mock.patch.object(store, "record", side_effect=OSError("쓰기 실패")):
            for q in EXAMS[0].questions:
                page.choices.rows[page.order.index((q.answer + 1) % 4)].box.setChecked(True)
                page.action.click()
            self.choose("submit")
        guikit.click(page.top.back)
        self.assertEqual(page.lessons[0].end.text(), "최근 제출 0/10")
        self.assertEqual(page.wrong, EXAMS[0].questions)
        self.assertEqual(store.status()["events"], 0)
        self.assertEqual(store.missed, 10)

    def test_bank(self):
        self.assertEqual([item.title for item in LESSONS[:len(UNITS)]], UNITS)
        self.assertEqual([len(item.questions) for item in LESSONS], [8] * len(UNITS) + [4, 5, 7, 6, 6, 6])
        self.assertEqual([item.title for item in LESSONS[len(UNITS):]], [
            "기초 1주차", "기초 2주차", "입문 1주차", "입문 2주차", "입문 3주차", "실습 1주차"])
        self.assertEqual([item.title for item in EXAMS[:6]], [
            "기초 모의고사", "입문 모의고사", "종합 모의고사",
            "기초 모의고사 2회", "입문 모의고사 2회", "종합 모의고사 2회",
        ])
        self.assertEqual([len(item.questions) for item in EXAMS], [10, 14, 24] * 2 + [13, 13, 30, 30, 18, 18, 40])
        for number, exam in enumerate(EXAMS[6:10], 3):
            self.assertRegex(exam.title, rf"^종합(?: 모의고사)? {number}회$")
        self.assertEqual([item.title for item in EXAMS[10:]], ["실습 모의고사", "실습 모의고사 2회", "종합 7회"])
        self.assertEqual(len(QUESTIONS), 452)
        for q in QUESTIONS + RETIRED:
            self.assertNotRegex(q.source, r"실습 (?:[7-9]|[1-9][0-9]+)차시|예습", q.key)
        self.assertEqual(len({q.key for q in QUESTIONS}), len(QUESTIONS))
        self.assertEqual(len({q.prompt for q in QUESTIONS}), len(QUESTIONS))
        for lesson in LESSONS[12:len(UNITS)]:
            self.assertEqual(sum(bool(q.choices) for q in lesson.questions), 5, lesson.title)
            self.assertEqual([bool(q.choices) for q in lesson.questions], [True] * 5 + [False] * 3, lesson.title)
        for lesson in LESSONS + EXAMS:
            for q in lesson.questions:
                with self.subTest(key=q.key):
                    if q.choices:
                        self.assertEqual(q.kind, "객관식")
                        self.assertEqual(len(q.choices), 4)
                        self.assertEqual(len(set(q.choices)), 4)
                        self.assertIn(q.answer, range(4))
                    else:
                        self.assertIn(q.kind, ("빈칸", "출력", "반환값"))
                        self.assertIsInstance(q.answer, str)
                        self.assertTrue(q.answer.strip())
                        self.assertTrue(q.matches("  " + q.answer + "  "))
                        self.assertFalse(q.matches("   "))
                    self.assertTrue(q.explanation)
                    unit = " ".join(q.source.split()[:2])
                    if lesson.title == "실습 1주차":
                        # 기록 서버는 '실습 N주차'로 시작하는 출처를 받지 않음.
                        self.assertRegex(q.source, r"^실습 [12]차시 .*실습 1주차 요약 .*쪽")
                    elif lesson in LESSONS:
                        self.assertEqual(unit, lesson.title)
                    self.assertNotIn("예습", q.source)
                    self.assertRegex(q.source, r"과제 \d+번|교안 (?:.*쪽|\d+\.\d+)|\d주차 요약 .*쪽|강의 \d+:\d+")

    def test_difficulty_mix_in_each_lesson_and_exam(self):
        for group, levels in ((LESSONS, {3, 4}), (EXAMS, {4, 5, 6})):
            totals = Counter(q.difficulty for lesson in group for q in lesson.questions)
            self.assertLessEqual(max(totals.values()) - min(totals.values()), 1)
            for lesson in group:
                with self.subTest(title=lesson.title):
                    counts = Counter(q.difficulty for q in lesson.questions)
                    self.assertEqual(set(counts), levels)
                    self.assertLessEqual(max(counts.values()) - min(counts.values()), 1)

    def test_exam_coverage_and_question_independence(self):
        practice = {tuple(sorted(q.choices)) + (q.prompt,) for lesson in LESSONS for q in lesson.questions}
        old_units = (UNITS[:5], UNITS[5:12], UNITS[:12]) * 2
        for i, exam in enumerate(EXAMS):
            with self.subTest(exam=exam.title):
                sources = Counter(" ".join(q.source.split()[:2]) for q in exam.questions)
                if i < 6:
                    self.assertEqual(sources, Counter({title: 2 for title in old_units[i]}))
                    self.assertEqual({" ".join(q.source.split()[:2]) for q in exam.questions if "강의 " in q.source},
                                     set(old_units[i]))
                elif i < 8:
                    self.assertEqual(sources, Counter(UNITS[:13]))
                    self.assertEqual({bool(q.choices) for q in exam.questions}, {False, True})
                else:
                    if i < 10:
                        self.assertEqual(sources, Counter({title: 2 for title in UNITS[:15]}))
                    elif i == 10:
                        self.assertEqual(sources, Counter({title: 6 for title in UNITS[15:18]}))
                    elif i == 11:
                        self.assertEqual(sources, Counter({title: 9 for title in UNITS[18:]}))
                    else:
                        self.assertEqual(sources, Counter({title: 2 for title in UNITS}))
                    self.assertEqual({q.kind for q in exam.questions}, {"객관식", "빈칸", "출력", "반환값"})
                for q in exam.questions:
                    self.assertNotIn(tuple(sorted(q.choices)) + (q.prompt,), practice)
                    self.assertNotRegex(q.prompt, r"(?:앞|이전|직전) 문제|위 (?:코드|그림)|\d+번 문제")

    def test_practice_sources_and_retired_keys_are_separate(self):
        # 12월에 내린 예습 문항의 키로 새 문제를 채점하면 첫 풀이 전에 오답이 붙음.
        unused = {
            2: "offer late warn race observe sub last gate",
            3: "graph plot service widget settings title field serial",
            4: "fixed hinge axis state lookup child offset limit",
            5: "bridge frame mapping result save scan wait width",
            6: "bridge edge gap hsv mask offset publish roi",
        }
        old = {f"p{unit}-{word}" for unit, names in unused.items() for word in names.split()}
        self.assertTrue(old.isdisjoint(q.key for q in QUESTIONS))
        for unit, lesson in enumerate(LESSONS[15:18], 2):
            exam = [q for q in EXAMS[10].questions if q.source.startswith(lesson.title)]
            self.assertEqual(Counter(q.difficulty for q in exam), {4: 2, 5: 2, 6: 2})
            for group in (lesson.questions, exam):
                for q in group:
                    self.assertRegex(q.source, rf"^실습 {unit}차시 과제 [1-5]번 · 교안 .*쪽", q.key)
                    self.assertTrue(q.key.startswith(f"p{unit}-" if q in lesson.questions else "m11-"))
                self.assertTrue(any("강의 " in q.source for q in group))
        for unit, lesson in enumerate(LESSONS[18:20], 5):
            exam = [q for q in EXAMS[11].questions if q.source.startswith(lesson.title)]
            self.assertEqual(Counter(q.difficulty for q in exam), {4: 3, 5: 3, 6: 3})
            for group in (lesson.questions, exam):
                for q in group:
                    self.assertRegex(q.source, rf"^실습 {unit}차시 (?:과제 [1-5]번 · )?교안 .*쪽", q.key)
                    self.assertTrue(q.key.startswith(f"p{unit}-" if q in lesson.questions else "m12-"), q.key)
                self.assertTrue(any("강의 " in q.source for q in group))

    def test_replay_after_grading_shows_frames_and_code_without_changing_the_answer(self):
        from gui.ros2_replay import MotionReplay
        self.addCleanup(theme.set_mode, theme.state["mode"])
        self.addCleanup(theme.set_text, theme.state["text"])
        win = self.boot()
        win.go_ros2()
        page = win.ros2_page
        for width, height, scheme, size in ((1280, 800, "dark", "normal"), (760, 480, "light", "larger")):
            win.resize(width, height)
            win.set_text(size)
            win.set_theme(scheme)
            for key, scenes in (("bw2-twist", 4), ("m1-command", 4), ("p2-stop-rule", 3), ("p3-trace", 3), ("p4-idle", 3)):
                with self.subTest(key=key, theme=scheme):
                    q = next(q for q in QUESTIONS if q.key == key)
                    page.start("동작 확인", (q,))
                    self.assertIsNone(page.feedback.findChild(MotionReplay))
                    page.choices.rows[page.order.index(q.answer)].box.setChecked(True)
                    guikit.click(page.action)
                    replay = page.feedback.findChild(MotionReplay)
                    self.assertIsNotNone(replay)
                    self.assertEqual(len(replay.buttons), scenes)
                    self.assertFalse(replay.timer.isActive())
                    height = replay.height()
                    for i, button in enumerate(replay.buttons):
                        guikit.click(button)
                        self.assertEqual(replay.height(), height)
                        self.assertEqual(replay.index, 20 * i)
                        self.assertTrue(button.isChecked())
                        self.assertEqual(sum(b.isChecked() for b in replay.buttons), 1)
                        active = {n for n, label in enumerate(replay.code.labels, 1) if label.property("executing")}
                        self.assertEqual(active, set(replay.steps[i][1]))
                        self.assertIn(replay.values.text(), replay.view.accessibleDescription())
                        self.assertLessEqual(replay.values.fontMetrics().horizontalAdvance(replay.values.text()),
                                             replay.values.contentsRect().width())
                        self.assertTrue(replay.view.frames.rect().contains(replay.view.source))
                        self.assertEqual(page.scroll.horizontalScrollBar().maximum(), 0)
                        self.assertGreaterEqual(button.width(), button.sizeHint().width())
                    self.assertEqual(page.status(q), "correct")
                    replay.show_frame(0)
                    original = replay.view.grab().toImage()
                    replay.show_frame(35)
                    self.assertNotEqual(replay.view.grab().toImage(), original)
                    replay.show_frame(20 * scenes - 1)
                    replay.advance()
                    self.assertEqual(replay.index, 0)
                    replay.play.click()
                    self.assertTrue(replay.timer.isActive())
                    self.assertIn("멈춤", replay.play.accessibleName())
                    replay.buttons[1].click()
                    self.assertFalse(replay.timer.isActive())
                    replay.play.click()
                    page.back()
                    self.assertFalse(replay.timer.isActive())

    def test_practice_exam_adds_only_its_own_results_and_replays(self):
        from gui.ros2_replay import MotionReplay
        win = self.boot()
        page = win.ros2_page
        before = {page.score_key(exam.title): i for i, exam in enumerate(EXAMS[:10])}
        before.update({page.score_key("종합 모의고사 3회"): 19, page.score_key("종합 모의고사 4회"): 0})
        for key in ("p2-gate", "p3-plot", "p4-state", "p5-scan", "p6-mask", "m7-p3", "p1-mismatch", "b1-pid"):
            before[f"ros2/{USER}/{key}"] = "wrong"
        for key, value in before.items():
            self.settings.setValue(key, value)
        win.go_ros2()
        page = win.ros2_page
        guikit.click(page.tabs.buttons[TABS.index("모의고사")])
        self.assertIn("이전 시험 19/22", page.lessons[6].second.text())
        self.assertEqual({q.key for q in page.wrong}, {"p1-mismatch", "b1-pid"})
        exam = EXAMS[10]
        guikit.click(page.lessons[10])
        for q in exam.questions:
            self.assertIsNone(page.feedback.findChild(MotionReplay))
            self.assertEqual(page.source.text(), "")
            self.assertIsNone(self.settings.value(page.score_key(exam.title)))
            if q.choices:
                answer = (q.answer + int(q.key == "m11-stop-trace")) % 4
                page.choices.rows[page.order.index(answer)].box.setChecked(True)
            else:
                page.entry.setText(q.answer)
            page.action.click()
            guikit.pump(1)
        self.choose("submit")
        self.assertEqual(page.score, 17)
        self.assertEqual(len([r for r in page.findChildren(MotionReplay) if r.isVisible()]), 2)
        guikit.click(page.done)
        self.assertEqual({q.key for q in page.wrong}, {"p1-mismatch", "b1-pid", "m11-stop-trace"})
        saved = QSettings(win.settings.fileName(), QSettings.Format.IniFormat)
        self.assertEqual(saved.value(page.score_key(exam.title), type=int), 17)
        for key, value in before.items():
            self.assertTrue(saved.contains(key), key)
            self.assertEqual(saved.value(key, type=type(value)), value)

        # 오답 복습은 새 시험의 점수를 다시 쓰지 않음.
        from PyQt6.QtCore import QEvent
        q = next(q for q in page.wrong if q.key == "m11-stop-trace")
        page.start("오답 복습", (q,))
        QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.assertFalse(page.findChildren(MotionReplay))
        page.choices.rows[page.order.index(q.answer)].box.setChecked(True)
        guikit.click(page.action)
        self.assertEqual(page.status(q), "correct")
        self.assertEqual(saved.value(page.score_key(exam.title), type=int), 17)
        page.back()
        self.assertEqual({q.key for q in page.wrong}, {"p1-mismatch", "b1-pid"})
        for exam in (EXAMS[10], EXAMS[0]):
            page.start(exam.title, exam.questions, exam=True)
            QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
            self.assertFalse(page.findChildren(MotionReplay))

    def test_rewritten_questions_keep_original_review_and_scores(self):
        from ros2prep import PREVIOUS_QUESTIONS

        win = self.boot()
        page = win.ros2_page
        originals = tuple(PREVIOUS_QUESTIONS.values())
        current = {q.key: q for q in QUESTIONS}
        self.assertTrue(originals)
        # 두 번 교체한 문제는 -v3 → -v2 → 처음 키 차례로 이어짐.
        self.assertTrue(PREVIOUS_QUESTIONS.keys() <= current.keys() | {q.key for q in originals})
        self.assertEqual({q.key for q in originals if q.key in PREVIOUS_QUESTIONS}, {"m8-b1-v2", "w3-guess-v2"})
        self.assertEqual(len({q.key for q in originals}), len(originals))
        self.assertTrue({q.key for q in originals}.isdisjoint(q.key for q in QUESTIONS + RETIRED))
        for old in originals:
            self.assertNotRegex(old.source, r"입문 9차시|실습 [0-9]+차시|예습")
            self.settings.setValue(page.key(old), "wrong")
        for exam in EXAMS:
            self.settings.setValue(page.score_key(exam.title), len(exam.questions) - 1)
        self.settings.sync()
        win.go_ros2()
        self.assertCountEqual(page.wrong, originals)
        self.assertEqual(page.counts(), (0, len(QUESTIONS), len(originals)))
        first = next(q for q in QUESTIONS if q.key in PREVIOUS_QUESTIONS)
        saved = PREVIOUS_QUESTIONS[first.key]
        self.assertNotEqual(first.prompt, saved.prompt)
        self.assertEqual(page.status(first), "")
        with mock.patch.object(win, "user", "second"):
            win.go_ros2()
            self.assertEqual(page.counts(), (0, len(QUESTIONS), 0))
            self.assertFalse(page.review.isEnabled())
        win.go_ros2()
        guikit.click(page.review)
        self.assertCountEqual(page.questions, originals)
        self.assertEqual(page.questions[0], saved)
        self.assertIn("이전 문제", " ".join(w.text() for w in page.reading.findChildren(QLabel)))
        guikit.click(page.choices.rows[page.order.index(saved.answer)])
        guikit.click(page.action)
        guikit.click(page.top.back)
        self.assertEqual(page.status(saved), "correct")
        self.assertEqual(page.status(first), "")
        self.assertEqual(page.counts(), (1, len(QUESTIONS), len(originals) - 1))
        page.start("연습", (first,))
        guikit.click(page.choices.rows[page.order.index((first.answer + 1) % 4)])
        guikit.click(page.action)
        guikit.click(page.top.back)
        self.assertIn(first, page.wrong)
        self.assertNotIn(saved, page.wrong)
        self.assertEqual(page.counts(), (0, len(QUESTIONS), len(originals)))
        second = next(q for q in QUESTIONS if q.key in PREVIOUS_QUESTIONS and q != first)
        earlier = PREVIOUS_QUESTIONS[second.key]
        self.settings.setValue(page.key(second), "wrong")
        win.go_ros2()
        self.assertIn(second, page.wrong)
        self.assertIn(earlier, page.wrong)
        self.assertEqual(page.counts(), (0, len(QUESTIONS), len(originals) + 1))
        self.settings.setValue(page.key(second), "correct")
        win.go_ros2()
        self.assertNotIn(second, page.wrong)
        self.assertIn(earlier, page.wrong)
        self.assertEqual(page.counts(), (1, len(QUESTIONS), len(originals)))
        copy = QSettings(self.settings.fileName(), QSettings.Format.IniFormat)
        self.assertEqual(copy.value(page.key(saved)), "correct")
        self.assertEqual(copy.value(page.key(first)), "wrong")
        for exam in EXAMS:
            self.assertEqual(copy.value(page.score_key(exam.title), type=int), len(exam.questions) - 1)

    def test_twice_replaced_question_still_shows_the_first_result(self):
        win = self.boot()
        page = win.ros2_page
        current = {q.key: q for q in QUESTIONS}
        for new, middle, first in (("w3-guess-v3", "w3-guess-v2", "w3-guess"), ("m8-b1-v3", "m8-b1-v2", "m8-b1")):
            with self.subTest(key=new):
                self.assertEqual(page.practice_status(current[new]), "")
                self.settings.setValue(f"ros2/{USER}/{first}", "correct")
                self.assertEqual(page.practice_status(current[new]), "correct")
                self.settings.setValue(f"ros2/{USER}/{middle}", "wrong")
                self.assertEqual(page.practice_status(current[new]), "wrong")
                self.assertIn(middle, {q.key for q in page.wrong_questions()})

    def test_existing_progress_uses_the_same_keys(self):
        keys = """
            b1-pid b1-path b1-copy b1-install b2-top b2-permission b2-port b2-timeout
            b3-sensor b3-axis b3-shell b3-domain b4-run b4-direction b4-type b4-pose
            b5-namespace b5-feedback b5-inspect b5-build i1-overlay i1-module i1-entry i1-metadata
            i2-inspect i2-service i2-register i2-kind i3-period i3-typo i3-wait i3-stop
            i4-spin i4-delay i4-groups i4-launch i5-accept i5-cancel i5-double i5-error
            i6-sum i6-snapshot i6-cached i6-avg i7-left i7-new i7-progress i7-limit
            w1-thread w1-sudo w1-shortcut w1-request w2-stream w2-goal w2-lookup w2-discover
            w2-rclpy w2-layer w2-executor w3-play w3-future w3-choose w3-parameter w3-guess w3-cancel
        """.split()
        for key in keys:
            self.settings.setValue("ros2/%s/%s" % (USER, key), "correct")
        win = self.boot()
        # 65개 중 i3-stop은 교체 전에 푼 계정에서만 전체 문항 수에 더함.
        self.assertEqual(win.ros2_page.counts(), (65, len(QUESTIONS) + 1, 0))
        self.assertEqual(win.hub.ros2_row.meter.value(), 65)
        self.assertEqual(win.hub.ros2_row.meter.maximum(), len(QUESTIONS) + 1)

    def test_retired_questions_only_return_for_their_original_user(self):
        keys = {"b5-playstart", "i3-stop", "i7-reset"}
        self.assertCountEqual([q.key for q in RETIRED], keys)
        self.assertTrue(keys.isdisjoint(q.key for q in QUESTIONS))
        for key in keys:
            self.settings.setValue(f"ros2/{USER}/{key}", "wrong")
        win = self.boot()
        win.go_ros2()
        page = win.ros2_page
        self.assertEqual(page.counts(), (0, len(QUESTIONS) + 3, 3))
        self.assertCountEqual(page.wrong, RETIRED)
        with mock.patch.object(win, "user", "second"):
            win.go_ros2()
            self.assertEqual(page.counts(), (0, len(QUESTIONS), 0))
            self.assertFalse(page.review.isEnabled())
        win.go_ros2()
        guikit.click(page.review)
        self.assertCountEqual(page.questions, RETIRED)
        for q in page.questions:
            self.assertIn(q.prompt, [label.text() for label in page.reading.findChildren(RichPara) if label.isVisible()])
            guikit.click(page.choices.rows[page.order.index(q.answer)])
            guikit.click(page.action)
            self.assertEqual(page.source.text(), q.source)
            guikit.click(page.action)
        guikit.click(page.done)
        self.assertFalse(page.review.isEnabled())
        self.assertEqual(page.counts(), (3, len(QUESTIONS) + 3, 0))
        saved = QSettings(win.settings.fileName(), QSettings.Format.IniFormat)
        for key in keys:
            self.assertEqual(saved.value(f"ros2/{USER}/{key}"), "correct")
        for key in ("b5-replay-pose", "i3-velocity-count", "i7-init-left"):
            self.assertFalse(saved.contains(f"ros2/{USER}/{key}"))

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
            self.assertEqual(mark.call_count, 8)
            self.assertEqual(page.counts(), (7, len(QUESTIONS), 1))
            self.assertEqual(page.score, 7)
            retry = next(b for b in page.content.findChildren(QPushButton) if b.text() == "틀린 1문제 다시 풀기")
            guikit.click(retry)
            self.assertEqual(page.questions, (QUESTIONS[0],))
            guikit.click(page.top.back)
            guikit.click(page.review)
            guikit.click(page.choices.rows[page.order.index(QUESTIONS[0].answer)])
            mark.side_effect = OSError()
            guikit.click(page.action)
            self.assertEqual(page.counts(), (8, len(QUESTIONS), 0))
            guikit.click(page.top.back)
            self.assertFalse(page.review.isEnabled())
            guikit.click(page.top.back)
            self.assertEqual(win.area, "hub")
            self.assertEqual(win.hub.ros2_row.meter.value(), 8)

    def test_weekly_settings_are_local_to_user(self):
        win = self.boot()
        win.go_ros2()
        page = win.ros2_page
        guikit.click(page.tabs.buttons[TABS.index("주차별 복습")])
        self.assertEqual(len(page.lessons), 6)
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
        self.assertEqual(len(page.lessons), 9)
        self.assertIn("입문 72문제", page.summary.text())
        guikit.click(page.lessons[0])
        q = LESSONS[5].questions[0]
        page.choices.rows[page.order.index((q.answer + 1) % 4)].box.setChecked(True)
        guikit.click(page.action)
        self.assertIn("1 / 8", page.top.title.text())
        self.assertEqual(page.scroll.horizontalScrollBar().maximum(), 0)
        self.assertTrue(page.source.isVisible())
        self.assertTrue(page.action.isVisible())
        self.assertLess(page.scroll.geometry().bottom(), page.footer.geometry().top())
        self.assertLess(page.footer.geometry().bottom(), page.height())
        guikit.click(page.top.back)
        self.assertEqual(page.tabs.group.checkedId(), 1)
        self.assertIn("오답 1개", page.summary.text())
        guikit.click(page.tabs.buttons[TABS.index("주차별 복습")])
        self.assertIn("주차별 복습 34문제", page.summary.text())
        self.assertIn("오답 0개", page.summary.text())
        self.assertIn("전체 오답 1개", page.review.text())
        guikit.click(page.review)
        self.assertEqual(page.questions, (q,))

    def test_taught_units_and_direct_practice_grading(self):
        win = self.boot()
        win.go_ros2()
        page = win.ros2_page
        self.assertEqual([button.text() for button in page.tabs.buttons], TABS)
        guikit.click(page.tabs.buttons[TABS.index("입문")])
        guikit.click(page.lessons[7])
        self.assertEqual(page.questions, LESSONS[12].questions)
        for i, q in enumerate(page.questions):
            self.assertFalse(page.action.isEnabled())
            if i < 5:
                self.assertIsNone(page.entry)
                page.choices.rows[page.order.index(q.answer)].box.setChecked(True)
            else:
                self.assertIsNone(page.choices)
                self.assertEqual(page.entry.accessibleName(), q.kind + " 답안")
                self.assertFalse(page.entry.isReadOnly())
                self.assertEqual(page.entry.text(), "")
                page.entry.setText("   ")
                self.assertFalse(page.action.isEnabled())
                self.assertIsNone(page.answers[i])
                page.entry.setText("임시 오답" if i == 5 else f"  {q.answer}  ")
            self.assertTrue(page.action.isEnabled())
            self.assertFalse(page.feedback.isVisible())
            self.assertEqual(page.source.text(), "")
            guikit.click(page.action)
            self.assertEqual(page.status(q), "wrong" if i == 5 else "correct")
            self.assertEqual(page.source.text(), q.source)
            if i >= 5:
                self.assertTrue(page.entry.isReadOnly())
                self.assertIn("정답  ·  " + q.answer, [label.text() for label in page.feedback.findChildren(QLabel)])
            guikit.click(page.action)
        self.assertEqual(page.score, 7)
        guikit.click(page.retry)
        missed = LESSONS[12].questions[5]
        self.assertEqual(page.questions, (missed,))
        self.assertEqual(page.entry.text(), "")
        page.entry.setText(missed.answer)
        guikit.click(page.action)
        guikit.click(page.top.back)
        self.assertEqual(page.counts(), (8, len(QUESTIONS), 0))
        self.assertFalse(page.review.isEnabled())
        records = win.privacy.consent.collections["ros2"].snapshot(include_answers=True)
        self.assertNotIn("임시 오답", str(records))
        self.assertEqual([r["data"]["result"] for r in records
                          if r["kind"] == "answer" and r["data"]["card"] == missed.key],
                         ["stuck", "pass"])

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

    def open_exams(self):
        self.win.go_ros2()
        page = self.win.ros2_page
        self.assertEqual([b.text() for b in page.tabs.buttons], TABS)
        guikit.click(page.tabs.buttons[TABS.index("모의고사")])
        self.assertEqual([(row.title.text(), row.second.text()) for row in page.lessons],
                         [(exam.title, exam.topic) for exam in EXAMS])
        return page

    def test_shortened_exams_keep_previous_scores_and_exclude_untaught_review(self):
        prefix = f"ros2/{USER}/"
        previous = {"exams/종합 모의고사 3회": 20, "exams/종합 모의고사 4회": 0,
                    "i9-graph": "wrong", "p1-bridge": "correct", "p8-stream": "wrong",
                    "m7-i9": "wrong", "m8-p8": "wrong"}
        for key, value in previous.items():
            self.settings.setValue(prefix + key, value)
        self.settings.setValue(prefix + "i8-where", "wrong")
        win = self.boot()
        win.go_ros2()
        page = win.ros2_page
        self.assertEqual(page.counts(), (0, len(QUESTIONS), 1))
        guikit.click(page.review)
        self.assertEqual([q.key for q in page.questions], ["i8-where"])
        guikit.click(page.top.back)
        guikit.click(page.tabs.buttons[TABS.index("모의고사")])
        for row, old in zip(page.lessons[6:], (20, 0)):
            self.assertEqual(row.end.text(), "새 시험 미응시")
            self.assertIn(f"이전 시험 {old}/22", row.second.text())
        guikit.click(page.lessons[6])
        for q in page.questions:
            if q.choices:
                page.choices.rows[page.order.index(q.answer)].box.setChecked(True)
            else:
                page.entry.setText(q.answer)
            guikit.click(page.action)
        self.choose("submit")
        guikit.click(page.done)
        self.assertEqual(page.lessons[6].end.text(), "최근 제출 13/13")
        self.assertIn("이전 시험 20/22", page.lessons[6].second.text())
        self.assertEqual(page.counts(), (13, len(QUESTIONS), 1))
        saved = QSettings(win.settings.fileName(), QSettings.Format.IniFormat)
        for key, value in previous.items():
            self.assertEqual(saved.value(prefix + key, type=type(value)), value)
        with mock.patch.object(win, "user", "second"):
            self.open_exams()
            self.assertTrue(all(row.end.text() == "미응시" for row in page.lessons))
            self.assertEqual(page.counts(), (0, len(QUESTIONS), 0))

    def test_second_exam_preserves_old_wrong_answers_and_scores(self):
        prefix = "ros2/%s/" % USER
        old = {"b3-scan": "wrong", "i7-limit-edge": "wrong", "m3-async": "wrong",
               "m1-mode": "correct", "exams/기초 모의고사": 7, "exams/입문 모의고사": 0,
               "exams/종합 모의고사": 18}
        for key, value in old.items():
            self.settings.setValue(prefix + key, value)
        self.settings.sync()
        win = self.boot()
        page = self.open_exams()
        self.assertEqual([row.end.text() for row in page.lessons],
                         ["최근 제출 7/10", "최근 제출 0/14", "최근 제출 18/24"] + ["미응시"] * (len(EXAMS) - 3))
        self.assertEqual({q.key for q in page.wrong}, {"b3-scan", "i7-limit-edge", "m3-async"})
        guikit.click(page.lessons[3])
        new = page.questions[0]
        with mock.patch.object(win.privacy, "activity_mark"):
            for i, q in enumerate(page.questions):
                answer = (q.answer + 1) % 4 if i == 0 else q.answer
                page.choices.rows[page.order.index(answer)].box.setChecked(True)
                page.advance()
            self.choose("submit")
            guikit.click(page.top.back)
            self.assertEqual({q.key for q in page.wrong}, {"b3-scan", "i7-limit-edge", "m3-async", new.key})
            second_exam = next(b for b in page.lessons if b.title.text() == "기초 모의고사 2회")
            self.assertEqual(second_exam.end.text(), "최근 제출 9/10")
            guikit.click(page.review)
            self.assertCountEqual([q.key for q in page.questions], ["b3-scan", "i7-limit-edge", "m3-async", new.key])
        saved = QSettings(win.settings.fileName(), QSettings.Format.IniFormat)
        self.assertEqual(saved.value(prefix + "exams/기초 모의고사 2회", type=int), 9)
        for key, value in old.items():
            self.assertEqual(saved.value(prefix + key, type=type(value)), value)

    def test_exam_leaving_and_returning_does_not_grade(self):
        win = self.boot()
        self.settings.setValue(win.ros2_page.score_key(EXAMS[1].title), 0)
        page = self.open_exams()
        with mock.patch.object(win.privacy, "activity_mark") as mark:
            guikit.click(page.lessons[1])
            self.assertEqual(page.questions, EXAMS[1].questions)
            self.assertFalse(page.previous.isEnabled())
            self.assertTrue(page.action.isEnabled())
            guikit.click(page.choices.rows[1])
            guikit.click(page.action)
            guikit.click(page.choices.rows[2])
            order = page.order[:]
            win.go_home()
            win.go_ros2()
            guikit.click(page.top.back)
            self.choose("stay")
            self.assertEqual(page.index, 1)
            self.assertEqual(page.order, order)
            self.assertEqual(page.choices.picked(), [2])
            guikit.click(page.top.back)
            self.choose("leave")
            self.assertFalse(page.in_lesson)
            self.assertEqual(page.tabs.group.checkedId(), TABS.index("모의고사"))
            self.assertEqual(page.lessons[1].end.text(), "최근 제출 0/14")
            self.assertEqual(page.counts(), (0, len(QUESTIONS), 0))
            guikit.click(page.lessons[1])
            self.assertEqual(page.choices.picked(), [])
            self.assertEqual(page.index, 0)
            mark.assert_not_called()
            self.assertEqual(win.privacy.consent.collections["ros2"].status()["events"], 0)

    def test_exam_revise_submit_review_and_read_back(self):
        win = self.boot()
        page = self.open_exams()
        exam = EXAMS[0]
        first, second = exam.questions[:2]
        with mock.patch.object(win.privacy, "activity_mark") as mark:
            guikit.click(page.lessons[0])
            first_order = page.order[:]
            old = first_order.index((first.answer + 1) % 4)
            guikit.click(page.choices.rows[old])
            guikit.click(page.action)
            second_order = page.order[:]
            wrong = second_order.index((second.answer + 1) % 4)
            guikit.click(page.choices.rows[wrong])
            guikit.click(page.previous)
            self.assertEqual(page.order, first_order)
            self.assertEqual(page.choices.picked(), [old])
            guikit.click(page.choices.rows[page.order.index(first.answer)])
            guikit.click(page.action)
            self.assertEqual(page.order, second_order)
            self.assertEqual(page.choices.picked(), [wrong])
            for i, q in enumerate(exam.questions[1:], 1):
                if i > 1:
                    self.assertIsNone(page.answers[i])
                    guikit.click(page.choices.rows[page.order.index(q.answer)])
                self.assertFalse(page.feedback.isVisible())
                self.assertFalse(page.source.text())
                self.assertFalse(any(row.tag.text() for row in page.choices.rows))
                self.assertNotIn(q.explanation, [label.text() for label in page.content.findChildren(QLabel)])
                if i < len(exam.questions) - 1:
                    self.assertEqual(page.action.text(), "다음 문제")
                    guikit.click(page.action)
            mark.assert_not_called()
            self.assertEqual(page.counts(), (0, len(QUESTIONS), 0))
            self.assertFalse(any(key.startswith("ros2/") for key in self.settings.allKeys()))
            self.assertEqual(page.action.text(), "제출하고 채점")
            guikit.click(page.action)
            mark.assert_not_called()
            self.choose("submit")
            mark.assert_called_once_with()
            self.assertEqual(page.score, 9)
            self.assertEqual(page.counts(), (9, len(QUESTIONS), 1))
            self.assertFalse(page.footer.isVisible())
            from gui.ai_mock import LessonTable
            table = page.body.itemAt(0).widget().findChild(LessonTable)
            self.assertTrue(table.isVisible())
            self.assertEqual(len(table.rows), 5)
            self.assertEqual(sum(int(row.end.text().split()[0]) for row in table.rows), page.score)
            for i, q in enumerate(exam.questions, 1):
                card = page.body.itemAt(i).widget()
                labels = [label.text() for label in card.findChildren(QLabel) if label.isVisible()]
                answer = (q.answer + 1) % 4 if q is second else q.answer
                for text in (q.prompt, "내 답  ·  " + q.choices[answer], "정답  ·  " + q.choices[q.answer],
                             q.explanation, "출처  ·  " + q.source):
                    self.assertIn(text, labels)
            retry = next(b for b in page.content.findChildren(QPushButton) if b.text() == "틀린 1문제 다시 풀기")
            guikit.click(retry)
            self.assertEqual(page.questions, (second,))
            self.assertFalse(page.previous.isVisible())
            self.assertEqual(page.action.text(), "정답 확인")
            guikit.click(page.top.back)
            self.assertEqual(page.wrong, (second,))
            guikit.click(page.review)
            self.assertEqual(page.questions, (second,))
            guikit.click(page.choices.rows[page.order.index(second.answer)])
            guikit.click(page.action)
            guikit.click(page.top.back)
            self.assertFalse(page.review.isEnabled())
            self.assertEqual(page.counts(), (10, len(QUESTIONS), 0))
            self.assertEqual(mark.call_count, 2)
        copy = QSettings(win.settings.fileName(), QSettings.Format.IniFormat)
        self.assertEqual(copy.value(page.score_key(exam.title), type=int), 9)
        self.assertEqual(copy.value(page.key(second)), "correct")
        stored = win.privacy.consent.collections["ros2"].snapshot(include_answers=True)
        recorded = [r["data"] for r in stored if r["kind"] == "mock_answer"]
        self.assertEqual(len(recorded), 10)
        self.assertEqual(len({r["try"] for r in recorded}), 1)
        self.assertEqual([r["result"] for r in recorded], ["pass", "stuck"] + ["pass"]*8)
        self.assertEqual(stored[-1]["data"]["mode"], "review")
        self.assertFalse(stored[-1]["data"]["first_in_set"])
        self.assertEqual(stored[-1]["data"]["again"], 1)
        self.assertEqual(stored[-1]["data"]["card"], second.key)
        self.assertEqual(stored[-1]["data"]["result"], "pass")
        self.assertEqual([row.end.text() for row in page.lessons], ["최근 제출 9/10"] + ["미응시"] * (len(EXAMS) - 1))
        with mock.patch.object(win, "user", "second"):
            self.open_exams()
            self.assertTrue(all(row.end.text() == "미응시" for row in page.lessons))
            self.assertEqual(page.counts(), (0, len(QUESTIONS), 0))

    def answer(self, page, q):
        if q.choices:
            page.choices.rows[page.order.index(q.answer)].box.setChecked(True)
        else:
            page.entry.setText(q.answer)

    def test_exam_questions_can_be_skipped_and_filled_in_before_submitting(self):
        win = self.boot()
        page = self.open_exams()
        exam = EXAMS[6]
        store = win.privacy.consent.collections["ros2"]
        third, last = exam.questions[2], exam.questions[-1]
        self.assertEqual([bool(exam.questions[n].choices) for n in (0, 2, -1)], [False, True, True])
        guikit.click(page.lessons[6])
        for number, q in enumerate(exam.questions, 1):
            self.assertTrue(page.action.isEnabled())
            if number not in (1, 3, 13):
                self.answer(page, q)
            guikit.click(page.action)
        self.assertEqual(win.dialog.text.text(), "모의고사를 제출하고 결과를 확인합니다.\n비운 문제가 3개 있습니다(1, 3, 13번).\n"
                                                 "지금 제출하면 비운 문제는 오답으로 처리합니다.")
        self.assertEqual(win.dialog.buttons["blank"].objectName(), "primary")
        self.choose("blank")
        self.assertEqual((page.index, page.entry.text()), (0, ""))
        self.assertIsNotNone(page.attempt.started)
        self.answer(page, exam.questions[0])
        for index, text in ((2, "다음 비운 문제"), (12, "제출하고 채점")):
            guikit.click(page.action)
            self.assertEqual((page.index, page.action.text()), (index, text))
        guikit.click(page.action)
        self.assertIn("비운 문제가 2개 있습니다(3, 13번).", win.dialog.text.text())
        self.choose("stay")
        guikit.click(page.previous)
        self.assertEqual((page.index, page.action.text()), (11, "다음 문제"))
        guikit.click(page.action)
        self.assertEqual((page.index, page.action.text()), (12, "제출하고 채점"))
        self.assertFalse(any(key.startswith("ros2/") for key in self.settings.allKeys()))
        self.assertEqual(store.status()["events"], 0)
        guikit.click(page.action)
        self.choose("submit")
        self.assertEqual((page.score, page.missed), (11, (third, last)))
        self.assertEqual(page.retry.text(), "틀리거나 비운 2문제 다시 풀기")
        for number, q in ((3, third), (13, last)):
            labels = {label.text(): label for label in page.body.itemAt(number).widget().findChildren(QLabel) if label.isVisible()}
            self.assertEqual(labels["%d번  ·  비움" % number].property("tone"), "secondary")
            self.assertIn("정답  ·  " + q.choices[q.answer], labels)
            self.assertFalse(any(text.startswith("내 답") for text in labels))
        grades = [r["data"] for r in store.snapshot(include_answers=True) if r["kind"] == "mock_answer"]
        self.assertEqual([grade["position"] for grade in grades], [1, 2, *range(4, 13)])
        self.assertEqual({grade["result"] for grade in grades}, {"pass"})
        self.assertEqual((store.missed, store.error), (0, ""))
        guikit.click(page.retry)
        self.assertEqual(page.questions, (third, last))
        self.assertFalse(page.action.isEnabled())
        guikit.click(page.top.back)
        self.assertEqual(page.wrong, (third, last))
        self.assertEqual(page.lessons[6].end.text(), "최근 제출 11/13")

    def test_double_click_does_not_pass_over_an_unanswered_question(self):
        win = self.boot()
        page = self.open_exams()
        left = Qt.MouseButton.LeftButton

        def double_click():
            QTest.mouseClick(page.action, left)
            QTest.mouseDClick(page.action, left)
            QTest.mouseRelease(page.action, left)
            guikit.pump()

        guikit.click(page.lessons[0])
        self.answer(page, page.questions[0])
        double_click()
        self.assertEqual(page.index, 1)
        self.answer(page, page.questions[1])
        guikit.click(page.previous)
        double_click()  # 이미 답한 문제는 빠르게 넘길 수 있음
        self.assertEqual(page.index, 2)
        while page.index < 8:
            page.action.click()
        double_click()
        self.assertEqual(page.index, 9)
        self.assertIsNone(win.dialog)
        self.assertEqual(page.action.text(), "제출하고 채점")

    def test_staying_after_going_to_skipped_questions_opens_every_question_again(self):
        win = self.boot()
        page = self.open_exams()
        for close in (lambda: self.choose("stay"), lambda: QTest.keyClick(win.dialog, Qt.Key.Key_Escape)):
            guikit.click(page.lessons[0])
            for q in page.questions:
                if page.index:
                    self.answer(page, q)
                page.action.click()
            self.choose("blank")
            self.assertEqual((page.index, page.action.text()), (0, "제출하고 채점"))
            choices = page.choices
            guikit.click(page.action)
            close()
            guikit.pump()
            self.assertEqual((page.index, page.action.text()), (0, "다음 문제"))
            self.assertIs(page.choices, choices)
            self.assertIsNotNone(page.attempt.started)
            for index in range(1, 10):
                page.action.click()
                self.assertEqual(page.index, index)
            page.action.click()
            self.choose("blank")
            guikit.click(page.top.back)
            self.choose("leave")
        guikit.click(page.lessons[1])
        self.assertEqual(page.action.text(), "다음 문제")

    def test_exam_submitted_without_any_answer_is_not_counted_as_study(self):
        win = self.boot()
        page = self.open_exams()
        exam = EXAMS[6]
        store = win.privacy.consent.collections["ros2"]
        guikit.click(page.lessons[6])
        with mock.patch.object(win.privacy, "activity_mark") as mark:
            for _ in exam.questions:
                page.action.click()
            self.choose("submit")
            mark.assert_not_called()
        self.assertEqual((page.score, page.missed), (0, exam.questions))
        self.assertEqual((store.status()["events"], store.missed, store.error), (0, 0, ""))
        guikit.click(page.done)
        self.assertEqual(page.wrong, exam.questions)
        self.assertEqual(page.lessons[6].end.text(), "최근 제출 0/13")

    def skip_whole_exam(self):
        """가장 작은 창과 가장 큰 글자에서 30문제를 모두 비우고 제출 창을 띄움."""
        self.addCleanup(theme.set_text, theme.state["text"])
        win = self.boot()
        win.resize(760, 480)
        win.set_text("larger")
        page = self.open_exams()
        guikit.click(page.lessons[8])
        for _ in page.questions:
            page.action.click()
        guikit.pump()
        return win, page

    def buttons_fit(self, holder, buttons):
        from PyQt6.QtCore import QPoint, QRect

        spots = [QRect(button.mapTo(holder, QPoint()), button.size()) for button in buttons]
        for button, spot in zip(buttons, spots):
            self.assertGreaterEqual(button.width(), button.sizeHint().width(), button.text())
            self.assertTrue(holder.rect().contains(spot), button.text())
        self.assertFalse(any(a.intersects(b) for n, a in enumerate(spots) for b in spots[:n]))

    def test_submit_dialog_shows_every_skipped_number_in_the_smallest_window(self):
        win, page = self.skip_whole_exam()
        dialog = win.dialog
        if win.screen().availableGeometry().width() < win.width():
            self.skipTest("가상 화면이 창보다 작으면 제출 창도 화면에 맞춰 줄어듦")
        self.assertIn("비운 문제가 30개 있습니다(%s번)." % ", ".join(str(n) for n in range(1, 31)), dialog.text.text())
        self.assertLessEqual(dialog.width(), win.width())
        self.assertLessEqual(dialog.height(), win.height())
        self.assertGreaterEqual(dialog.text.height(), dialog.text.heightForWidth(dialog.text.width()))
        self.assertEqual(dialog.shell.scroll.horizontalScrollBar().maximum(), 0)
        self.assertEqual(dialog.shell.scroll.verticalScrollBar().maximum(), 0)
        self.buttons_fit(dialog, list(dialog.buttons.values()))

    def test_results_with_skipped_questions_fit_the_smallest_window(self):
        win, page = self.skip_whole_exam()
        self.choose("submit")
        guikit.pump()
        self.assertEqual(page.retry.text(), "틀리거나 비운 30문제 다시 풀기")
        self.assertEqual(page.scroll.horizontalScrollBar().maximum(), 0)
        self.buttons_fit(page, [page.done, page.retry])

    def test_multiline_question_keeps_the_input_visible_while_scrolling(self):
        self.addCleanup(theme.set_text, theme.state["text"])
        win = self.boot()
        win.resize(900, 650)
        win.set_text("larger")
        win.go_ros2()
        page = win.ros2_page
        question = EXAMS[7].questions[11]
        page.start("코드 읽기", (question,), exam=True)
        guikit.pump()
        self.assertTrue(page.entry.isVisible())
        self.assertIn("        errors += 1", [line.text() for line in page.reading.findChild(CodeLines).labels])
        top = page.entry.mapTo(page.content, page.entry.rect().topLeft()).y()
        self.assertGreater(top, page.scroll.geometry().bottom())
        self.assertLessEqual(top + page.entry.height(), page.footer.y())
        bar = page.scroll.verticalScrollBar()
        bar.setValue(bar.maximum())
        guikit.pump()
        self.assertEqual(top, page.entry.mapTo(page.content, page.entry.rect().topLeft()).y())

    def test_code_in_the_stem_uses_a_code_box_that_fits_the_small_window(self):
        self.addCleanup(theme.set_mode, theme.state["mode"])
        self.addCleanup(theme.set_text, theme.state["text"])
        win = self.boot()
        win.resize(900, 650)
        win.set_text("larger")
        win.go_ros2()
        page = win.ros2_page
        for q in (q for q in QUESTIONS + RETIRED + tuple(PREVIOUS_QUESTIONS.values()) if "\n" in q.prompt):
            with self.subTest(key=q.key):
                page.start("코드 읽기", (q,))
                guikit.pump(1)
                box = page.reading.findChild(CodeLines)
                stem, code = q.prompt.split("\n", 1)
                self.assertEqual(page.reading.findChild(RichPara).text(), stem)
                self.assertEqual("\n".join(line.text() for line in box.labels), code.strip("\n").replace("`", ""))
                self.assertEqual(page.scroll.horizontalScrollBar().maximum(), 0)
                for line in box.labels:
                    self.assertGreaterEqual(line.width(), line.sizeHint().width(), line.text())
        code = page.reading.findChild(CodeLines)
        for size in ("normal", "larger"):
            win.set_text(size)
            guikit.pump()
            self.assertEqual(code.labels[0].height(), theme.TYPE["learn_code"][1])

    def test_focus_stays_on_the_question_and_tab_goes_to_the_answer(self):
        win = self.boot()
        win.go_ros2()
        page = win.ros2_page
        lesson = LESSONS[12]
        page.start(lesson.title, lesson.questions[3:7])
        for q in page.questions:
            with self.subTest(key=q.key):
                guikit.pump()
                answers = page.choices.rows if q.choices else [page.entry]
                self.assertIs(QApplication.focusWidget(), page if q.choices else page.entry)
                page.top.back.setFocus()
                for widget in answers:
                    QTest.keyClick(QApplication.focusWidget(), Qt.Key.Key_Tab)
                    self.assertIs(QApplication.focusWidget(), widget)
                if q.choices:
                    QTest.keyClick(answers[-1], Qt.Key.Key_Space)
                else:
                    page.entry.setText("틀린 답")
                QTest.keyClick(answers[-1], Qt.Key.Key_Tab)
                self.assertIs(QApplication.focusWidget(), page.action)
                QTest.keyClick(page.action, Qt.Key.Key_Space)
                guikit.pump()
                self.assertTrue(page.graded)
                self.assertIs(QApplication.focusWidget(), page.action)
                QTest.keyClick(page.action, Qt.Key.Key_Space)
        guikit.pump()
        self.assertTrue(page.result_bar.isVisible())
        self.assertIs(QApplication.focusWidget(), page.done)
        QTest.keyClick(page.done, Qt.Key.Key_Space)
        guikit.pump()
        self.assertFalse(page.in_lesson)
        self.assertIs(QApplication.focusWidget(), page)
        page.tabs.buttons[1].setFocus()
        QTest.keyClick(page.tabs.buttons[1], Qt.Key.Key_Space)
        self.assertEqual(page.tabs.group.checkedId(), 1)
        self.assertIs(QApplication.focusWidget(), page.tabs.buttons[1])

    def test_fast_second_click_on_next_does_not_submit_the_exam(self):
        win = self.boot()
        page = self.open_exams()
        exam = EXAMS[0]
        guikit.click(page.lessons[0])
        for q in exam.questions:
            page.choices.rows[page.order.index(q.answer)].box.setChecked(True)
            if page.index + 1 < len(exam.questions):
                page.action.click()
        guikit.click(page.previous)
        guikit.pump()
        spot = page.action.mapTo(win, page.action.rect().center())
        for _ in range(2):  # 같은 자리를 잇달아 누름
            target = win.childAt(spot)
            QTest.mouseClick(target, Qt.MouseButton.LeftButton, pos=target.mapFrom(win, spot))
            guikit.pump()
        self.assertEqual(page.index, len(exam.questions) - 1)
        self.assertTrue(page.exam)
        self.assertFalse(self.settings.contains(page.score_key(exam.title)))
        self.assertIsNone(page.attempt.started)
        self.choose("stay")
        self.assertIsNotNone(page.attempt.started)
        self.assertEqual(page.choices.picked(), [page.order.index(exam.questions[-1].answer)])
        guikit.click(page.action)
        QTest.keyClick(win.dialog, Qt.Key.Key_Escape)
        self.assertTrue(page.exam)
        self.assertIsNotNone(page.attempt.started)
        guikit.click(page.action)
        self.choose("submit")
        self.assertFalse(page.exam)
        self.assertEqual(self.settings.value(page.score_key(exam.title), type=int), len(exam.questions))

    def test_typed_answer_is_graded_in_the_same_order_as_ai_practice(self):
        self.addCleanup(theme.set_text, theme.state["text"])
        win = self.boot()
        win.go_ros2()
        page = win.ros2_page
        q = next(q for q in LESSONS[13].questions if not q.choices)
        for answer, word, tone in (("틀린 답", "틀렸습니다.", "danger"), (q.answer, "맞았습니다.", "success")):
            with self.subTest(word=word):
                page.start("입문 9차시", (q,))
                guikit.pump()
                gap = page.footer.y() - page.entry.mapTo(page.content, page.entry.rect().bottomLeft()).y() - 1
                self.assertGreaterEqual(gap, theme.GAP["detail"])
                font = page.entry.font().pixelSize()
                page.entry.setText(answer)
                guikit.click(page.action)
                shown = [page.feedback_box.itemAt(i).widget() for i in range(page.feedback_box.count())]
                self.assertEqual([w.text() for w in shown], [word, "정답  ·  " + q.answer, q.explanation])
                self.assertEqual([w.property("role") for w in shown], ["headline", "learn_caption", "learn_body"])
                self.assertEqual((page.entry.property("tone"), page.entry.isReadOnly()), (tone, True))
                left = [w.mapTo(page.content, w.rect().topLeft()).x() for w in (page.reading, page.entry, page.source)]
                self.assertEqual(len(set(left)), 1, left)
                self.assertEqual(page.entry.font().pixelSize(), font)

    def test_verdict_is_visible_even_when_the_explanation_is_longer_than_the_window(self):
        self.addCleanup(theme.set_text, theme.state["text"])
        win = self.boot()
        win.resize(760, 480)
        win.set_text("larger")
        win.go_ros2()
        page = win.ros2_page
        longest = sorted((q for q in QUESTIONS if q.choices), key=lambda q: -len(q.explanation))[:4]
        for q in longest:
            with self.subTest(key=q.key):
                page.start("복습", (q,))
                page.choices.rows[0].box.setChecked(True)
                guikit.pump()
                page.action.click()
                guikit.pump()
                verdict = page.feedback_box.itemAt(0).widget()
                top = verdict.mapTo(page.scroll.viewport(), verdict.rect().topLeft()).y()
                self.assertGreaterEqual(top, 0)
                self.assertLessEqual(top + verdict.height(), page.scroll.viewport().height())

    def test_no_question_needs_sideways_scrolling_in_the_smallest_window(self):
        self.addCleanup(theme.set_text, theme.state["text"])
        win = self.boot()
        win.resize(760, 480)
        win.set_text("larger")
        win.go_ros2()
        page = win.ros2_page
        for q in (q for q in QUESTIONS if "\n" in q.prompt):
            with self.subTest(key=q.key):
                page.start("코드 읽기", (q,))
                guikit.pump(1)
                self.assertEqual(page.scroll.horizontalScrollBar().maximum(), 0)

    def test_source_uses_the_free_width_beside_the_button(self):
        from PyQt6.QtCore import QPoint
        from PyQt6.QtWidgets import QBoxLayout

        self.addCleanup(theme.set_text, theme.state["text"])
        win = self.boot()
        win.go_ros2()
        page = win.ros2_page
        bank = [q for lesson in LESSONS + EXAMS for q in lesson.questions if q.choices]
        longest = max(bank, key=lambda q: len(q.source))
        usual = sorted(bank, key=lambda q: len(q.source))[len(bank) * 3 // 4]
        # 큰 글자로 넓은 창에서 채점한 뒤 창을 줄이는 순서도 봄. 넓을 때의 폭이 남으면 막대가 두 줄 배치로 바뀜.
        # 윈도우 검사(tools/check_release.py)는 테스트가 끝났을 때 창이 화면 안에 있어야 통과하므로 작은 창으로 끝냄.
        for q, sizes in ((longest, ((1280, 800, "normal"), (1280, 800, "larger"), (760, 480, "larger"), (1280, 800, "larger"))),
                         (usual, ((1280, 800, "normal"), (900, 650, "larger"), (760, 480, "larger")))):
            win.resize(1280, 800)
            page.start("확인", (q,))
            page.choices.rows[0].box.setChecked(True)
            guikit.click(page.action)
            for width, height, size in sizes:
                with self.subTest(source=q.source, width=width, size=size):
                    win.set_text(size)
                    guikit.pump()
                    win.resize(width, height)
                    guikit.pump()
                    self.assertEqual((win.width(), page.source.text()), (width, q.source))
                    line = page.source.fontMetrics().lineSpacing()
                    if width > 760 or q is usual:
                        self.assertLess(page.source.height(), 1.6 * line)
                    self.assertEqual(page.footer.row.direction(), QBoxLayout.Direction.LeftToRight)
                    self.assertGreaterEqual(page.source.height(), page.source.heightForWidth(page.source.width()))
                    edge = page.source.mapTo(page.footer, QPoint(page.source.width(), 0)).x()
                    self.assertLessEqual(edge, page.action.mapTo(page.footer, QPoint()).x() - theme.GAP["detail"])

    def test_topic_names_stay_with_their_leading_slash(self):
        from PyQt6.QtGui import QFontMetricsF, QTextDocument

        label = rich("노드 목록에 `/ros_gz_bridge`가 없고 `source /opt/ros/jazzy/setup.bash`와 `~/lab`은 남아 있습니다.")
        doc = QTextDocument()
        doc.setDefaultFont(label.font())
        doc.setHtml(QLabel.text(label))
        for width in range(150, 700, 5):
            doc.setTextWidth(width)
            doc.size()
            block = doc.begin()
            lines = [block.layout().lineAt(i) for i in range(block.layout().lineCount())]
            for line in lines[:-1]:
                text = block.text()[line.textStart():line.textStart() + line.textLength()].replace("\u2060", "")
                self.assertFalse(text.endswith((" /", "에 /", "~/")) or text == "/", (width, text))
        code = QFontMetricsF(theme.code_font())
        self.assertEqual(code.horizontalAdvance("/\u2060scan"), code.horizontalAdvance("/scan"))
        self.assertEqual(label.text().count("\u2060"), 0)

    def test_typed_and_chosen_answers_have_the_same_line_height_in_exam_results(self):
        win = self.boot()
        win.go_ros2()
        page = win.ros2_page
        chosen, typed = (next(q for q in EXAMS[8].questions if bool(q.choices) is wanted and "`" not in "".join(q.choices))
                         for wanted in (True, False))
        page.start("확인", (chosen, typed), exam=True)
        page.choices.rows[page.order.index(chosen.answer)].box.setChecked(True)
        guikit.click(page.action)
        page.entry.setText("<b>`틀린` 답</b>")
        guikit.click(page.action)
        self.choose("submit")
        guikit.pump()
        lines = [label for label in page.content.findChildren(QLabel) if label.text().startswith(("내 답  ·  ", "정답  ·  "))]
        self.assertEqual([label.text() for label in lines],
                         ["내 답  ·  " + chosen.choices[chosen.answer], "정답  ·  " + chosen.choices[chosen.answer],
                          "내 답  ·  <b>`틀린` 답</b>", "정답  ·  " + typed.answer])
        self.assertEqual(len({label.height() for label in lines}), 1, [label.height() for label in lines])
        self.assertIn("&lt;b&gt;`틀린` 답&lt;/b&gt;", QLabel.text(lines[2]))

    def test_tab_names_fit_the_smallest_window_and_share_a_wide_one_equally(self):
        self.addCleanup(theme.set_text, theme.state["text"])
        win = self.boot()
        win.go_ros2()
        tabs = win.ros2_page.tabs.buttons
        for size in ("normal", "large", "larger"):
            win.set_text(size)
            win.resize(1280, 800)
            guikit.pump()
            widths = [tab.width() for tab in tabs]
            self.assertLessEqual(max(widths) - min(widths), 1, widths)
            win.resize(760, 480)  # Windows 배율 1.5 에서도 화면 안에 들어가는 크기로 끝냄(tools/check_release.py)
            guikit.pump()
            for tab in tabs:
                with self.subTest(size=size, tab=tab.text()):
                    self.assertGreaterEqual(tab.width(), tab.sizeHint().width())

    def test_selected_course_tab_is_readable_in_both_themes(self):
        import re
        from tests.test_gui_kit import contrast

        self.addCleanup(theme.set_mode, theme.state["mode"])
        win = self.boot()
        win.go_ros2()
        for scheme in ("light", "dark"):
            with self.subTest(scheme=scheme):
                win.set_theme(scheme)
                back, ink = re.search(r"tab:checked \{ background: (#\w+); color: (#\w+)",
                                      win.ros2_page.tabs.styleSheet()).groups()
                self.assertGreaterEqual(contrast(ink, back), 4.5)

    def test_unsubmitted_text_does_not_follow_an_account_switch(self):
        win = self.boot()
        page = self.open_exams()
        self.assertEqual(len(page.lessons), len(EXAMS))

        def open_first_entry():
            guikit.click(page.lessons[7])
            self.assertEqual(page.questions, EXAMS[7].questions)
            for i, q in enumerate(page.questions):
                if not q.choices:
                    self.assertEqual(page.entry.text(), "")
                    self.assertIsNone(page.answers[i])
                    return
                page.choices.rows[0].box.setChecked(True)
                guikit.click(page.action)
            self.fail("종합 4회에 직접 입력 문항이 없습니다.")

        open_first_entry()
        page.entry.setText("제출 전 답안")
        win.go_home()
        win.go_ros2()
        self.assertEqual(page.entry.text(), "제출 전 답안")
        with mock.patch.object(win, "user", "second"):
            self.open_exams()
            self.assertFalse(page.in_lesson)
            open_first_entry()
            self.assertEqual(page.counts(), (0, len(QUESTIONS), 0))
        self.open_exams()
        self.assertEqual(page.lessons[7].end.text(), "미응시")
        self.assertEqual(page.counts(), (0, len(QUESTIONS), 0))
        self.assertEqual(win.privacy.consent.collections["ros2"].status()["events"], 0)
        self.assertFalse(any(key.startswith("ros2/") for key in self.settings.allKeys()))

    def test_mixed_exam_restores_text_and_grades_only_on_submit(self):
        from gui.ai_mock import LessonTable

        win = self.boot()
        page = self.open_exams()
        self.assertEqual(len(page.lessons), len(EXAMS))
        self.assertIn("총 258문제", page.summary.text())
        exam = EXAMS[6]
        store = win.privacy.consent.collections["ros2"]
        old_scores = [7, 0, 18, 9, 13, 24]
        for old, score in zip(EXAMS[:6], old_scores):
            self.settings.setValue(page.score_key(old.title), score)
        guikit.click(page.lessons[6])
        self.assertEqual(page.questions, exam.questions)
        written = next(i for i, q in enumerate(exam.questions) if not q.choices)
        missed = exam.questions[written]
        wrong = "직접 쓴 오답"
        for i, q in enumerate(exam.questions):
            self.assertIsNone(page.answers[i])
            if q.choices:
                page.choices.rows[page.order.index(q.answer)].box.setChecked(True)
                self.assertFalse(any(row.tag.text() for row in page.choices.rows))
            else:
                self.assertEqual(page.entry.text(), "")
                self.assertFalse(page.entry.isReadOnly())
                page.entry.setText(f"  {q.answer}  ")
                if i == written:
                    if i:
                        guikit.click(page.previous)
                        guikit.click(page.action)
                    else:
                        guikit.click(page.action)
                        guikit.click(page.previous)
                    self.assertEqual(page.index, i)
                    self.assertEqual(page.entry.text(), f"  {q.answer}  ")
                    page.entry.setText("   ")
                    self.assertIsNone(page.answers[i])
                    self.assertTrue(page.action.isEnabled())
                    page.entry.setText(wrong)
            self.assertTrue(page.action.isEnabled())
            self.assertFalse(page.feedback.isVisible())
            self.assertFalse(page.source.text())
            labels = [label.text() for label in page.reading.findChildren(QLabel) if label.isVisible()]
            self.assertNotIn(q.explanation, labels)
            self.assertFalse(any(text.startswith(("정답  ·  ", "내 답  ·  ", "출처  ·  ")) for text in labels))
            if i < len(exam.questions) - 1:
                self.assertEqual(page.action.text(), "다음 문제")
                guikit.click(page.action)
        self.assertEqual(page.action.text(), "제출하고 채점")
        self.assertFalse(self.settings.contains(page.score_key(exam.title)))
        self.assertEqual(page.counts(), (0, len(QUESTIONS), 0))
        self.assertEqual(store.status()["events"], 0)
        guikit.click(page.action)
        self.choose("submit")
        self.assertEqual(page.score, 12)
        self.assertEqual(page.missed, (missed,))
        self.assertEqual(page.counts(), (12, len(QUESTIONS), 1))
        table = page.body.itemAt(0).widget().findChild(LessonTable)
        self.assertCountEqual([row.accessibleName() for row in table.rows], UNITS[:13])
        card = page.body.itemAt(written + 1).widget()
        labels = [label.text() for label in card.findChildren(QLabel) if label.isVisible()]
        for text in ("내 답  ·  " + wrong, "정답  ·  " + missed.answer, missed.explanation, "출처  ·  " + missed.source):
            self.assertIn(text, labels)
        events = store.snapshot(include_answers=True)
        self.assertNotIn(wrong, str(events))
        grades = [r["data"] for r in events if r["kind"] == "mock_answer"]
        self.assertEqual([grade["card"] for grade in grades], [q.key for q in exam.questions])
        self.assertEqual(grades[written]["result"], "stuck")
        guikit.click(page.retry)
        self.assertEqual(page.questions, (missed,))
        self.assertEqual(page.entry.text(), "")
        page.entry.setText(missed.answer)
        guikit.click(page.action)
        guikit.click(page.top.back)
        self.assertFalse(page.review.isEnabled())
        self.assertEqual(page.counts(), (13, len(QUESTIONS), 0))
        saved = QSettings(win.settings.fileName(), QSettings.Format.IniFormat)
        self.assertEqual(saved.value(page.key(missed)), "correct")
        self.assertNotIn(wrong, str([saved.value(key) for key in saved.allKeys() if key.startswith("ros2/")]))
        for row, item, score in zip(page.lessons, EXAMS, old_scores + [12]):
            self.assertEqual(row.end.text(), f"최근 제출 {score}/{len(item.questions)}")
            self.assertEqual(saved.value(page.score_key(item.title), type=int), score)
        self.assertEqual(page.lessons[7].end.text(), "미응시")
        with mock.patch.object(win, "user", "second"):
            self.open_exams()
            self.assertTrue(all(row.end.text() == "미응시" for row in page.lessons))
            self.assertEqual(page.counts(), (0, len(QUESTIONS), 0))

    def test_new_lessons_and_rounds_keep_previous_scores_and_wrong_answers(self):
        from gui.ai_mock import LessonTable

        prefix = f"ros2/{USER}/"
        scores = [7, 0, 18, 9, 13, 24, 12, 13]
        records = {"i8-where": "wrong", "m7-i8": "wrong", "b1-pid-v2": "correct", "i9-graph": "wrong", "m8-p1": "wrong"}
        for exam, score in zip(EXAMS, scores):
            self.settings.setValue(f"{prefix}exams/{exam.title}", score)
        for key, value in records.items():
            self.settings.setValue(prefix + key, value)
        win = self.boot()
        page = self.open_exams()
        before = [f"최근 제출 {score}/{len(exam.questions)}" for exam, score in zip(EXAMS, scores)]
        self.assertEqual([row.end.text() for row in page.lessons], before + ["미응시"] * 5)
        self.assertEqual({q.key for q in page.wrong}, {"i8-where", "m7-i8"})
        guikit.click(page.tabs.buttons[TABS.index("실습")])
        self.assertEqual([row.title.text() for row in page.lessons],
                         [f"{item.title}  ·  {item.topic}" for item in LESSONS[14:20]])
        self.assertIn("실습 48문제", page.summary.text())
        guikit.click(page.tabs.buttons[TABS.index("모의고사")])
        guikit.click(page.lessons[8])
        exam = EXAMS[8]
        self.assertEqual(page.questions, exam.questions)
        missed = next(q for q in reversed(exam.questions) if q.choices)
        for q in exam.questions:
            if q.choices:
                answer = (q.answer + 1) % 4 if q is missed else q.answer
                page.choices.rows[page.order.index(answer)].box.setChecked(True)
            else:
                page.entry.setText(q.answer)
            page.action.click()
            guikit.pump(1)
        self.choose("submit")
        self.assertEqual(page.score, 29)
        table = page.body.itemAt(0).widget().findChild(LessonTable)
        self.assertEqual([row.accessibleName() for row in table.rows], UNITS[:15])
        guikit.click(page.done)
        self.assertEqual([row.end.text() for row in page.lessons], before + ["최근 제출 29/30"] + ["미응시"] * 4)
        self.assertEqual({q.key for q in page.wrong}, {"i8-where", "m7-i8", missed.key})
        saved = QSettings(win.settings.fileName(), QSettings.Format.IniFormat)
        for exam, score in zip(EXAMS, scores):
            self.assertEqual(saved.value(f"{prefix}exams/{exam.title}", type=int), score)
        for key, value in records.items():
            self.assertEqual(saved.value(prefix + key), value)

    def test_last_mixed_exam_counts_every_lesson_after_submit(self):
        from gui.ai_mock import LessonTable

        win = self.boot()
        page = self.open_exams()
        exam = EXAMS[12]
        guikit.click(page.lessons[12])
        self.assertEqual(page.questions, exam.questions)
        missed = [next(q for q in exam.questions if bool(q.choices) is kind) for kind in (True, False)]
        for q in exam.questions:
            if q.choices:
                answer = (q.answer + (q in missed)) % 4
                page.choices.rows[page.order.index(answer)].box.setChecked(True)
            else:
                page.entry.setText("틀린 답" if q in missed else q.answer)
            page.action.click()
            guikit.pump(1)
        self.choose("submit")
        self.assertEqual(page.score, len(exam.questions) - 2)
        table = page.body.itemAt(0).widget().findChild(LessonTable)
        self.assertEqual([row.accessibleName() for row in table.rows], UNITS)
        guikit.click(page.done)
        self.assertEqual({q.key for q in page.wrong}, {q.key for q in missed})
        saved = QSettings(win.settings.fileName(), QSettings.Format.IniFormat)
        self.assertEqual(saved.value(page.score_key(exam.title), type=int), len(exam.questions) - 2)

    def test_exam_small_window_and_failed_save_keep_results_readable(self):
        self.addCleanup(theme.set_mode, theme.state["mode"])
        self.addCleanup(theme.set_text, theme.state["text"])
        win = self.boot()
        win.resize(900, 650)
        win.set_text("larger")
        win.set_theme("light")
        page = self.open_exams()
        self.assertEqual((win.width(), win.height()), (900, 650))
        for tab in page.tabs.buttons:
            with self.subTest(tab=tab.text()):
                self.assertGreaterEqual(tab.width(), tab.sizeHint().width())
        guikit.click(page.lessons[2])
        previous_left = page.previous.x()
        for i, q in enumerate(EXAMS[2].questions):
            page.choices.rows[page.order.index((q.answer + 1) % 4)].box.setChecked(True)
            if i < 23:
                page.action.click()
                guikit.pump(1)
        for mode in ("dark", "light"):
            win.set_theme(mode)
            guikit.pump()
            self.assertEqual(page.action.text(), "제출하고 채점")
            self.assertEqual(page.previous.x(), previous_left)
            self.assertEqual(page.scroll.horizontalScrollBar().maximum(), 0)
            self.assertLess(page.scroll.geometry().bottom(), page.footer.geometry().top())
            self.assertLess(page.footer.geometry().bottom(), page.height())
            for button in (page.previous, page.action):
                self.assertTrue(button.isVisible())
                self.assertGreaterEqual(button.width(), button.sizeHint().width())
                self.assertTrue(page.footer.rect().contains(button.geometry()))
        with mock.patch.object(win.settings, "status", return_value=QSettings.Status.AccessError), \
                mock.patch.object(win.privacy, "activity_mark", side_effect=OSError):
            guikit.click(page.action)
            self.choose("submit")
        self.assertEqual(page.score, 0)
        self.assertTrue(any("저장하지 못했습니다" in label.text() for label in page.content.findChildren(QLabel)))
        for mode in ("dark", "light"):
            win.set_theme(mode)
            guikit.pump()
            self.assertEqual(page.scroll.horizontalScrollBar().maximum(), 0)
            self.assertGreater(page.scroll.verticalScrollBar().maximum(), 0)
            from PyQt6.QtCore import QPoint
            retry = next(b for b in page.content.findChildren(QPushButton) if "다시 풀기" in b.text())
            for value in (0, page.scroll.verticalScrollBar().maximum()):
                page.scroll.verticalScrollBar().setValue(value)
                guikit.pump()
                top = retry.mapTo(page, QPoint()).y()
                self.assertGreaterEqual(top, page.scroll.mapTo(page, QPoint()).y() + page.scroll.height())
                self.assertLessEqual(top + retry.height(), page.height())
                self.assertTrue(retry.isVisible())
                self.assertGreaterEqual(retry.width(), retry.sizeHint().width())
            labels = [label for label in page.content.findChildren(QLabel) if label.isVisible()]
            self.assertIn(EXAMS[2].questions[-1].explanation, [label.text() for label in labels])
            for label in labels:
                self.assertGreaterEqual(label.height(), label.heightForWidth(label.width()), label.text())
