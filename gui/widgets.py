# -*- coding: utf-8 -*-
"""답안 입력 위젯과 단원 띠. 코드 편집기는 gui/editor.py 에 있고 여기서 같은 이름으로 다시 내보냄."""
import html
import math
import re

from PyQt6.QtCore import QEvent, QObject, QPoint, QPointF, QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import (QFont, QFontMetricsF, QKeySequence, QPainter, QPainterPath, QPen, QShortcut, QTextBlockFormat, QTextDocument,
                         QTextDocumentFragment, QTextFrame)
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton, QScrollArea, QSplitter, QTextBrowser, QToolTip, QVBoxLayout, QWidget

import mdlite
from gui import motion, theme
from gui.editor import (BLANK, BUILTINS, DECORATOR, INDENT, KEYWORDS, OPENERS, PAIRS, PYTHON, STRING_END, STRING_PREFIX, TOKEN,  # noqa: F401
                        TRIPLE, CodeEditor, FindBar, Highlighter, LineNumbers, PlainEdit, carried, line_at, scan)


def is_paste(event):
    """붙여넣기 키(Ctrl/Cmd+V 와 플랫폼별 단축키, Shift+Insert)인지."""
    plain = event.modifiers() & ~Qt.KeyboardModifier.KeypadModifier
    return event.matches(QKeySequence.StandardKey.Paste) or (event.key() == Qt.Key.Key_Insert and plain == Qt.KeyboardModifier.ShiftModifier)


class PasteBlock(QObject):
    """답 칸의 붙여넣기를 막음: 붙여넣기 키, 가운데 버튼, 끌어다 놓기. 복사·잘라내기 키와 우클릭 메뉴는 gui/guard.py 가 창 전체에서 막음."""
    blocked = pyqtSignal()  # 붙여넣으려는 것을 막았을 때

    def __init__(self, parent=None):
        super().__init__(parent)

    def watch(self, edit):
        targets = [edit] + ([edit.viewport()] if isinstance(edit, QPlainTextEdit) else [])  # 여러 줄 칸의 마우스 이벤트는 viewport 가 받음
        for target in targets:
            target.installEventFilter(self)

    def eventFilter(self, target, event):
        kind, types = event.type(), QEvent.Type
        if kind == types.KeyPress and is_paste(event):
            self.blocked.emit()
            return True
        if kind in (types.MouseButtonPress, types.MouseButtonRelease) and event.button() == Qt.MouseButton.MiddleButton:
            if kind == types.MouseButtonRelease:
                self.blocked.emit()
            return True
        if kind in (types.DragEnter, types.DragMove, types.Drop):
            event.ignore()
            if kind != types.DragMove:
                self.blocked.emit()
            return True
        return False


class AnswerLine(QLineEdit):
    """읽기 화면의 복사 허용과 별개로 답안 칸의 복사·잘라내기·붙여넣기를 막음."""
    blocked = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.paste_block = PasteBlock(self)
        self.paste_block.watch(self)
        self.paste_block.blocked.connect(self.note_blocked)

    def note_blocked(self):
        self.blocked.emit()
        QToolTip.showText(self.mapToGlobal(QPoint(0, self.height())),
                         "답은 복사·붙여넣기 없이 직접 입력해 주세요.", self)

    def keyPressEvent(self, event):
        copying = (QKeySequence.StandardKey.Copy, QKeySequence.StandardKey.Cut,
                   QKeySequence.StandardKey.DeleteEndOfLine, QKeySequence.StandardKey.DeleteCompleteLine)
        if is_paste(event) or any(event.matches(key) for key in copying):
            self.note_blocked()
            event.accept()
            return
        super().keyPressEvent(event)

    def contextMenuEvent(self, event):
        self.note_blocked()
        event.accept()

    def copy(self):
        self.note_blocked()

    def cut(self):
        self.note_blocked()

    def paste(self):
        self.note_blocked()


