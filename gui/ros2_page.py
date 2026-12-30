"""ROS 2 연습과 모의고사. 오답·점수는 이 기기에 두고 연구 기록은 동의한 경우에만 별도로 저장함."""
import random

from PyQt6.QtCore import QEvent, QPoint, QSettings, QSize, Qt, QTimer
from PyQt6.QtWidgets import QLineEdit, QWidget

from gui import kit, theme
from gui.ai_home import CourseTabs
from gui.ai_learn import CARD_PAD, ChoiceList, CodeLines, RichPara, reading_column, reading_width, rich
from gui.ai_mock import LessonTable
from gui.ros2_replay import add_replay
from gui.section_browser import SectionBrowser
from gui.widgets import Para
from learning_data.collection import CollectionError
from learning_data.ros2 import Attempt
from ros2prep import EXAMS, LESSONS, PREVIOUS_EXAMS, PREVIOUS_QUESTIONS, RETIRED

QUESTIONS = tuple(q for lesson in LESSONS + EXAMS for q in lesson.questions)
GROUPS = ("기초", "입문", "실습", "주차별 복습", "모의고사")


def add_prompt(box, prompt):
    """지문 첫 줄은 글로, 그 아래 코드·명령·출력은 AI 문제와 같은 코드 상자로 넣음."""
    text, _, code = prompt.partition("\n")
    box.addWidget(rich(text, bold=True))
    if code:
        # 예전 문항 하나는 줄마다 코드 표시가 붙어 있어 떼고 보여 줌.
        box.addWidget(CodeLines("\n".join(line.strip("`") for line in code.strip("\n").split("\n"))))


class PlainPara(RichPara):
    """직접 쓰는 문제의 내 답과 정답에 씀. 줄 높이는 RichPara 와 같고 글은 HTML 이나 마크다운으로 읽지 않음."""
    def markup(self, text):
        return Para.markup(self, text)


class SourceNote(Para):
    """단추 옆에 출처를 보여 줌. sizeHint 는 글 한 줄의 폭이고, 단추 옆에 남는 폭(room)을 넘지 않음.
    Para 의 sizeHint 는 글꼴 엔진마다 달라 쓰지 않음. 같은 출처가 맥에서는 320px, FreeType(리눅스)에서는 한 줄 폭인 614px 로 나왔음.
    setMinimumWidth 로 넓히면 QLabel 이 그 폭을 기억해, 창을 줄인 뒤에도 막대가 두 줄 배치로 남음."""
    room = 0

    def sizeHint(self):
        width = min(self.room, self.fontMetrics().horizontalAdvance(self.plain) + 2)
        return QSize(width, self.heightForWidth(width)) if self.plain and width > 0 else super().sizeHint()


