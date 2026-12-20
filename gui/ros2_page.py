"""ROS 2 연습과 모의고사. 문항별 정오와 모의고사별 최근 제출 점수를 이 기기에만 보관함."""
import random

from PyQt6.QtCore import QSettings, QTimer
from PyQt6.QtWidgets import QWidget

from gui import kit
from gui.ai_learn import ChoiceList, RichPara, rich
from learning_data.collection import CollectionError
from ros2prep import EXAMS, LESSONS

QUESTIONS = tuple(q for lesson in LESSONS + EXAMS for q in lesson.questions)
GROUPS = ("기초", "입문", "주차별 복습", "모의고사")


class Ros2Page(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        kit.page(self)
        kit.dense(self)
        root = kit.box(self)
        self.top = kit.TopBar("← 학습 현황", "ROS 2 문제집", dense=True)
        self.top.back.clicked.connect(self.back)
        self.review = self.top.add_right(kit.button("", "secondary", "s"))
        self.review.clicked.connect(lambda: self.start("오답 복습", self.wrong))
        root.addWidget(self.top)
        self.tabs = kit.TabBar(GROUPS)
        self.tabs.picked.connect(self.switch_group)
        root.addWidget(self.tabs)
        self.content = QWidget()
        self.body = kit.box(self.content, (0, 24, 0, 24), 16)
        self.scroll = kit.scroll(kit.dense_column(self.content, 920))
        root.addWidget(self.scroll, 1)
        self.footer = kit.frame("bottombar")
        bottom = kit.box(self.footer, (24, 12, 24, 12), 16, horizontal=True)
        self.source = kit.para("", "caption", "secondary")
        self.previous = kit.button("이전 문제")
        self.previous.clicked.connect(self.go_previous)
        self.action = kit.button("정답 확인", "primary")
        self.action.clicked.connect(self.advance)
        bottom.addWidget(self.previous)
        bottom.addWidget(self.source, 1)
        bottom.addWidget(self.action)
        root.addWidget(self.footer)
        self.in_lesson = False
        self.exam = False
        self.owner = None

    def resume(self):
        if not self.in_lesson or self.owner != self.win.user:
            self.show_lessons()

    def key(self, question):
        return "ros2/%s/%s" % (self.win.user, question.key)

    def score_key(self, title):
        return "ros2/%s/exams/%s" % (self.win.user, title)

    def status(self, question):
        return self.win.settings.value(self.key(question), "", type=str)

    def counts(self):
        states = [self.status(q) for q in QUESTIONS]
        return states.count("correct"), len(states), states.count("wrong")

    def set_busy(self, busy, text=""):
        self.setEnabled(not busy)

    def restyle(self):
        for label in self.content.findChildren(RichPara):
            label.restyle()

    def back(self):
        if self.exam:
            self.win.ask("모의고사를 그만 풀까요?", "문제 목록으로 나가면 이번에 고른 답은 저장되지 않습니다.",
                         (("계속 풀기", "stay"), ("나가기", "leave", "danger")),
                         lambda choice: self.show_lessons() if choice == "leave" else None)
        elif self.in_lesson:
            self.show_lessons()
        else:
            self.win.go_hub()

    def clear(self, in_lesson):
        self.in_lesson = in_lesson
        self.tabs.setVisible(not in_lesson)
        self.review.setVisible(not in_lesson)
        self.footer.hide()
        self.top.back.setText("← 문제 목록" if in_lesson else "← 학습 현황")
        while self.body.count():
            widget = self.body.takeAt(0).widget()
            if widget is not None:
                widget.hide()
                widget.deleteLater()
        self.scroll.verticalScrollBar().setValue(0)

    def show_lessons(self):
        self.exam = False
        self.answers = []
        if self.owner != self.win.user:
            self.tabs.set_current(0)
        self.owner = self.win.user
        self.top.title.setText("ROS 2 문제집")
        self.wrong = tuple(q for q in QUESTIONS if self.status(q) == "wrong")
        self.review.setText("전체 오답 %d개 다시 풀기" % len(self.wrong))
        self.review.setEnabled(bool(self.wrong))
        self.switch_group(self.tabs.group.checkedId())

    def switch_group(self, index):
        self.clear(False)
        group = GROUPS[index]
        self.summary = kit.para("", "label", "secondary")
        self.body.addWidget(self.summary)
        rows = kit.RowList()
        if group == "모의고사":
            total = sum(len(item.questions) for item in EXAMS)
            self.summary.setText("모의고사 %d회  ·  총 %d문제" % (len(EXAMS), total))
            self.body.addWidget(kit.para("마지막 문제에서 제출하면 한 번에 채점합니다. 오답 복습은 제출 점수에 반영하지 않습니다."))
            for item in EXAMS:
                score = self.win.settings.value(self.score_key(item.title))
                line = "미응시" if score is None else "최근 제출 %s/%d" % (score, len(item.questions))
                row = kit.Row(item.title, item.topic, end=line, wrap=True)
                row.clicked.connect(lambda exam=item: self.start(exam.title, exam.questions, exam=True))
                rows.add(row)
        else:
            self.practice_rows(group, rows)
        self.lessons = rows.rows
        self.body.addWidget(rows)
        self.body.addWidget(kit.para("마지막 채점 결과는 이 기기에만 남습니다. 오늘 학습한 계정 수에는 포함됩니다.",
                                     "caption", "secondary"))
        self.body.addStretch()

    def practice_rows(self, group, rows):
        results = []
        for lesson in LESSONS:
            section = "주차별 복습" if lesson.title.endswith("주차") else lesson.title.split()[0]
            if section != group:
                continue
            states = [self.status(q) for q in lesson.questions]
            results.extend(states)
            line = "맞힌 문제 %d/%d" % (states.count("correct"), len(states))
            if "wrong" in states:
                line += " · 오답 %d개" % states.count("wrong")
            row = kit.Row(lesson.title + "  ·  " + lesson.topic, end=line, wrap=True)
            row.clicked.connect(lambda item=lesson: self.start(item.title, item.questions))
            rows.add(row)
        self.summary.setText("%s %d문제  ·  정답 %d개  ·  오답 %d개" %
                             (group, len(results), results.count("correct"), results.count("wrong")))

    def start(self, title, questions, *, exam=False):
        self.title, self.questions = title, questions
        self.exam = exam
        self.answers = [None] * len(questions)
        self.orders = []
        for q in questions:
            order = list(range(len(q.choices)))
            random.shuffle(order)
            self.orders.append(order)
        self.index = self.score = 0
        self.show_question()

    def show_question(self):
        self.clear(True)
        q = self.questions[self.index]
        card, box = kit.card()
        self.body.addWidget(card)
        self.body.addStretch()
        self.top.title.setText("%s   ·   %d / %d" % (self.title, self.index + 1, len(self.questions)))
        box.addWidget(rich(q.prompt, bold=True))
        self.order = self.orders[self.index]
        self.choices = ChoiceList([q.choices[i] for i in self.order])
        box.addWidget(self.choices)
        self.feedback, self.feedback_box = kit.well(spacing=8)
        box.addWidget(self.feedback)
        self.feedback.hide()
        self.source.setText("")
        self.previous.setVisible(self.exam)
        self.previous.setEnabled(self.index > 0)
        if self.exam:
            self.action.setText("제출하고 채점" if self.index + 1 == len(self.questions) else "다음 문제")
        else:
            self.action.setText("정답 확인")
        self.action.setEnabled(False)
        self.choices.changed.connect(self.remember_choice)
        answer = self.answers[self.index]
        if answer is not None:
            self.choices.rows[self.order.index(answer)].box.setChecked(True)
        self.footer.show()
        self.graded = False

    def remember_choice(self):
        picked = self.choices.picked()
        self.answers[self.index] = self.order[picked[0]] if picked else None
        self.action.setEnabled(bool(picked))

    def go_previous(self):
        if self.exam and self.index:
            self.index -= 1
            self.show_question()

    def advance(self):
        answer = self.answers[self.index]
        if answer is None:
            return
        if self.exam or self.graded:
            if self.index + 1 < len(self.questions):
                self.index += 1
                self.show_question()
            else:
                self.finish()
            return
        self.graded = True
        q = self.questions[self.index]
        correct = self.grade(q, answer)
        self.save_results(self.feedback_box)
        self.choices.set_enabled(False)
        self.choices.rows[self.order.index(q.answer)].set_tag("정답", "success")
        if not correct:
            self.choices.rows[self.order.index(answer)].set_tag("내 답", "danger")
        self.feedback_box.addWidget(kit.label("맞았습니다." if correct else "틀렸습니다.", "label",
                                              "success" if correct else "danger", True))
        self.feedback_box.addWidget(rich(q.explanation))
        self.source.setText(q.source)
        self.feedback.show()
        self.action.setText("결과 보기" if self.index + 1 == len(self.questions) else "다음 문제")
        QTimer.singleShot(0, self.reveal_feedback)

    def grade(self, q, answer):
        correct = answer == q.answer
        self.score += int(correct)
        self.win.settings.setValue(self.key(q), "correct" if correct else "wrong")
        return correct

    def save_results(self, box):
        self.win.settings.sync()
        if self.win.settings.status() != QSettings.Status.NoError:
            box.addWidget(kit.para("이 기기에 채점 결과를 저장하지 못했습니다. 저장 공간과 쓰기 권한을 확인해 주세요.",
                                   "body", "danger"))
        try:
            self.win.privacy.activity_mark()
        except (CollectionError, OSError):
            pass  # 일별 계정 집계에 실패해도 해설과 오답 복습을 계속 제공함

    def reveal_feedback(self):
        if self.in_lesson and self.graded:
            bar = self.scroll.verticalScrollBar()
            bar.setValue(bar.maximum())

    def finish(self):
        self.clear(True)
        self.top.title.setText("풀이 결과")
        card, box = kit.card()
        self.body.addWidget(card)
        if self.exam:
            for q, answer in zip(self.questions, self.answers):
                self.grade(q, answer)
            self.win.settings.setValue(self.score_key(self.title), self.score)
            self.save_results(box)
        box.addWidget(kit.label(self.title, "label", "secondary"))
        box.addWidget(kit.para("%d문제 중 %d문제를 맞혔습니다." % (len(self.questions), self.score), "headline"))
        missed = tuple(q for q, answer in zip(self.questions, self.answers) if answer != q.answer)
        if missed:
            retry = kit.button("틀린 %d문제 다시 풀기" % len(missed), "primary")
            retry.clicked.connect(lambda: self.start("오답 복습", missed))
            box.addWidget(retry)
        done = kit.button("문제 목록으로")
        done.clicked.connect(self.show_lessons)
        box.addWidget(done)
        if self.exam:
            self.exam = False
            self.exam_details()
        self.body.addStretch()

    def exam_details(self):
        for number, (q, answer) in enumerate(zip(self.questions, self.answers), 1):
            card, box = kit.card(spacing=12)
            self.body.addWidget(card)
            correct = answer == q.answer
            box.addWidget(kit.label("%d번  ·  %s" % (number, "정답" if correct else "오답"), "label",
                                    "success" if correct else "danger", True))
            box.addWidget(rich(q.prompt, bold=True))
            answers, lines = kit.well(spacing=8)
            lines.addWidget(rich("내 답  ·  " + q.choices[answer]))
            lines.addWidget(rich("정답  ·  " + q.choices[q.answer]))
            box.addWidget(answers)
            box.addWidget(rich(q.explanation))
            box.addWidget(kit.para("출처  ·  " + q.source, "caption", "secondary"))