class Para(QLabel):
    """여러 줄로 넘어가는 안내 글. 같이 배포하는 글꼴은 줄 높이가 글자 크기와 같아 줄이 붙어 보이므로 줄 간격을 넓혀 그림.
    setText 와 text 는 QLabel 처럼 꾸밈없는 글을 주고받음. 넓힌 줄 간격은 마지막 줄 아래에도 붙는데, 그만큼은 높이에서 빼서
    한 줄짜리 글이 QLabel 과 같은 자리를 차지하게 함."""

    plain, pct, line = "", 100, 0  # 넣은 글, 줄 높이 백분율, px 로 정한 줄 높이(0 이면 GUIDE_LINE 비율)
    held = 0  # 지금 폭에서 줄바꿈한 글의 높이(line 을 준 글만). minimumSizeHint 로 레이아웃에 알림

    def __init__(self, text="", name="", line=0, font=None):
        """line 은 새 화면(gui/kit.py)이 주는 px 줄 높이. 글꼴은 줄 높이를 셈하기 전에 주어야 해서 font 로 같이 받음."""
        super().__init__()
        self.setObjectName(name)
        self.setWordWrap(True)
        self.setTextFormat(Qt.TextFormat.RichText)
        if font is not None:
            self.setFont(font)
        self.line = line
        self.setText(text)

    def markup(self, text):
        return '<span style="white-space: pre-wrap;">%s</span>' % html.escape(text)

    def percent(self):
        """줄 높이 백분율. px 줄 높이는 이 글꼴의 줄 높이로 나눠 백분율로 바꿈(비율로 주면 줄 아래 간격을 tail 이 셈할 수 있음)."""
        if self.line:
            return max(100, round(100 * self.line / QFontMetricsF(self.font()).lineSpacing()))
        return theme.line_pct(theme.GUIDE_LINE)

    def setText(self, text):
        self.plain, self.pct = text, self.percent()
        super().setText(text and '<p style="margin: 0; line-height: %d%%;">%s</p>' % (self.pct, self.markup(text)))
        if self.line and self.width() > 1:  # 폭이 그대로면 resizeEvent 가 오지 않으므로 새 글의 높이를 여기서 측정함
            self.hold()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.FontChange and self.line and self.plain and self.percent() != self.pct:
            self.setText(self.plain)  # 스타일시트가 글꼴을 바꾸면 px 줄 높이를 새 글꼴로 다시 셈

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.line:
            self.hold()

    def hold(self):
        """줄바꿈한 글의 높이를 최소 크기 힌트로 둠(line 을 준 글만). 칸이 여럿 겹친 상자는 줄바꿈 높이를 끝까지 전하지 못해 한 줄만
        보이기 때문임. setMinimumHeight 로 두면 QLabel.heightForWidth 가 그 아래로 내려가지 않아 글이 짧아져도 높이가 남음."""
        height = self.heightForWidth(max(1, self.width())) if self.plain else 0
        if height != self.held:
            self.held = height
            self.updateGeometry()

    def text(self):
        return self.plain

    def tail(self):
        """마지막 줄의 글자 아래에 붙는 줄 간격."""
        self.ensurePolished()
        metrics = QFontMetricsF(self.font())
        return max(0, math.floor(metrics.lineSpacing() * self.pct / 100 - metrics.height())) if self.plain else 0

    def heightForWidth(self, width):
        return super().heightForWidth(width) - self.tail()

    def sizeHint(self):
        """꾸밈없는 QLabel 이 줄바꿈하는 글의 폭을 어림하는 방식을 따름. 꾸민 글의 어림은 좁고 길어서 대화상자가 헐겁게 열림."""
        if not self.plain:
            return super().sizeHint()
        self.ensurePolished()
        metrics, shown = self.fontMetrics(), QTextDocumentFragment.fromHtml(super().text()).toPlainText()
        wide = metrics.averageCharWidth() * 80
        flags = Qt.TextFlag.TextWordWrap if self.wordWrap() else 0
        box = metrics.boundingRect(0, 0, wide, 2000, flags, shown)
        for part, lines in ((2, 4), (4, 2)):
            if self.wordWrap() and box.height() < lines * metrics.lineSpacing() and box.width() > wide // part:
                box = metrics.boundingRect(0, 0, wide // part, 2000, flags, shown)
        width = box.width()
        if box.height() < 2 * metrics.lineSpacing():  # 한 줄이면 꾸민 글이 실제로 차지하는 폭을 줌. 1px 만 모자라도 두 줄로 넘어감
            doc = QTextDocument()
            doc.setDefaultFont(self.font())
            doc.setDocumentMargin(0)
            doc.setHtml(super().text())
            width = max(width, math.ceil(doc.idealWidth()))
        width += self.contentsMargins().left() + self.contentsMargins().right()
        return QSize(width, self.heightForWidth(width))

    def minimumSizeHint(self):
        """px 줄 높이를 준 글은 지금 폭에서 줄바꿈한 높이(hold 가 측정함), 아니면 QLabel 의 값에서 마지막 줄 아래 간격을 뺀 높이."""
        size = super().minimumSizeHint()
        if self.line and self.held:
            return QSize(size.width(), self.held)
        return QSize(size.width(), max(0, size.height() - self.tail()))


def centered(label):
    """단추나 다른 글과 한 줄에 놓이는 Para 를 세로 가운데에 둠. 줄 전체 높이로 늘리면 마지막 줄 아래 간격 때문에 글이 위로 치우침."""
    column = QVBoxLayout()
    column.addStretch(1)
    column.addWidget(label)
    column.addStretch(1)
    return column


def hint_label():
    return Para(name="muted")


class LinkLabel(Para):
    """링크가 든 글(HTML). 링크 색은 글을 넣는 순간의 팔레트로 굳으므로 테마가 바뀌면 글을 다시 넣음."""

    def markup(self, text):
        return text

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.PaletteChange and self.text():
            text = self.text()
            self.clear()  # 같은 글은 setText 가 건너뜀
            self.setText(text)


def content_height(doc):
    """문서의 내용이 끝나는 높이. 표나 코드 상자로 끝나면 그 아래 여백을, 글로 끝나면 마지막 줄의 글자 아래에 붙는 줄 간격을 뺌."""
    height = doc.size().height()  # 줄을 먼저 앉혀야 아래에서 마지막 줄을 읽을 수 있음
    last, child = None, doc.rootFrame().begin()
    while not child.atEnd():
        frame = child.currentFrame()
        if frame is not None or child.currentBlock().text():
            last = frame or child.currentBlock()
        child += 1
    if isinstance(last, QTextFrame):
        return height - last.frameFormat().bottomMargin()
    if last is None or last.blockFormat().lineHeightType() != QTextBlockFormat.LineHeightTypes.ProportionalHeight.value:
        return height
    line = last.layout().lineAt(last.layout().lineCount() - 1)
    return height - max(0.0, line.height() * last.blockFormat().lineHeight() / 100 - line.ascent() - line.descent())


class ChoiceCard(QWidget):
    """객관식 보기 하나: 번호 배지와 보기 내용. 어디를 눌러도 골라지고, 고르면 오른쪽에 체크 표시가 그려짐.
    내용이 없으면(보기를 나누지 못한 문항) 번호만 보여 줌."""
    picked = pyqtSignal(int)  # 누르거나 Space 로 골랐을 때. 보기 번호
    stepped = pyqtSignal(int, int)  # 위·아래 키. 보기 번호와 방향(-1, 1)
    PAD, BADGE, MARK = 12, 26, 18  # 안쪽 여백, 번호 배지의 한 변, 체크 표시의 한 변

    def __init__(self, number, html, css, multi, parent=None):
        super().__init__(parent)
        self.number, self.multi = number, multi
        self.html = html or "<body><p><b>%d번</b></p></body>" % number
        self.checked, self.tick, self.over, self.ring, self.top = False, 0.0, False, False, self.PAD
        self.down = False  # 이 카드에서 왼쪽 버튼을 누른 채인지
        self.doc = QTextDocument(self)
        self.doc.setDocumentMargin(0)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.restyle(css)

    def restyle(self, css):
        """본문과 같은 CSS 로 내용을 다시 넣음. 긴 코드 줄은 카드 폭에서 줄바꿈함."""
        self.doc.setDefaultFont(self.font())
        self.doc.setDefaultStyleSheet(css + "pre { white-space: pre-wrap; }")
        self.doc.setHtml(self.html)
        self.arrange()
        self.update()

    def arrange(self):
        """폭에 맞춰 내용을 줄바꿈하고 카드 높이를 정함. 첫 줄의 가운데를 번호 배지의 가운데에 맞춤."""
        self.doc.setTextWidth(max(80, self.width() - 4 * self.PAD - self.BADGE - self.MARK))
        height, first = content_height(self.doc), self.doc.firstBlock()
        line = first.layout().lineAt(0).height() if first.text() else self.BADGE  # 코드 상자로 시작하면 위쪽을 배지에 맞춤
        self.top = self.PAD + max(0.0, (self.BADGE - line) / 2)
        self.setFixedHeight(math.ceil(max(self.PAD + self.BADGE, self.top + height) + self.PAD))

    def isChecked(self):
        return self.checked

    def setChecked(self, checked, animate=False):
        self.checked, self.tick = checked, 0.0
        motion.play(self, motion.CHECK_MS if checked and animate else 0, self._draw_tick)  # 0 이면 돌던 것을 멈추고 곧바로 끝 상태

    def _draw_tick(self, t):
        self.tick = t
        self.update()

    def resizeEvent(self, event):
        self.arrange()

    def enterEvent(self, event):
        self.over = True
        self.update()

    def leaveEvent(self, event):
        self.over = False
        self.update()

    def focusInEvent(self, event):
        self.ring = event.reason() != Qt.FocusReason.MouseFocusReason  # 키보드로 옮겨 왔을 때만 테두리를 보임
        self.update()

    def focusOutEvent(self, event):
        self.ring = False
        self.update()

    def mousePressEvent(self, event):
        self.down = event.button() == Qt.MouseButton.LeftButton
        event.accept()

    def mouseDoubleClickEvent(self, event):
        """더블클릭의 두 번째 누름은 고르기로 치지 않음. 앞 화면의 버튼을 두 번 누른 것이 같은 자리의 카드로 들어와 답이 바뀌거나,
        방금 고른 카드가 바로 풀리지 않게 함."""
        self.down = False
        event.accept()

    def mouseReleaseEvent(self, event):
        down, self.down = self.down, False
        if down and event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.picked.emit(self.number)

    def keyPressEvent(self, event):
        key = event.key()
        if key == Qt.Key.Key_Space:
            if not event.isAutoRepeat():  # 누르고 있어도 한 번만 고름
                self.picked.emit(self.number)
        elif key in (Qt.Key.Key_Up, Qt.Key.Key_Down):
            self.stepped.emit(self.number, -1 if key == Qt.Key.Key_Up else 1)
        else:
            super().keyPressEvent(event)

    def paintEvent(self, event):
        on, pad, badge = self.checked, self.PAD, self.BADGE
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.isEnabled():
            painter.setOpacity(0.55)
        edge = "primary" if on else ("border_strong" if self.over else "border")
        painter.setPen(QPen(theme.qcolor(edge), 2 if on else 1))
        painter.setBrush(theme.qcolor("selection" if on else ("hover" if self.over else "surface")))
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 8, 8)
        if self.ring:
            painter.setPen(QPen(theme.qcolor("primary"), 1, Qt.PenStyle.DotLine))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(QRectF(self.rect()).adjusted(4.5, 4.5, -4.5, -4.5), 5, 5)
        corner = 7 if self.multi else badge / 2  # 여러 개를 고르는 문항은 네모, 하나만 고르는 문항은 동그라미
        painter.setPen(QPen(theme.qcolor("primary" if on else "border_strong"), 1.5))
        painter.setBrush(theme.qcolor("primary" if on else "surface_alt"))
        painter.drawRoundedRect(QRectF(pad, pad, badge, badge), corner, corner)
        font = QFont(self.font())
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(theme.qcolor("primary_ink" if on else "muted"))
        painter.drawText(QRectF(pad, pad, badge, badge), Qt.AlignmentFlag.AlignCenter, str(self.number))
        painter.save()
        painter.translate(2 * pad + badge, self.top)
        self.doc.drawContents(painter)
        painter.restore()
        if on and self.tick > 0:
            self._paint_tick(painter)

    def _paint_tick(self, painter):
        """체크 표시를 tick(0~1)만큼만 그림. 짧은 획을 먼저 긋고 긴 획을 이어 긋음."""
        size = self.MARK
        left, top = self.width() - self.PAD - size, self.PAD + (self.BADGE - size) / 2
        points = [QPointF(left + size * x, top + size * y) for x, y in ((0.12, 0.55), (0.4, 0.8), (0.9, 0.22))]
        short = math.hypot(points[1].x() - points[0].x(), points[1].y() - points[0].y())
        long = math.hypot(points[2].x() - points[1].x(), points[2].y() - points[1].y())
        drawn = self.tick * (short + long)
        path = QPainterPath(points[0])
        path.lineTo(points[0] + (points[1] - points[0]) * min(1.0, drawn / short))
        if drawn > short:
            path.lineTo(points[1] + (points[2] - points[1]) * ((drawn - short) / long))
        painter.setPen(QPen(theme.qcolor("primary"), 2.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)


class ChoicePanel(QWidget):
    """객관식: 보기마다 카드 하나. 보기 수를 세지 못한 문항은 번호 입력칸.
    보기는 카드를 누르거나 숫자 키로 고르고, 카드에 포커스가 있으면 위·아래 키로 옮기고 Space 로 고름."""
    changed = pyqtSignal(object)  # 고른 번호 목록

    def __init__(self, parent=None):
        super().__init__(parent)
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        self.hint = hint_label()
        self.stray = hint_label()  # 답안지에 손으로 적은 값이 카드와 맞지 않을 때의 안내
        self.stray.setObjectName("warn")
        self.stray.hide()
        self.entry = QLineEdit()
        self.entry.setPlaceholderText("예: 2   (여러 개면 1, 3)")
        self.entry.textChanged.connect(lambda text: self.changed.emit(sorted({int(n) for n in re.findall(r"\d+", text)})))
        inner = QWidget()
        inner.setObjectName("page")
        self.cards = QVBoxLayout(inner)
        self.cards.setContentsMargins(0, 0, 0, 0)
        self.cards.setSpacing(8)
        self.cards.addStretch(1)
        self.scroll = QScrollArea()  # 보기가 길어 칸을 넘으면 스크롤함
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.scroll.setWidget(inner)
        box.addWidget(self.hint)
        box.addWidget(self.stray)
        box.addWidget(self.entry)
        box.addWidget(self.scroll, 1)
        self.buttons, self.multi, self.css = [], False, ""
        # 숫자 키는 포커스가 문항 목록이나 다른 버튼에 있어도 듣고, 이 칸이 가려지거나 잠기면 듣지 않음. 입력칸에서는 글자로 들어감
        self.keys = [QShortcut(QKeySequence(str(number)), self, lambda n=number: self.toggle(n)) for number in range(1, 10)]
        for key in self.keys:
            key.setAutoRepeat(False)  # 누르고 있어도 한 번만 고름

    def set_item(self, item):
        for card in self.buttons:
            self.cards.removeWidget(card)
            card.deleteLater()
        self.buttons, self.multi = [], item["multi"]
        answer = item["answer"]
        picked = [] if answer is None else (list(answer) if isinstance(answer, (list, tuple, set)) else [answer])
        options = item.get("options") or [None] * item["choices"]  # 보기를 나누지 못한 문항은 번호만 든 카드
        # 따옴표로 감싼 번호나 없는 번호는 카드로 보여 줄 수 없고 그대로 두면 오답으로 채점되므로 알림
        stray = [value for value in picked if type(value) is not int or not 1 <= value <= len(options)] if options else []
        self.stray.setText("답안지에 적힌 값(%s)이 보기 번호와 맞지 않습니다. 보기를 다시 골라 주세요." % ", ".join(repr(value) for value in stray))
        self.stray.setVisible(bool(stray))
        many = "정답을 모두 고르세요. 보기를 누르거나 숫자 키(1~%d)로 고릅니다."
        one = "보기를 누르거나 숫자 키(1~%d)로 고르세요. 다시 누르면 선택이 풀립니다."
        self.hint.setText((many if item["multi"] else one) % len(options) if options else "보기 번호를 숫자로 적으세요.")
        self.entry.setVisible(not options)
        self.entry.blockSignals(True)
        self.entry.setText(", ".join(str(n) for n in picked))
        self.entry.blockSignals(False)
        for number, blocks in enumerate(options, 1):
            card = ChoiceCard(number, mdlite.blocks_html(blocks) if blocks else "", self.css, item["multi"])
            card.setChecked(number in picked and number not in stray)
            card.picked.connect(self.toggle)
            card.stepped.connect(self.step)
            self.cards.insertWidget(self.cards.count() - 1, card)
            self.buttons.append(card)
        for key in self.keys:
            key.setEnabled(bool(options))
        self.scroll.verticalScrollBar().setValue(0)

    def restyle(self, css):
        self.css = css
        for card in self.buttons:
            card.restyle(css)

    def toggle(self, number):
        """number 번 보기를 고르거나 풂. 단일 정답이면 방금 고른 것만 남김."""
        if not 1 <= number <= len(self.buttons):
            return
        card = self.buttons[number - 1]
        if not card.checked and not self.multi:
            for other in self.buttons:
                other.setChecked(False)
        card.setChecked(not card.checked, animate=True)
        self.stray.hide()  # 이제 저장되는 값은 카드에 보이는 그대로임
        self.scroll.ensureWidgetVisible(card, 0, 8)
        self.changed.emit([n for n, each in enumerate(self.buttons, 1) if each.checked])

    def step(self, number, direction):
        """number 번 카드에서 위나 아래 카드로 포커스를 옮김."""
        if 1 <= number + direction <= len(self.buttons):
            card = self.buttons[number + direction - 1]
            card.setFocus(Qt.FocusReason.TabFocusReason)
            self.scroll.ensureWidgetVisible(card, 0, 8)

    def focus_input(self):
        pass


class TextPanel(QWidget):
    """출력 예측(여러 줄) · 단답(한 줄). 고정폭이라 화면에 보이는 공백과 줄바꿈이 똑같이 저장됨."""
    changed = pyqtSignal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        self.hint = hint_label()
        self.multi = PlainEdit()
        self.multi.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.multi.setTabChangesFocus(True)
        self.single = QLineEdit()
        self.single.setMinimumHeight(38)
        box.addWidget(self.hint)
        box.addWidget(self.multi, 1)
        box.addWidget(self.single)
        self.pad = QWidget()
        box.addWidget(self.pad, 1)
        self.multi.textChanged.connect(lambda: self.changed.emit(self.multi.toPlainText()))
        self.single.textChanged.connect(self.changed.emit)

    def set_item(self, item):
        is_output = item["type"] == "output"
        for widget in (self.multi, self.single):
            widget.blockSignals(True)
        self.multi.setVisible(is_output)
        self.single.setVisible(not is_output)
        self.pad.setVisible(not is_output)
        self.hint.setText("실행하면 화면에 찍히는 글자를 그대로 적으세요. 답을 따옴표로 감싸지는 않지만, 출력에 찍히는 따옴표는 적습니다. "
                          "여러 줄이면 줄을 바꿔 적습니다." if is_output else "따옴표 없이 한 줄로 적으세요.")
        text = item["answer"] or ""
        self.multi.setPlainText(text if is_output else "")
        self.single.setText("" if is_output else text)
        for widget in (self.multi, self.single):
            widget.blockSignals(False)

    def focus_input(self):
        (self.multi if self.multi.isVisible() else self.single).setFocus()


class CodePanel(QWidget):
    changed = pyqtSignal(object)
    HINT = "'코드 실행'을 누르면 예시 실행 결과가 여기에 나옵니다. 예시만 실행하며 기록되지 않습니다."

    def __init__(self, parent=None, lang=None, paste=False):
        super().__init__(parent)
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        self.top = QHBoxLayout()
        self.top.setSpacing(theme.GAP["detail"])
        self.hint = hint_label()
        self.reset_btn = QPushButton("시작 코드 복원")
        self.top.addWidget(self.hint, 0, Qt.AlignmentFlag.AlignVCenter)
        self.top.addWidget(self.reset_btn, 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        box.addLayout(self.top)
        split = QSplitter(Qt.Orientation.Vertical)
        self.editor = CodeEditor(lang=lang or PYTHON, paste=paste)
        self.console = QTextBrowser()
        self.console.setObjectName("console")  # theme.STYLE_V2 가 테두리 line·모서리 8 로 그림
        self.console.setOpenLinks(False)
        split.addWidget(self.editor)
        split.addWidget(self.console)
        split.setSizes([340, 280])
        split.setChildrenCollapsible(False)
        box.addWidget(split, 1)
        self.editor.textChanged.connect(self._edited)
        self.code = ""  # 바로 앞에 알린 글
        self.console_html = ""

    def arrange(self):
        """안내와 복원 단추가 한 줄에 안 들어가면 세로로 쌓음. 화면이 복원 단추를 다른 자리로 옮겼으면 안내 폭만 봄."""
        here = self.top.indexOf(self.reset_btn) >= 0
        need = self.hint.minimumSizeHint().width() + (self.reset_btn.sizeHint().width() + self.top.spacing() if here else 0)
        vertical = self.isVisible() and self.width() < need
        self.top.setDirection(self.top.Direction.TopToBottom if vertical else self.top.Direction.LeftToRight)
        self.top.setStretch(0, 0 if vertical else 1)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.arrange()

    def event(self, event):
        result = super().event(event)
        if event.type() in (QEvent.Type.LayoutRequest, QEvent.Type.Show, QEvent.Type.Hide) and hasattr(self, "top"):
            self.arrange()
        return result

    def set_item(self, item):
        self.hint.setText("빈칸(____)만 채우세요. 다른 부분은 고치지 않습니다." if item["type"] == "fill" else "아래에 코드를 작성하세요.")
        self.set_code(item["answer"])
        self.show_console("")

    def set_code(self, text):
        self.editor.blockSignals(True)
        self.editor.setPlainText(text)
        self.editor.blockSignals(False)
        self.code = self.editor.toPlainText()

    def _edited(self):
        """글이 달라졌을 때만 알림. 문법 색칠을 다시 하면 글이 같아도 textChanged 가 나옴."""
        text = self.editor.toPlainText()
        if text != self.code:
            self.code = text
            self.changed.emit(text)

    def show_console(self, html):
        """실행 결과를 보여 줌. 결과가 없으면 안내를 본문으로 넣음. 입력칸의 안내 글(placeholder)은 한 줄만 그려져 좁은 칸에서 잘림."""
        self.console_html = html
        self.console.setHtml(html or '<body><p class="muted">%s</p></body>' % self.HINT)

    def focus_input(self):
        self.editor.setFocus()


def unit_legend():
    """단원 띠의 색이 뜻하는 상태를 한 줄로 보여 줌."""
    legend = QHBoxLayout()
    legend.setSpacing(6)
    for state, name in theme.UNIT.items():
        swatch = QLabel()
        swatch.setObjectName("unit_" + state)
        swatch.setFixedSize(12, 12)
        text = QLabel(name)
        text.setObjectName("muted")
        legend.addWidget(swatch)
        legend.addWidget(text)
        legend.addSpacing(10)
    legend.addStretch(1)
    return legend


class UnitStrip(QWidget):
    """차시마다 칸 하나. 색으로 상태를 보이고, 마우스를 올리면 단원 이름과 상태가 나옴.
    compact 면 칸을 낮추고 범례를 빼서 팀 현황의 카드에 넣음."""

    def __init__(self, compact=False, parent=None):
        super().__init__(parent)
        self.cell_height = 24 if compact else 38
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(8)
        self.cells = QHBoxLayout()
        self.cells.setSpacing(3 if compact else 4)
        box.addLayout(self.cells)
        if not compact:
            box.addLayout(unit_legend())

    @staticmethod
    def state_of(unit):
        if not unit["tested"]:
            return "none"
        if unit["mastered"]:
            return "mastered"
        if unit["retry"]:
            return "retry"
        return "level1" if unit["level"] == 1 else "level2"

    def set_units(self, units):
        while self.cells.count():
            self.cells.takeAt(0).widget().deleteLater()
        for unit in units:
            number = unit["unit"][1:]
            cell = QLabel(str(int(number)) if number.isdigit() else unit["unit"])
            cell.setObjectName("unit_" + self.state_of(unit))  # 색을 위젯에 직접 주면 툴팁까지 물들어서 theme.STYLE 에서 줌
            cell.setAlignment(Qt.AlignmentFlag.AlignCenter)
            cell.setMinimumHeight(self.cell_height)
            accuracy = "" if unit["accuracy"] is None else " · 정답률 %d%% (%d문항)" % (round(unit["accuracy"] * 100), unit["attempted"])
            cell.setToolTip("%s %s\n%s%s" % (unit["unit"], unit["title"], unit["label"], accuracy))
            self.cells.addWidget(cell, 1)