class Ros2Page(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        kit.page(self)
        self.setObjectName("page")
        root = kit.box(self)
        self.top = kit.TopBar("← 처음 화면", "ROS 2", plain=True, dense=True)
        self.top.back.clicked.connect(self.back)
        root.addWidget(self.top)
        header = QWidget()
        row = kit.box(header, (0, theme.GAP["detail"], 0, 0), theme.GAP["detail"])
        self.tabs = CourseTabs(GROUPS)
        self.tabs.setAccessibleName("ROS 2 학습 과정과 모의고사")
        self.tabs.picked.connect(self.switch_group)
        row.addWidget(self.tabs)
        self.browser = SectionBrowser(header=header)
        root.addWidget(self.browser, 1)
        panel = QWidget()
        listing = kit.box(panel, spacing=theme.GAP["description_content"])
        head, self.section_title, _ = kit.section("문제집")
        self.review = kit.button("", "text", "s", onbg=True)
        self.review.clicked.connect(lambda: self.start("오답 복습", self.wrong))
        head.addWidget(self.review)
        self.summary = kit.para("", "caption", "secondary")
        listing.addWidget(kit.heading(head, self.summary))
        self.books = kit.RowList(separate=True, least=72, pad=11, gap=4)
        self.exams = kit.RowList(separate=True, least=theme.CONTROL["row2"])
        listing.addWidget(self.books)
        listing.addWidget(self.exams)
        listing.addWidget(kit.para("오답 노트와 점수는 이 기기에 저장합니다. 연구 참여와 서버 보관에 모두 동의하면 "
                                   "새로 채점한 문항의 번호, 정오답, 풀이 시간을 보냅니다. 고른 보기와 직접 쓴 답은 보내지 않습니다. "
                                   "오늘 학습한 계정 수는 별도로 집계합니다.", "caption", "secondary"))
        self.browser.add_section("list", "문제집", "", panel, listed=False)
        self.browser.body.addStretch()
        self.content = QWidget()
        root.addWidget(self.content, 1)
        column = kit.box(self.content)
        self.reading = kit.dense(QWidget())
        self.body = kit.box(self.reading, spacing=theme.GAP["group"])
        self.scroll, _ = reading_column(self.reading)
        column.addWidget(self.scroll, 1)
        # 긴 코드가 위아래로 스크롤돼도 답안 입력란은 버튼 바로 위에 남겨 둠.
        self.answer_row = QWidget()
        self.answer_box = kit.box(self.answer_row, (kit.DENSE_MARGIN, theme.GAP["detail"], kit.DENSE_MARGIN, theme.GAP["detail"]))
        self.answer_row.hide()
        self.entry = None
        column.addWidget(self.answer_row)
        self.footer = kit.BottomBar(dense=True)
        _, top, right, bottom = self.footer.row.getContentsMargins()
        self.footer.row.setContentsMargins(kit.DENSE_MARGIN, top, right, bottom)  # 왼쪽에 글자 단추 대신 출처가 있어, 출처의 왼쪽 끝을 위 카드에 맞춤
        self.source = kit.typed(SourceNote(line=theme.TYPE["caption"][1], font=theme.font("caption")), "caption")
        self.source.setProperty("tone", "secondary")
        self.footer.add_tool(self.source)
        self.previous = self.footer.add_action(kit.button("이전 문제", "secondary", "m"))
        self.previous.clicked.connect(self.go_previous)
        self.action = self.footer.add_action(kit.button("정답 확인", "primary", "m"))
        self.action.clicked.connect(self.advance)
        self.action.installEventFilter(self)
        column.addWidget(self.footer)
        self.result_bar = kit.BottomBar(dense=True)
        self.done = self.result_bar.add_action(kit.button("문제 목록으로"))
        self.done.clicked.connect(self.show_lessons)
        self.retry = self.result_bar.add_action(kit.button("", "primary"))
        self.retry.clicked.connect(lambda: self.start("오답 복습", self.missed))
        column.addWidget(self.result_bar)
        self.attempt = None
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

    def progress_bank(self):
        # 기존에 별도로 집계하던 세 문제는 이미 푼 계정에만 유지함.
        return QUESTIONS + tuple(q for q in RETIRED if self.status(q) in ("wrong", "correct"))

    def wrong_questions(self):
        # 교체 전후로 모두 틀렸다면 당시 지문과 보기를 각각 다시 풀 수 있게 함.
        bank = QUESTIONS + RETIRED + tuple(PREVIOUS_QUESTIONS.values())
        return tuple(q for q in bank if self.status(q) == "wrong")

    def practice_status(self, question):
        # 두 번 교체한 문제도 있어 풀이 기록이 나올 때까지 이전 문제를 거슬러 봄.
        while question and not self.status(question):
            question = PREVIOUS_QUESTIONS.get(question.key)
        return self.status(question) if question else ""

    def counts(self):
        states = [self.practice_status(q) for q in self.progress_bank()]
        return states.count("correct"), len(states), len(self.wrong_questions())

    def set_busy(self, busy, text=""):
        self.setEnabled(not busy)

    def showEvent(self, event):
        super().showEvent(event)
        kit.outline_settings(self)
        if self.attempt and not self.graded:
            self.attempt.resume()

    def hideEvent(self, event):
        if self.attempt:
            self.attempt.leave(self.index)
        super().hideEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.reading.setMaximumWidth(reading_width(self.width()) + 2 * CARD_PAD)
        self.fit_source()

    def fit_source(self):
        """단추 옆에 남는 폭을 출처에 알려 줌. 막대의 폭은 창을 줄이기 전 값일 수 있어, 막대와 폭이 같은 이 화면의 폭으로 셈함."""
        left, _, right, _ = self.footer.row.getContentsMargins()
        self.source.room = self.width() - left - right - theme.GAP["group"] - self.footer.action_row.natural_width()
        self.source.updateGeometry()

    def restyle(self):
        self.tabs.refont()
        self.browser.refont()
        for table in self.content.findChildren(LessonTable):
            table.refit()
        for label in self.content.findChildren(RichPara):
            label.restyle()
        for code in self.content.findChildren(CodeLines):
            code.refont()
        self.fit_source()

    def back(self):
        if self.exam:
            self.win.ask("모의고사를 그만 풀까요?", "문제 목록으로 나가면 이번 답안은 저장되지 않습니다.",
                         (("계속 풀기", "stay"), ("나가기", "leave", "danger")),
                         lambda choice: self.show_lessons() if choice == "leave" else None)
        elif self.in_lesson:
            self.show_lessons()
        else:
            self.win.go_hub()

    def clear(self, in_lesson):
        if in_lesson or self.in_lesson:
            self.setFocus()  # 지운 보기나 숨긴 버튼의 초점이 왼쪽 메뉴로 넘어가지 않게 함
        self.in_lesson = in_lesson
        self.browser.setVisible(not in_lesson)
        self.content.setVisible(in_lesson)
        self.result_bar.hide()
        self.missed = ()
        self.footer.hide()
        self.top.back.setText("← 문제 목록" if in_lesson else "← 처음 화면")
        self.top.setProperty("plain", not in_lesson)
        kit.repolish(self.top)
        if self.entry is not None:
            self.answer_row.hide()
            self.answer_box.removeWidget(self.entry)
            self.entry.hide()
            self.entry.deleteLater()
            self.entry = None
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
        self.attempt = None
        self.top.title.setText("ROS 2")
        self.wrong = self.wrong_questions()
        self.review.setText("전체 오답 %d개 다시 풀기" % len(self.wrong))
        self.review.setEnabled(bool(self.wrong))
        self.switch_group(self.tabs.group.checkedId())

    def switch_group(self, index):
        self.clear(False)
        group = GROUPS[index]
        self.browser.begin_refresh((self.owner, group), "list")
        exam = group == "모의고사"
        self.books.setVisible(not exam)
        self.exams.setVisible(exam)
        self.section_title.setText(group if group in ("주차별 복습", "모의고사") else "문제집")
        rows = self.exams if exam else self.books
        rows.clear()
        if exam:
            total = sum(len(item.questions) for item in EXAMS)
            self.summary.setText("모의고사 %d회  ·  총 %d문제  ·  모르는 문제는 비워 두고 넘어갈 수 있습니다. "
                                 "마지막 문제에서 제출하면 한 번에 채점합니다. "
                                 "오답을 다시 풀어도 제출 점수는 바뀌지 않습니다." % (len(EXAMS), total))
            for item in EXAMS:
                score = self.win.settings.value(self.score_key(item.title))
                line = "미응시" if score is None else "최근 제출 %s/%d" % (score, len(item.questions))
                topic = item.topic
                if item.title in PREVIOUS_EXAMS:
                    previous, total_before = PREVIOUS_EXAMS[item.title]
                    old_score = self.win.settings.value(self.score_key(previous))
                    if old_score is not None:
                        topic += f" · 이전 시험 {old_score}/{total_before}"
                        if score is None:
                            line = "새 시험 미응시"
                row = kit.Row(item.title, topic, end=kit.badge(line), wrap=True)
                row.clicked.connect(lambda exam=item: self.start(exam.title, exam.questions, exam=True))
                rows.add(row)
        else:
            self.practice_rows(group, rows)
        self.lessons = rows.rows
        self.browser.finish_refresh()

    def practice_rows(self, group, rows):
        results = []
        for lesson in LESSONS:
            section = "주차별 복습" if lesson.title.endswith("주차") else lesson.title.split()[0]
            if section != group:
                continue
            states = [self.practice_status(q) for q in lesson.questions]
            results.extend(states)
            line = "맞힌 문제 %d/%d" % (states.count("correct"), len(states))
            if "wrong" in states:
                line += " · 오답 %d개" % states.count("wrong")
            state = ("review" if "wrong" in states else "done" if all(s == "correct" for s in states)
                     else "progress" if "correct" in states else "todo")
            row = kit.Row(lesson.title + "  ·  " + lesson.topic, line, mark=kit.Dot(state), wrap=True)
            row.clicked.connect(lambda item=lesson: self.start(item.title, item.questions))
            rows.add(row)
        self.summary.setText("%s %d문제  ·  정답 %d개  ·  오답 %d개" %
                             (group, len(results), results.count("correct"), results.count("wrong")))

    def start(self, title, questions, *, exam=False):
        self.title, self.questions = title, questions
        self.exam = exam
        mode = ("mock" if exam else "review" if title == "오답 복습" else
                "weekly" if title.endswith("주차") else "lesson")
        self.attempt = Attempt(mode)
        self.answers = [None] * len(questions)
        self.orders = []
        for q in questions:
            order = list(range(len(q.choices)))
            random.shuffle(order)
            self.orders.append(order)
        self.index = self.score = 0
        self.filling = False  # [비운 문제로 가기]를 누른 뒤에는 비운 문제만 차례로 엶
        self.show_question()

    def show_question(self):
        self.clear(True)
        self.attempt.show(self.win.privacy.consent, self.index)
        q = self.questions[self.index]
        card, box = kit.card(CARD_PAD, theme.GAP["group"] if self.exam else 24)
        self.body.addWidget(card)
        self.body.addStretch()
        self.top.title.setText("%s   ·   %d / %d" % (self.title, self.index + 1, len(self.questions)))
        chips = kit.box(None, spacing=theme.GAP["detail"], horizontal=True)
        kind = "이전 문제 · " + q.kind if q in PREVIOUS_QUESTIONS.values() or q in RETIRED else q.kind
        chips.addWidget(kit.badge(kind, "accent"))
        chips.addStretch()
        box.addLayout(chips)
        add_prompt(box, q.prompt)
        self.order = self.orders[self.index]
        self.choices = None
        if q.choices:
            self.choices = ChoiceList([q.choices[i] for i in self.order])
            box.addWidget(self.choices)
        else:
            self.entry = kit.typed(QLineEdit(), "body")
            self.entry.setMaxLength(128)
            self.entry.setAccessibleName(q.kind + " 답안")
            self.entry.setPlaceholderText("대소문자를 구분해 한 줄로 입력하세요.")
            self.answer_box.addWidget(self.entry)
            self.answer_row.show()
        self.feedback, self.feedback_box = kit.well(spacing=8)
        box.addWidget(self.feedback)
        self.feedback.hide()
        self.source.setText("")
        self.fit_source()
        self.previous.setVisible(self.exam)
        self.previous.setEnabled(self.index > 0)
        if self.exam:
            self.name_action()
        else:
            self.action.setText("정답 확인")
        self.action.setEnabled(self.exam)
        self.graded = False
        answer = self.answers[self.index]
        if q.choices:
            self.choices.changed.connect(self.remember_choice)
            if answer is not None:
                self.choices.rows[self.order.index(answer)].box.setChecked(True)
        else:
            self.entry.textChanged.connect(self.remember_text)
            self.entry.setText(answer or "")
            self.entry.setFocus()
        chain = [self.top.back, *(self.choices.rows if q.choices else [self.entry]), self.previous, self.action]
        for before, after in zip(chain, chain[1:]):
            QWidget.setTabOrder(before, after)
        self.footer.show()

    def remember_text(self, text):
        if self.sender() is self.entry and not self.graded:
            self.answers[self.index] = text if text.strip() else None
            self.action.setEnabled(self.exam or bool(text.strip()))

    def remember_choice(self):
        picked = self.choices.picked()
        self.answers[self.index] = self.order[picked[0]] if picked else None
        self.action.setEnabled(bool(picked))

    def go_previous(self):
        if self.exam and self.index:
            self.attempt.leave(self.index)
            self.index -= 1
            self.filling = False
            self.show_question()

    def following(self):
        """다음에 열 문제의 위치. 더 열 문제가 없으면 None."""
        rest = range(self.index + 1, len(self.questions))
        return next((i for i in rest if not self.filling or self.answers[i] is None), None)

    def name_action(self):
        self.action.setText("제출하고 채점" if self.following() is None else
                            "다음 비운 문제" if self.filling else "다음 문제")

    def eventFilter(self, target, event):
        # 답을 넣고 [다음 문제]를 더블클릭하면 두 번째 클릭이 방금 열린 문제를 비운 채 넘김. 그 클릭을 버림.
        if (event.type() == QEvent.Type.MouseButtonDblClick and target is self.action and self.exam
                and self.answers[self.index] is None):
            return True
        return super().eventFilter(target, event)

    def advance(self):
        answer = self.answers[self.index]
        if answer is None and not self.exam:
            return
        if not self.graded:
            self.attempt.leave(self.index)
        if self.exam or self.graded:
            following = self.following()
            if following is not None:
                self.index = following
                self.show_question()
            elif self.exam:
                self.confirm_submit()
            else:
                self.finish()
            return
        self.graded = True
        q = self.questions[self.index]
        correct = self.grade(q, answer)
        tone = "success" if correct else "danger"
        self.save_results(self.feedback_box)
        if q.choices:
            self.choices.set_enabled(False)
            self.choices.rows[self.order.index(q.answer)].set_tag("정답", "success")
            if not correct:
                self.choices.rows[self.order.index(answer)].set_tag("내 답", "danger")
        else:
            self.entry.setReadOnly(True)
            font = self.entry.font()
            kit.set_tone(self.entry, tone)
            self.entry.setFont(font)
        self.feedback_box.addWidget(kit.label("맞았습니다." if correct else "틀렸습니다.", "headline", tone))
        if not q.choices:
            self.feedback_box.addWidget(kit.para("정답  ·  " + q.answer, "learn_caption"))
        self.feedback_box.addWidget(rich(q.explanation))
        add_replay(self.feedback_box, q.key)
        self.source.setText(q.source)
        self.feedback.show()
        self.action.setText("결과 보기" if self.index + 1 == len(self.questions) else "다음 문제")
        self.fit_source()
        self.action.setFocus(Qt.FocusReason.OtherFocusReason)
        QTimer.singleShot(0, self.reveal_feedback)

    def confirm_submit(self):
        # 마지막 문제까지 답한 뒤 그 앞 문제로 돌아가 [다음 문제]를 빠르게 두 번 누르면 같은 자리의 [제출하고 채점]도 눌림.
        # AI 모의고사처럼 제출할지 먼저 물음.
        text = "모의고사를 제출하고 결과를 확인합니다."
        buttons = (("계속 풀기", "stay"), ("제출", "submit"))
        blank = [i for i, answer in enumerate(self.answers) if answer is None]
        if blank:
            text += "\n비운 문제가 %d개 있습니다(%s번).\n지금 제출하면 비운 문제는 오답으로 처리합니다." % (
                len(blank), ", ".join(str(i + 1) for i in blank))
            buttons = (("비운 문제로 가기", "blank"), *buttons)

        def stay():
            self.filling = False  # 끄지 않으면 1번만 비웠을 때 다른 문제로 갈 단추가 없음
            self.name_action()
            self.attempt.resume()

        def choose(choice):
            if choice == "submit":
                self.finish()
            elif choice == "blank":
                self.index, self.filling = blank[0], True
                self.show_question()
            else:
                stay()
        dialog = self.win.ask("모의고사 제출", text, buttons, choose)
        dialog.rejected.connect(stay)

    def grade(self, q, answer):
        correct = q.matches(answer)
        self.score += int(correct)
        self.win.settings.setValue(self.key(q), "correct" if correct else "wrong")
        return correct

    def save_results(self, box):
        self.win.settings.sync()
        if self.win.settings.status() != QSettings.Status.NoError:
            box.addWidget(kit.para("이 기기에 채점 결과를 저장하지 못했습니다. 저장 공간과 쓰기 권한을 확인해 주세요.",
                                   "body", "danger"))
        self.attempt.save(self.win.privacy.consent, self.questions, self.answers, self.index)
        if all(answer is None for answer in self.answers):
            return  # 한 문제도 답하지 않은 시험은 AI 모의고사처럼 오늘 학습한 계정에 넣지 않음
        try:
            self.win.privacy.activity_mark()
        except (CollectionError, OSError):
            pass  # 일별 계정 집계에 실패해도 해설과 오답 복습을 계속 제공함

    def reveal_feedback(self):
        if self.in_lesson and self.graded:
            # 끝까지 내리되, 해설이 화면보다 길면 맨 위의 판정이 가려지지 않는 데서 멈춤.
            bar = self.scroll.verticalScrollBar()
            top = self.feedback.mapTo(self.scroll.widget(), QPoint()).y() - theme.GAP["detail"]
            bar.setValue(min(bar.maximum(), top))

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
        self.attempt = None
        box.addWidget(kit.label(self.title, "label", "secondary"))
        box.addWidget(kit.para("%d문제 중 %d문제를 맞혔습니다." % (len(self.questions), self.score), "headline"))
        progress = kit.progress()
        progress.setAccessibleName("맞힌 문제 비율")
        progress.setRange(0, len(self.questions))
        progress.setValue(self.score)
        box.addWidget(progress)
        self.missed = tuple(q for q, answer in zip(self.questions, self.answers) if not q.matches(answer))
        if self.exam:
            self.exam = False
            self.exam_details(box)
        self.retry.setText("%s %d문제 다시 풀기" % ("틀리거나 비운" if None in self.answers else "틀린", len(self.missed)))
        self.retry.setVisible(bool(self.missed))
        self.done.setObjectName("" if self.missed else "primary")
        kit.repolish(self.done)
        self.result_bar.show()
        self.body.addStretch()
        self.done.setFocus(Qt.FocusReason.OtherFocusReason)

    def exam_details(self, summary):
        totals = {}
        for q, answer in zip(self.questions, self.answers):
            lesson = tuple(q.source.split()[:2])
            correct, count = totals.get(lesson, (0, 0))
            totals[lesson] = (correct + int(q.matches(answer)), count + 1)
        summary.addWidget(kit.label("차시별 정답 수", "headline"))
        table = LessonTable()
        table.fill([(group, unit, f"{group} {unit}", f"{correct} / {count}",
                     round(100 * correct / count), not correct)
                    for (group, unit), (correct, count) in
                    sorted(totals.items(), key=lambda row: (GROUPS.index(row[0][0]), row[0][1]))])
        summary.addWidget(table)
        for number, (q, answer) in enumerate(zip(self.questions, self.answers), 1):
            card, box = kit.card(spacing=12)
            self.body.addWidget(card)
            state, tone = (("비움", "secondary") if answer is None else
                           ("정답", "success") if q.matches(answer) else ("오답", "danger"))
            box.addWidget(kit.label("%d번  ·  %s" % (number, state), "label", tone, True))
            add_prompt(box, q.prompt)
            answers, lines = kit.well(spacing=8)
            for name, value in (("내 답", answer), ("정답", q.answer)):
                if value is None:
                    continue
                if q.choices:
                    lines.addWidget(rich(name + "  ·  " + q.choices[value]))
                else:
                    lines.addWidget(kit.typed(PlainPara(name + "  ·  " + value, line=theme.TYPE["learn_body"][1],
                                                        font=theme.font("learn_body")), "learn_body"))
            box.addWidget(answers)
            box.addWidget(rich(q.explanation))
            add_replay(box, q.key)
            box.addWidget(kit.para("출처  ·  " + q.source, "caption", "secondary"))
