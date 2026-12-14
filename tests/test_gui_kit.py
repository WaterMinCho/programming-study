# -*- coding: utf-8 -*-
"""새 디자인 시스템의 부품(gui/kit.py)과 그 규칙. 첫 화면과 웹 면접 준비 화면의 코드가 정한 글자 크기·굵기·간격 값만 쓰는지,
색 쌍의 대비가 기준(글자 4.5:1, 테두리·표시 3:1)을 넘는지, 단추 높이와 줄 높이가 설계값인지 봄. PyQt6 가 없으면 전부 건너뜀."""
import itertools
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tests import guikit  # noqa: E402

from PyQt6.QtCore import QBuffer, QByteArray, QEvent, QIODevice, QObject, QPoint, QRect, QSettings, Qt  # noqa: E402
from PyQt6.QtGui import QColor, QKeyEvent, QPixmap  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402
from PyQt6.QtWidgets import QApplication, QPushButton, QWidget  # noqa: E402

from gui import dialogs, kit, theme  # noqa: E402
from gui.docview import FigureView  # noqa: E402
from gui.journey_map import COLUMNS, PILL_GAP, MapView  # noqa: E402
from tools import check_gui  # noqa: E402
from journey import bank  # noqa: E402

ROOT = guikit.ROOT
V2_FILES = ("gui/kit.py", "gui/hub_page.py", "gui/web_home.py", "gui/web_mission.py", "gui/web_drill.py", "gui/web_learn.py",
            "gui/web_setup.py", "gui/web_text.py", "gui/journey_map.py", "gui/journey_page.py", "gui/journey_result.py",
            "gui/journey_text.py", "gui/cases_dialog.py", "gui/docview.py", "gui/ai_home.py", "gui/ai_learn.py", "gui/ai_quiz.py",
            "gui/ai_text.py")  # 새 규칙을 따르는 파일
WEIGHTS = {400, 700}
TEXT_BACKS = ("bg", "surface", "surface_raised", "surface_alt", "hover", "navigation", "hero", "hero_alt", "emphasis_bg")
WEAK = {"ok": "ok_weak", "retry": "retry_weak", "wrong": "wrong_weak", "info": "info_weak", "selection_ink": "selection",
        "primary_off_ink": "primary_off", "primary_ink": "primary"}


def luminance(value):
    parts = []
    for part in (QColor(value).redF(), QColor(value).greenF(), QColor(value).blueF()):
        parts.append(part / 12.92 if part <= 0.03928 else ((part + 0.055) / 1.055) ** 2.4)
    return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]


def contrast(one, other):
    bright, dark = sorted((luminance(one), luminance(other)), reverse=True)
    return (bright + 0.05) / (dark + 0.05)


def source(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as handle:
        return handle.read()


def numbers(text):
    return [int(n) for n in re.findall(r"\b(\d+)\b", text)]


def sizes():
    """지금 글자 크기 단계에서 쓸 수 있는 글자 크기."""
    return {size for size, _, _ in theme.TYPE.values()} | {theme.CODE_PX}


def map_rows():
    """dungeons/index.json 의 던전 16개로 만든 지도 줄. 던전 1 은 클리어, 2 는 진행 중, 3 은 시작 전, 4 부터는 준비 중."""
    rows = []
    for number, entry in enumerate(bank.read_index(os.path.join(ROOT, "dungeons"))):
        rows.append(dict(entry, ready=number < 3, error="", cleared=number == 0, passed=(6, 2, 0)[number] if number < 3 else 0,
                         total=6 if number < 3 else 0))
    return rows


class WindowSpy(QObject):
    """따로 창으로 뜨는 위젯의 이름을 shown 에 모음."""

    def __init__(self, shown):
        super().__init__()
        self.shown = shown

    def eventFilter(self, target, event):
        if event.type() == QEvent.Type.Show and target.isWidgetType() and target.isWindow():
            self.shown.append(type(target).__name__)
        return False


class ContrastTest(unittest.TestCase):
    def test_text_roles_read_on_every_background(self):
        """글자 역할은 쓰이는 모든 바탕에서 4.5:1 이상, 옅은 바탕 위의 같은 색 글자도 4.5:1 이상."""
        for scheme, tokens in theme.TOKENS.items():
            for ink in ("ink", "muted", "faint", "link"):
                for back in TEXT_BACKS:
                    self.assertGreaterEqual(contrast(tokens[ink], tokens[back]), 4.5, "%s: %s / %s" % (scheme, ink, back))
            for back in ("hero", "hero_alt"):
                self.assertGreaterEqual(contrast(tokens["accent_ink"], tokens[back]), 4.5, "%s: accent_ink / %s" % (scheme, back))
            for ink, back in WEAK.items():
                self.assertGreaterEqual(contrast(tokens[ink], tokens[back]), 4.5, "%s: %s / %s" % (scheme, ink, back))
            for ink in ("ok", "retry", "wrong"):
                for back in ("bg", "surface", "surface_alt"):
                    self.assertGreaterEqual(contrast(tokens[ink], tokens[back]), 4.5, "%s: %s / %s" % (scheme, ink, back))

    def test_new_backs_keep_text_readable(self):
        """새로 쓰는 바탕 위 글자: 판정 입력칸 약한 바탕 위 글·안내 글, 미응답 꼬리표, 진급 꼬리표, 강조 바탕 위 파란 글(붙은 칩·이어서 할 일 줄)."""
        pairs = [("ink", "wrong_weak"), ("ink", "ok_weak"), ("faint", "wrong_weak"), ("faint", "ok_weak"), ("blank", "surface_alt"),
                 ("selection_ink", "selection"), ("link", "emphasis_bg"), ("muted", "surface_alt"), ("primary_ink", "primary")]
        for scheme, tokens in theme.TOKENS.items():
            for ink, back in pairs:
                self.assertGreaterEqual(contrast(tokens[ink], tokens[back]), 4.5, "%s: %s / %s" % (scheme, ink, back))
            self.assertGreaterEqual(contrast(tokens["focus"], tokens["emphasis_bg"]), 3, "%s: focus / emphasis_bg" % scheme)

    def test_edges_and_marks_stand_out(self):
        """입력칸 테두리, 초점 테두리, 진행 막대 채움, 주 단추 면, 그래프 색은 바탕과 3:1 이상."""
        for scheme, tokens in theme.TOKENS.items():
            for mark in ("field_edge", "focus", "primary") + theme.SERIES:
                self.assertGreaterEqual(contrast(tokens[mark], tokens["surface"]), 3, "%s: %s / surface" % (scheme, mark))
            self.assertGreaterEqual(contrast(tokens["link"], tokens["track"]), 3, "%s: link / track" % scheme)
            self.assertGreaterEqual(contrast(tokens["field_edge"], tokens["bg"]), 3, "%s: field_edge / bg" % scheme)
            for one, other in itertools.combinations(theme.SERIES, 2):  # 트랙 색끼리도 구분됨
                a, b = QColor(tokens[one]), QColor(tokens[other])
                self.assertGreater(abs(a.hue() - b.hue()), 40, "%s: %s / %s" % (scheme, one, other))


class RuleTest(unittest.TestCase):
    """글자 크기·굵기·간격은 정한 값만 씀(설계 검사 C2, C3, C4)."""

    def test_font_sizes_come_from_the_type_scale(self):
        found = {}
        for path in V2_FILES:
            text = source(path)
            for value in re.findall(r"setPixelSize\((\d+)\)", text) + re.findall(r"font-size:\s*(\d+)px", text):
                found.setdefault(path, set()).add(int(value))
        for step in theme.TEXT_STEPS:  # 단추 글자와 꼬리표 높이는 스타일시트가 단계마다 TYPE 에서 채움
            theme.set_text(step)
            self.addCleanup(theme.set_text, "normal")
            sheet = theme.STYLE_V2 % theme.style_tokens("light")
            values = {int(value) for value in re.findall(r"font-size:\s*(\d+)px", sheet)}
            self.assertTrue(values and values <= sizes(), "theme.STYLE_V2 %s: %s" % (step, sorted(values - sizes())))
            self.assertIn("max-height: %dpx" % (theme.TYPE["caption"][1] + 2), sheet)
        theme.set_text("normal")
        for path, values in found.items():
            self.assertTrue(values <= sizes(), "%s: %s" % (path, sorted(values - sizes())))

    def test_weights_are_regular_or_bold(self):
        for value in re.findall(r"font-weight:\s*(\d+)", theme.STYLE_V2):
            self.assertIn(int(value), WEIGHTS)
        for path in V2_FILES:
            for value in re.findall(r"setWeight\((\d+)\)", source(path)):
                self.assertIn(int(value), WEIGHTS, path)

    def test_spacing_uses_the_space_tokens(self):
        allowed = set(theme.SPACE) | {0}
        for path in V2_FILES:
            text = source(path)
            calls = re.findall(r"setContentsMargins\(([^)]*)\)", text) + re.findall(r"setSpacing\(([^)]*)\)", text)
            calls += re.findall(r"addSpacing\(([^)]*)\)", text) + re.findall(r"\bbox\([^,()]+,\s*\(([^)]*)\)", text)
            for call in calls:
                for value in numbers(call):
                    self.assertIn(value, allowed, "%s: %s" % (path, call))

    def test_no_colour_values_outside_theme(self):
        for path in V2_FILES:
            self.assertEqual([], re.findall(r"#[0-9a-fA-F]{6}\b", source(path)), path)

    def test_journey_css_colours_are_plain_values(self):
        """여행 문서와 결과 칸 CSS 의 글자·바탕 색은 #rrggbb 나 transparent 만 씀(설계 10.1-23). doc_css 의 줄 간격 키 line 이
        같은 이름의 색 토큰을 가리므로 %(line)s 를 색으로 쓰면 116 이 들어가고 Qt 는 그 규칙을 말없이 버림."""
        mode = theme.state["mode"]
        self.addCleanup(theme.set_mode, mode)
        for scheme in ("light", "dark"):
            theme.set_mode(scheme)
            for name, css in (("journey_css", theme.journey_css()), ("result_css", theme.result_css())):
                values = re.findall(r"(?<![\w-])(?:background-)?color\s*:\s*([^;}]+)", css)
                self.assertTrue(values, name)
                for value in values:
                    self.assertRegex(value.strip(), r"\A(#[0-9a-f]{6}|transparent)\Z", "%s %s" % (scheme, name))


# 부모 없는 창 100개를 순환 참조로만 붙잡아 버려 두고, 스타일이 바뀌는 이벤트 안에서 자동 GC 가 돌 만큼 객체를 만듦
RESTYLE_WHILE_COLLECTING = """
import gc
from tests import guikit
from PyQt6.QtCore import QEvent
from PyQt6.QtWidgets import QLabel, QVBoxLayout, QWidget
from gui import theme


class Busy(QWidget):
    def event(self, event):
        if event.type() == QEvent.Type.StyleChange:
            gc.set_threshold(1)
            self.made = [[] for _ in range(64)]
        return super().event(event)


def abandon():
    window = QWidget()
    layout = QVBoxLayout(window)
    for _ in range(3):
        layout.addWidget(QLabel("x"))
    window.keep = window
    window.show()


gc.set_threshold(10 ** 9)
kept = [Busy() for _ in range(20)]
for window in kept:
    window.show()
for _ in range(100):
    abandon()
guikit.pump()
theme.set_text("larger")
print("restyled")
"""

# 200×120 창의 (150, 90) 에 20×10 빨간 칸을 두고, 화면 크기와 배율, 줄인 그림과 찍은 그대로의 그림에서 읽은 색을 적음
SHOT_AT_SCALE = """
from tests import guikit
from PyQt6.QtGui import QColor, QPalette
from PyQt6.QtWidgets import QWidget

def filled(parent, color):
    widget = QWidget(parent)
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(color))
    widget.setPalette(palette)
    widget.setAutoFillBackground(True)
    return widget

root = filled(None, "#ffffff")
root.resize(200, 120)
filled(root, "#ff0000").setGeometry(150, 90, 20, 10)
root.show()
guikit.pump()
screen, image = root.screen(), guikit.shot(root)
print(screen.geometry().width(), screen.geometry().height(), screen.devicePixelRatio(), image.width(), image.height(),
      image.pixelColor(160, 95).name(), image.pixelColor(140, 95).name(), root.grab().toImage().pixelColor(160, 95).name())
"""


class ScaleTest(unittest.TestCase):
    """화면 배율 1.5 로 띄운 프로세스에서 화면의 논리 크기가 800×800 으로 남고, guikit.shot 이 위젯 좌표의 색을 돌려줌."""

    @unittest.skipIf(sys.platform == "win32", "화면 없는 플랫폼의 설정 파일 경로를 Windows 에서 확인하지 않았음")
    def test_scaled_check_keeps_the_logical_screen_and_shot_reads_by_widget_coordinates(self):
        with tempfile.TemporaryDirectory() as directory:
            done = subprocess.run([sys.executable, "-c", SHOT_AT_SCALE], cwd=guikit.ROOT, env=check_gui.scaled_environment(1.5, directory),
                                  capture_output=True, encoding="utf-8", errors="replace", timeout=120)
        # 찍은 그대로의 그림은 300×180 이라 (160, 95) 가 빨간 칸 밖임
        self.assertEqual(done.stdout.split(), ["800", "800", "1.5", "200", "120", "#ff0000", "#ffffff", "#ffffff"], done.stderr)


class TextStepTest(unittest.TestCase):
    """글자 크기 단계. 크게는 모든 크기 +2, 더 크게는 +4 이고 줄 높이는 비례해 키워 4 단위에 맞춤."""

    def test_restyle_survives_collecting_abandoned_windows(self):
        """스타일을 다시 입히는 도중에 GC 가 버려진 창을 지우면 프로세스가 죽으므로 따로 띄운 프로세스의 종료 코드로 확인함."""
        done = subprocess.run([sys.executable, "-c", RESTYLE_WHILE_COLLECTING], cwd=guikit.ROOT, env=dict(os.environ, QT_QPA_PLATFORM="offscreen"),
                              capture_output=True, encoding="utf-8", errors="replace", timeout=120)
        self.assertEqual((done.returncode, done.stdout.strip()), (0, "restyled"), done.stderr)

    def test_steps_add_px_and_keep_line_heights_on_the_grid(self):
        self.assertEqual(theme.scaled_type("normal"), theme.BASE_TYPE)
        for step, extra in theme.TEXT_PX.items():
            scaled = theme.scaled_type(step)
            for role, (size, line, weight) in theme.BASE_TYPE.items():
                grown, grown_line, grown_weight = scaled[role]
                self.assertEqual((grown, grown_weight), (size + extra, weight), role)
                if extra:
                    self.assertEqual(grown_line % 4, 0, role)
                    self.assertTrue(grown + 3 <= grown_line <= grown * 2, (step, role, scaled[role]))
                    self.assertGreaterEqual(grown_line, line, role)
        self.assertEqual((theme.scaled_type("large")["body"], theme.scaled_type("larger")["body"]), ((19, 32, 400), (21, 36, 400)))
        self.assertEqual((theme.scaled_type("large")["headline"], theme.scaled_type("larger")["caption"]), ((24, 32, 700), (18, 28, 400)))

    def test_role_fonts_survive_a_restyle(self):
        """Qt 는 스타일을 다시 입힐 때 위젯 글꼴을 스타일을 처음 입힌 때의 글꼴로 되돌림. 역할 글꼴이 테마를 바꾼 뒤에도 남는지 봄."""
        self.addCleanup(theme.set_text, theme.state["text"])
        self.addCleanup(theme.set_mode, theme.state["mode"])
        theme.set_text("normal")
        theme.set_mode("light")
        root = kit.page(QWidget())
        self.addCleanup(root.deleteLater)
        self.addCleanup(root.close)
        box = kit.box(root)
        caption, body, late = kit.label("글자", "caption"), kit.para("문단"), kit.para("제목", "label")
        for widget in (caption, body, late):
            box.addWidget(widget)
        root.show()
        guikit.pump()
        kit.typed(late, "headline", True)  # 화면에 보인 뒤에 역할을 바꾼 부품
        for step in ("larger", "normal"):
            theme.set_text(step)
            kit.refont(root)
            for mode in ("dark", "light"):
                theme.set_mode(mode)
                guikit.pump()
                self.assertEqual([widget.font().pixelSize() for widget in (caption, body, late)],
                                 [theme.TYPE[role][0] for role in ("caption", "body", "headline")], (step, mode))

    def test_set_text_changes_type_and_falls_back_to_the_default(self):
        self.addCleanup(theme.set_text, "normal")
        theme.set_text("normal")
        self.assertTrue(theme.set_text("larger"))
        self.assertEqual((theme.state["text"], theme.TYPE["body"], theme.text_px(), theme.font("body").pixelSize()), ("larger", (21, 36, 400), 4, 21))
        self.assertFalse(theme.set_text("larger"))
        self.assertTrue(theme.set_text("huge"))
        self.assertEqual(theme.state["text"], theme.TEXT_DEFAULT)
        self.assertIn("body { font-size: 19px; }", theme.web_css())  # 문서 본문도 단계를 따름
        theme.set_text("normal")
        self.assertEqual((theme.TYPE, theme.text_px()), (theme.BASE_TYPE, 0))


class PartsTest(unittest.TestCase):
    """부품의 크기와 동작. 보통 글자에서 봄."""

    def setUp(self):
        self.addCleanup(theme.set_text, theme.state["text"])
        theme.set_text("normal")
        self.root = kit.page(QWidget())
        self.box = kit.box(self.root, (24, 24, 24, 24), 8)
        self.addCleanup(self.root.close)

    def show(self):
        self.root.resize(600, 400)
        self.root.show()
        guikit.pump()

    def test_button_heights_follow_the_scale(self):
        buttons = {scale: kit.button("단추", "primary", scale) for scale in ("l", "m", "s")}
        plain = kit.button("보조", "secondary", "m")
        text = kit.button("글자", "text", "s")
        for widget in list(buttons.values()) + [plain, text]:
            self.box.addWidget(widget)
        self.show()
        self.assertEqual({scale: button.height() for scale, button in buttons.items()}, {"l": 48, "m": 44, "s": 32})
        self.assertEqual((plain.height(), text.height()), (44, 32))
        self.assertEqual(buttons["l"].objectName(), "primary")

    def test_text_button_focus_remains_visible_in_both_themes(self):
        """Tab으로 글자 단추에 진입하면 초점 테두리가 보이고 크기·동작은 유지됨."""
        self.addCleanup(theme.set_mode, theme.state["mode"])
        previous = kit.button("이전 항목")
        target = kit.button("학습·사용 안내", "text")
        self.box.addWidget(previous)
        self.box.addWidget(target)
        clicked = []
        target.clicked.connect(lambda: clicked.append(True))
        self.show()
        for mode in ("light", "dark"):
            theme.set_mode(mode)
            previous.setFocus()
            guikit.pump()
            bounds = target.geometry()
            QTest.keyClick(previous, Qt.Key.Key_Tab)
            guikit.pump()
            self.assertTrue(target.hasFocus())
            self.assertEqual(bounds, target.geometry())
            picture = target.grab().toImage()
            self.assertTrue(guikit.near(picture.pixelColor(picture.width() // 2,
                                                          round(picture.devicePixelRatio())), "focus"), mode)
            self.assertEqual([], clicked)

    def test_rows_are_56_or_80_high_and_open_on_one_click(self):
        rows = kit.RowList()
        one = rows.add(kit.Row("한 줄", mark=kit.Dot("todo"), data="a"))
        two = rows.add(kit.Row("두 줄", "둘째 줄", "끝", kit.Dot("done"), data="b"))
        inert = rows.add(kit.Row("누를 수 없음", inert=True))
        self.box.addWidget(rows)
        self.show()
        self.assertEqual((one.height(), two.height()), (56, 80))
        opened = []
        two.clicked.connect(lambda: opened.append(two.data))
        guikit.click(two)
        self.assertEqual(opened, ["b"])
        self.assertFalse(inert.chevron.isVisible())
        self.assertEqual(len(rows.lines), 2)
        for key in (Qt.Key.Key_Return, Qt.Key.Key_Space):  # 키로도 열리고, 누르고 있어도 한 번만 열림
            QTest.keyClick(two, key)
        QApplication.sendEvent(two, QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Return, Qt.KeyboardModifier.NoModifier, "", True))
        self.assertEqual(opened, ["b", "b", "b"])
        inert.clicked.connect(lambda: opened.append("inert"))
        QTest.keyClick(inert, Qt.Key.Key_Return)
        self.assertEqual(opened, ["b", "b", "b"])
        rows.add_more(["준비 중 하나", "준비 중 둘"])
        guikit.pump()
        self.assertEqual(rows.more_btn.text(), "준비 중 2개 보기")
        guikit.click(rows.more_btn)
        self.assertTrue(rows.more_list.isVisible())
        self.assertEqual(rows.more_btn.text(), "접기")
        rows.clear()
        self.assertEqual((rows.rows, rows.more_btn), ([], None))

    def test_check_rows_toggle_from_the_whole_row_and_keep_the_marks(self):
        checks = kit.CheckList()
        checks.set_items([("첫 항목", "필수", "accent", "지난번 표시함", True), ("둘째 항목", "", "", "", False)])
        self.box.addWidget(checks)
        self.show()
        changed = []
        checks.changed.connect(lambda: changed.append(checks.marks()))
        self.assertEqual(checks.marks(), [1, 0])
        guikit.click(checks.rows[1])
        self.assertEqual(checks.marks(), [1, 1])
        checks.rows[0].setFocus()
        QTest.keyClick(checks.rows[0], Qt.Key.Key_Space)
        self.assertEqual(checks.marks(), [0, 1])
        self.assertEqual(len(changed), 2)
        checks.set_enabled(False)
        guikit.click(checks.rows[1])
        self.assertEqual(checks.marks(), [0, 1])  # 꺼진 목록은 바뀌지 않음
        self.assertGreaterEqual(checks.rows[0].height(), 48)
        self.assertTrue(checks.rows[0].tag.isVisible())
        self.assertFalse(checks.rows[1].tag.isVisible())

    def test_tabs_pick_one_and_report_the_number(self):
        tabs = kit.TabBar(["해설", "비교", "점검"])
        self.box.addWidget(tabs)
        self.show()
        picked = []
        tabs.picked.connect(picked.append)
        guikit.click(tabs.buttons[2])
        self.assertEqual(picked, [2])
        self.assertTrue(tabs.buttons[2].isChecked())
        self.assertFalse(tabs.buttons[0].isChecked())
        self.assertEqual(tabs.buttons[0].height(), 48)

    def test_next_card_has_the_only_primary_button(self):
        card = kit.NextCard()
        card.set_item("거래내역 불러오기", "라이브 코딩 미션 · 1단계 · 34분 남음", "이어 하기")
        self.box.addWidget(card)
        self.box.addWidget(kit.button("보조", "secondary", "l"))
        self.show()
        self.assertEqual(kit.visible_primary_buttons(self.root), [card.button])
        self.assertEqual(card.button.height(), 48)
        card.set_item("끝", "", "")
        self.assertFalse(card.button.isVisibleTo(self.root))

    def test_next_card_uses_current_margins_when_stacking_the_action(self):
        from PyQt6.QtWidgets import QBoxLayout
        card = kit.NextCard()
        card.set_item("다음 단원", "설명과 예제를 읽습니다.", "학습 시작")
        self.box.addWidget(card)
        self.show()
        minimum = 24 * theme.TYPE["body"][0]
        width = minimum + card.button.sizeHint().width() + card.row.spacing() + 80
        card.setFixedWidth(width)
        card.row.setContentsMargins(24, 16, 24, 16)
        card.arrange()
        self.assertEqual(card.row.direction(), QBoxLayout.Direction.LeftToRight)
        card.row.setContentsMargins(48, 16, 48, 16)
        card.arrange()
        self.assertEqual(card.row.direction(), QBoxLayout.Direction.TopToBottom)

    def test_compact_next_card_with_one_line_fits_the_minimum_height(self):
        """꼬리표·제목·설명 한 줄인 작은 카드는 테두리, 여백 16, 글 사이 4 로 쌓은 내용이 108 보다 작으면 108 이고 108 을 넘으면 내용만큼 커짐.
        글 높이는 sizeHint 로 읽음. 카드가 내용보다 크면 남는 높이가 글 높이에 더해져서 실제 높이로 더하면 최소 높이가 커진 결함을 잡지 못함.
        맥에서는 108 이 되고 굵은 글자 줄 높이가 큰 리눅스에서는 내용만큼 커짐."""
        card = kit.NextCard(compact=True)
        card.set_item("2회차", "작성한 문항 1개", "회차 시작")
        self.box.addWidget(card)
        self.box.addStretch(1)
        self.show()
        self.root.resize(1000, 400)  # 단추가 글 옆에 오는 폭
        guikit.pump()
        texts = [part.sizeHint().height() for part in (card.caption, card.title_box, card.line)]
        content = card.frameWidth() * 2 + 16 + texts[0] + 4 + texts[1] + 4 + texts[2] + 16
        self.assertEqual(card.height(), max(108, content))
        self.assertEqual(card.title_box.mapTo(card, QPoint(0, 0)).y() - card.caption.mapTo(card, QPoint(0, card.caption.height())).y(), 4)

    def test_compact_next_card_uses_a_badge_a_headline_and_an_m_button(self):
        """작은 다음 할 일 카드는 꼬리표 24, 주 단추 44, 최소 높이 108, 강조 바탕 한 색. 좁으면 단추를 글 아래로 내림."""
        from PyQt6.QtWidgets import QBoxLayout
        card = kit.NextCard(compact=True)
        card.caption.setText("다음 회차")
        card.set_item("2회차", "", "회차 시작")
        self.box.addWidget(card)
        self.box.addStretch(1)
        self.show()
        self.assertEqual((card.caption.objectName(), card.caption.text(), card.caption.height()), ("badge", "다음 회차", 24))
        self.assertEqual(card.title.property("role"), "headline")
        self.assertEqual(card.button.height(), theme.CONTROL["m"])
        self.assertGreaterEqual(card.height(), 108)
        self.assertEqual(kit.visible_primary_buttons(self.root), [card.button])
        self.assertEqual(card.row.direction(), QBoxLayout.Direction.LeftToRight)
        middle = card.button.geometry().center().y()
        self.assertLessEqual(abs(middle - card.height() / 2), 1)
        picture = self.root.grab().toImage()
        spot = card.mapTo(self.root, QPoint(card.width() // 2, card.height() - 4))
        self.assertTrue(guikit.near(picture.pixelColor(spot), "emphasis_bg"), picture.pixelColor(spot).name())
        card.setFixedWidth(12 * theme.TYPE["headline"][0])
        card.arrange()
        self.assertEqual(card.row.direction(), QBoxLayout.Direction.TopToBottom)
        card.set_item("끝", "", "")
        self.assertFalse(card.button.isVisibleTo(self.root))

    def test_dense_bars_are_56_and_64_with_24_side_margins(self):
        """dense 위 막대는 56, 아래 막대는 64 이고 좌우 여백 24. 기본 막대(64·80, 여백 32)는 그대로. 더 큰 글자에서도 m 단추가 64 막대에 들어감."""
        theme.set_text("larger")
        tops = {dense: kit.TopBar("← 학습 현황", "파이썬 스터디", dense=dense) for dense in (False, True)}
        for top in tops.values():
            top.add_right(kit.button("설정", "text", "s"), flush=True)
        bars = {dense: kit.BottomBar(dense=dense) for dense in (False, True)}
        for bar in bars.values():
            bar.add_action(kit.button("이전", "secondary", "m"))
            bar.add_action(kit.button("회차 제출", "primary", "m"))
        for widget in list(tops.values()) + list(bars.values()):
            self.box.addWidget(widget)
        self.show()
        self.assertEqual((tops[False].height(), tops[True].height()), (theme.CONTROL["topbar"], theme.CONTROL["topbar_dense"]))
        self.assertEqual((theme.CONTROL["topbar_dense"], theme.CONTROL["bottombar_dense"]), (56, 64))
        self.assertEqual(tops[True].row.getContentsMargins(), (24 - kit.FLUSH, 0, 24 - kit.FLUSH, 0))
        self.assertEqual(tops[False].row.getContentsMargins(), (kit.MARGIN - kit.FLUSH, 0, kit.MARGIN - kit.FLUSH, 0))
        self.assertEqual((bars[False].height(), bars[True].height()), (theme.CONTROL["bottombar"], theme.CONTROL["bottombar_dense"]))
        self.assertEqual(bars[True].row.getContentsMargins(), (24 - kit.FLUSH, 10, 24, 10))
        for bar in bars.values():
            for button in bar.actions.findChildren(QPushButton):
                self.assertEqual(button.height(), theme.CONTROL["m"], button.text())
                self.assertTrue(bar.rect().contains(button.geometry().translated(button.parentWidget().pos())), button.text())
        self.assertEqual(tops[True].property("density"), "dense")
        self.assertIsNone(tops[False].property("density"))

    def test_dense_area_rounds_cards_at_8_and_outlined_text_buttons_keep_focus(self):
        """dense 아래 카드는 모서리 8 이라 왼쪽 위 (3, 3) 이 카드 면이고 기본 카드(16)는 바탕임. 테두리 글자 단추는 border 테두리가 보이고
        Tab 초점이 오면 초점 색으로 바뀜. 테두리 없는 글자 단추는 그 자리가 바탕임."""
        area = kit.dense(QWidget())
        inner = kit.box(area, spacing=8)
        tight, _ = kit.card()
        loose, _ = kit.card()
        for widget in (tight, loose):
            widget.setFixedSize(120, 60)
        inner.addWidget(tight)
        self.box.addWidget(area)
        self.box.addWidget(loose)
        outlined = kit.button("설정", "text", "s")
        outlined.setProperty("outlined", True)
        plain = kit.button("오답 노트", "text", "s")
        holder = kit.button("앞 단추")  # 창이 뜨면 처음 초점이 갈 단추
        self.box.addWidget(holder)
        self.box.addWidget(outlined)
        self.box.addWidget(plain)
        self.box.addStretch(1)
        self.show()
        holder.setFocus()
        guikit.pump()

        def ink(widget, x, y):
            return guikit.shot(self.root).pixelColor(widget.mapTo(self.root, QPoint(x, y)))

        self.assertEqual(ink(tight, 3, 3), ink(tight, 60, 30))
        self.assertNotEqual(ink(loose, 3, 3), ink(loose, 60, 30))
        self.assertEqual(ink(loose, 3, 3), ink(self.root, 2, 2))
        top = (outlined.width() // 2, 0)
        self.assertTrue(guikit.near(ink(outlined, *top), "border"), ink(outlined, *top).name())
        self.assertTrue(guikit.near(ink(plain, plain.width() // 2, 0), "bg"))
        bounds = outlined.geometry()
        outlined.setFocus(Qt.FocusReason.TabFocusReason)
        guikit.pump()
        self.assertTrue(outlined.hasFocus())
        self.assertTrue(guikit.near(ink(outlined, *top), "focus"), ink(outlined, *top).name())
        self.assertEqual(bounds, outlined.geometry())
        later = kit.button("나중", "secondary", "m")  # 칠한 뒤에 dense 를 걸어도 아래 부품을 다시 칠함
        self.box.addWidget(later)
        guikit.pump()
        kit.dense(self.root)
        self.assertEqual(self.root.property("density"), "dense")
        self.assertEqual(later.height(), theme.CONTROL["m"])

    def test_card_head_puts_the_title_left_and_the_rest_centred_right(self):
        card, body = kit.card()
        action = kit.button("해설 보기", "secondary", "m")
        row, head = kit.card_head("단원별 학습", action)
        body.addLayout(row)
        self.box.addWidget(card)
        self.box.addStretch(1)
        self.show()
        self.assertEqual((head.text(), head.property("role")), ("단원별 학습", "headline"))
        self.assertLess(head.geometry().right(), action.geometry().left())
        self.assertEqual(action.geometry().right(), card.contentsRect().right() - 24)
        self.assertLessEqual(abs(head.geometry().center().y() - action.geometry().center().y()), 1)
        title = kit.para("긴 제목", "headline")
        self.assertIs(kit.card_head(title)[1], title)

    def test_stepper_and_dots_paint_every_state(self):
        stepper = kit.Stepper()
        stepper.set_steps([(0, "코드 설명", "done"), (1, "세 가지 화면", "now"), (2, "건너뜀", "skip"), (3, "", "lock")])
        self.box.addWidget(stepper)
        for state in ("progress", "review", "done", "todo", "ready", "series_web"):
            self.box.addWidget(kit.Dot(state))
        self.show()
        image = guikit.shot(stepper)
        self.assertEqual(stepper.height(), theme.CONTROL["stepper"] - 1)
        colors = {image.pixelColor(x, image.height() // 2).name() for x in range(0, image.width(), 2)}
        self.assertIn(theme.color("primary"), colors)  # 지금 단계의 원
        self.assertIn(theme.color("link"), colors)  # 끝난 구간의 선
        middle, link = image.height() // 2, theme.color("link")
        background = image.pixelColor(0, 1).name()
        line = [x for x in range(image.width()) if image.pixelColor(x, middle).name() == link and image.pixelColor(x, middle - 6).name() == background]
        self.assertTrue(line)
        shades = {image.pixelColor(x, y).name() for x in line for y in range(middle - 3, middle + 4)} - {background}
        self.assertEqual(shades, {link})  # 2px 연결선이 반 화소로 번진 옅은 줄 없이 그려짐
        for dot in self.root.findChildren(kit.Dot):
            middle = guikit.shot(dot).pixelColor(kit.MARK // 2, kit.MARK // 2).name()
            raw = dot.grab().toImage()  # 부드럽게 그린 2px 테두리는 배율에 따라 놓이는 화소가 달라, 가운데에서 4px 위 언저리의 가장 진한 화소를 봄
            ratio = raw.devicePixelRatio()
            ring = QRect(int((kit.MARK // 2 + .5) * ratio), round((kit.MARK // 2 - 5) * ratio), 1, round(3 * ratio))
            token = theme.color(kit.DOT_STATES.get(dot.state, dot.state))
            if dot.state == "todo":  # 테두리만 칠하고 가운데는 비움
                self.assertEqual(guikit.ink(raw, raw.pixelColor(0, 0), ring).name(), token)
                self.assertNotEqual(middle, token)
            elif dot.state != "done":  # done 은 가운데에 체크를 그림
                self.assertEqual(middle, token, dot.state)

    def test_dense_stepper_is_48_high(self):
        """dense 단계 표시는 48 줄 안(높이 47)에 그리고 지금 단계의 원이 보임. 기본 단계 표시(55)는 그대로."""
        stepper = kit.Stepper(dense=True)
        stepper.set_steps([(0, "먼저", "done"), (1, "", "now"), (2, "복습 질문", "lock")])
        self.box.addWidget(stepper)
        self.show()
        self.assertEqual(theme.CONTROL["stepper_dense"], 48)
        self.assertEqual(stepper.height(), theme.CONTROL["stepper_dense"] - 1)
        self.assertEqual(kit.Stepper().height(), theme.CONTROL["stepper"] - 1)
        image = stepper.grab().toImage()
        colors = {image.pixelColor(x, image.height() // 2).name() for x in range(0, image.width(), 2)}
        self.assertIn(theme.color("primary"), colors)

    def test_row_least_sets_the_floor_and_grows_with_the_text(self):
        """set_least 를 부른 줄은 max(least, 글 높이 + 2 * pad) 높이임. 부르지 않은 줄은 56·80 그대로.
        더 큰 글자에서도 글보다 낮아지지 않고, 줄바꿈 글은 줄 수만큼 늘어남."""
        for step in ("normal", "larger"):
            theme.set_text(step)
            plain = kit.Row("제목", "둘째 줄")
            one = kit.Row("제목")
            two = kit.Row("제목", "둘째 줄")
            for row in (one, two):
                row.set_least(56, pad=8, gap=4)
            long = kit.Row("줄바꿈할 긴 제목 " * 12, "둘째 줄", wrap=True)
            long.set_least(56, pad=8, gap=4)
            holder = QWidget()
            holder_box = kit.box(holder, spacing=8)
            for row in (plain, one, two, long):
                holder_box.addWidget(row)
            self.box.addWidget(holder)
            self.show()
            label_line, caption_line = theme.TYPE["label"][1], theme.TYPE["caption"][1]
            self.assertEqual(plain.height(), theme.CONTROL["row2"], step)
            self.assertEqual(one.height(), max(56, label_line + 16), step)
            self.assertEqual(two.height(), max(56, label_line + 4 + caption_line + 16), step)
            self.assertGreater(long.height(), two.height(), step)
            self.assertGreaterEqual(long.height(), long.title.height() + 4 + long.second.height() + 16, step)
            self.box.removeWidget(holder)
            holder.deleteLater()

    def test_separate_row_list_draws_boxes_without_lines(self):
        """separate 목록은 줄 사이 선 없이 8 을 띄우고 줄마다 separate 속성을 줌. dense 아래에서 줄은 surface 면의 상자이고
        모서리(1, 1)는 상자 밖 바탕임. least 를 주면 줄마다 그 최소 높이를 씀. 키보드 초점 테두리는 그대로 그림."""
        area = kit.dense(QWidget())
        inner = kit.box(area)
        rows = kit.RowList(separate=True, least=64, pad=8, gap=4)
        for name in ("첫째", "둘째", "셋째"):
            rows.add(kit.Row(name, "설명"))
        inner.addWidget(rows)
        self.box.addWidget(area)
        self.box.addStretch(1)
        holder = kit.button("앞 단추")
        self.box.insertWidget(0, holder)
        self.show()
        holder.setFocus()
        guikit.pump()
        self.assertEqual(rows.lines, [])
        self.assertEqual(rows.objectName(), "rows")
        self.assertEqual([row.property("separate") for row in rows.rows], [True, True, True])
        self.assertEqual(rows.rows[1].y() - rows.rows[0].geometry().bottom() - 1, 8)
        least = max(64, theme.TYPE["label"][1] + 4 + theme.TYPE["caption"][1] + 16)
        self.assertEqual([row.height() for row in rows.rows], [least] * 3)

        def ink(widget, x, y):
            return guikit.shot(self.root).pixelColor(widget.mapTo(self.root, QPoint(x, y)))

        first = rows.rows[0]
        self.assertTrue(guikit.near(ink(first, first.width() // 2, first.height() // 2), "surface"))
        self.assertTrue(guikit.near(ink(first, first.width() // 2, 0), "line"))
        self.assertEqual(ink(first, 1, 1), ink(self.root, 2, 2))
        first.setFocus(Qt.FocusReason.TabFocusReason)
        guikit.pump()
        self.assertTrue(guikit.near(ink(first, first.width() // 2, 1), "focus"))
        plain = kit.RowList()
        plain.add(kit.Row("하나"))
        plain.add(kit.Row("둘"))
        self.assertEqual((len(plain.lines), plain.objectName(), plain.rows[0].property("separate")), (1, "card", None))

    def test_outline_settings_borders_the_settings_button_once(self):
        """outline_settings 는 설정 단추에 테두리를 주고 위 막대 오른쪽 여백을 막대 여백(24)으로 되돌림. 두 번 불러도 그대로임."""
        page_widget = QWidget()
        page_box = kit.box(page_widget)
        page_widget.top = kit.TopBar("← 처음 화면", "", plain=True, dense=True)
        page_widget.settings_btn = page_widget.top.add_right(kit.button("설정", "text", "s"), flush=True)
        page_box.addWidget(page_widget.top)
        self.box.addWidget(page_widget)
        self.show()
        self.assertEqual(page_widget.top.row.getContentsMargins()[2], kit.DENSE_MARGIN - kit.FLUSH)
        kit.outline_settings(page_widget)
        kit.outline_settings(page_widget)
        self.assertTrue(page_widget.settings_btn.property("outlined"))
        self.assertEqual(page_widget.top.row.getContentsMargins()[2], kit.DENSE_MARGIN)
        kit.outline_settings(QWidget())  # 설정 단추가 없는 화면은 그냥 지나감

    def test_lock_dot_draws_a_padlock_in_the_mark_box(self):
        """잠김 점은 점 칸 20 안에 높이 16(2~18)의 자물쇠를 그림. faint 색 2px 고리와 그 아래 채운 몸통이 있고 고리 안은 비어 있음."""
        lock = kit.Dot("lock")
        self.box.addWidget(lock)
        self.show()
        image = guikit.shot(lock)
        faint, back = theme.color("faint"), image.pixelColor(0, 0).name()
        self.assertEqual((lock.width(), lock.height()), (kit.MARK, kit.MARK))
        for x, y in ((10, 14), (6, 16), (13, 11), (10, 3), (6, 8), (13, 8)):  # 몸통, 고리 꼭대기, 고리 양옆
            self.assertEqual(image.pixelColor(x, y).name(), faint, (x, y))
        self.assertNotEqual(image.pixelColor(10, 7).name(), faint)  # 고리 안
        for y in (0, 1, 18, 19):
            self.assertEqual({image.pixelColor(x, y).name() for x in range(kit.MARK)}, {back}, y)

    def test_new_rows_open_no_window_of_their_own(self):
        """목록 줄을 만들 때 부모 없는 글자나 꺾쇠가 잠깐 따로 창으로 뜨지 않음. 뜨면 화면의 창이 초점을 잃어 키보드로 고르던 것이 끊김."""
        rows = kit.RowList()
        self.box.addWidget(rows)
        self.show()
        shown = []
        spy = WindowSpy(shown)
        guikit.APP.installEventFilter(spy)
        self.addCleanup(guikit.APP.removeEventFilter, spy)
        rows.add(kit.Row("제목", "둘째 줄", "끝", kit.Dot("todo"), data="a"))
        rows.add(kit.Row("잠김", "여는 조건", "보스", kit.Dot("lock"), inert=True))
        guikit.pump()
        self.assertEqual([], shown)
        self.assertEqual([True, True, True], [part.isVisible() for part in (rows.rows[0].second, rows.rows[0].end, rows.rows[0].chevron)])
        self.assertFalse(rows.rows[1].chevron.isVisible())

    def test_new_parts_open_no_window_of_their_own(self):
        """제목 있는 위 막대, 꼬리표와 메모가 있는 체크 줄, 캡션 있는 그림도 만들 때 따로 창으로 뜨지 않음."""
        self.show()
        shown = []
        spy = WindowSpy(shown)
        guikit.APP.installEventFilter(spy)
        self.addCleanup(guikit.APP.removeEventFilter, spy)
        picture = QPixmap(40, 20)
        picture.fill(QColor("#336699"))
        data = QByteArray()
        buffer = QBuffer(data)
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        picture.save(buffer, "PNG")
        parts = [kit.TopBar("← 처음 화면", "제목"), kit.Check("글", "필수", "accent", "메모"), FigureView("", "그림 1. 캡션", data=bytes(data))]
        for part in parts:
            self.box.addWidget(part)
        guikit.pump()
        self.assertEqual([], shown)
        self.assertEqual([True] * 4, [part.isVisible() for part in (parts[0].title, parts[1].tag, parts[1].note, parts[2].caption)])

    def test_map_draws_round_nodes_name_pills_and_a_focus_ring(self):
        """던전 지도(gui/journey_map.MapView). 높이는 caption 줄 높이로 정하고(보통 370, 크게 378) 원 지름은 40. 이름 알약은 caption 줄
        높이이고 길보다 위에 surface 로 칠함. 바깥 열 이름 글은 [24, 폭 − 24] 안. 고른 원의 고리는 키보드 초점이면 focus 색, 아니면 ink.
        이름 알약을 눌러도 고름. 1024 창의 지도 폭(377)에서 이웃 알약 사이가 PILL_GAP 이상이고, 줄임표로 줄인 이름은 보통에서 하나,
        크게에서 셋."""
        for step, height, short in (("normal", 370, ["연결과 순서의 다리"]), ("large", 378, ["기억의 도서관", "연결과 순서의 다리", "속삭이는 사전"])):
            theme.set_text(step)
            root = kit.page(QWidget())
            self.addCleanup(root.close)
            box = kit.box(root)
            view = MapView()
            view.setFixedWidth(377)
            view.set_rows(map_rows(), "d01")
            box.addWidget(view)
            root.show()
            root.activateWindow()
            guikit.pump()
            view.clearFocus()  # 창이 켜질 때 첫 초점을 받으므로 먼저 뺌
            guikit.pump()
            self.assertEqual(view.height(), height, step)
            image = guikit.shot(view)
            center = view.nodes()[0][1].center().toPoint()
            filled = [x for x in range(center.x() - 30, center.x() + 30) if guikit.near(image.pixelColor(x, center.y()), "ok")]
            self.assertTrue(38 <= filled[-1] - filled[0] + 1 <= 40, (step, filled))  # 가운데 번호 글자는 빼고 양 끝 사이를 측정함
            self.assertTrue(guikit.near(image.pixelColor(center.x() + 24, center.y()), "ink"), (step, image.pixelColor(center.x() + 24, center.y()).name()))
            labels = view.labels()
            self.assertEqual({round(pill.height()) for _, pill, _, _ in labels}, {theme.TYPE["caption"][1]}, step)
            turn = view.nodes()[3][1].center()  # 넷째 던전에서 다섯째로 꺾는 세로 길이 넷째 이름 밑으로 지나감
            pill = labels[3][1]
            self.assertTrue(guikit.near(image.pixelColor(round(turn.x()), round(pill.top()) + 1), "surface"), step)
            for index, (_, _, text, _) in enumerate(labels):
                if MapView.spot(index)[1] in (0, COLUMNS - 1):
                    self.assertGreaterEqual(text.left(), 24, (step, index))
                    self.assertLessEqual(text.right(), view.width() - 24, (step, index))
            for line in range(4):
                pills = sorted((pill for index, (_, pill, _, _) in enumerate(labels) if MapView.spot(index)[0] == line), key=lambda p: p.left())
                for one, other in zip(pills, pills[1:]):
                    self.assertGreaterEqual(other.left() - one.right(), PILL_GAP, (step, line))
            self.assertEqual([row["title"] for row, (_, _, _, name) in zip(view.rows, labels) if name != row["title"]], short, step)
            self.assertEqual([], [name for _, _, _, name in labels if name.endswith(" …")], "줄임표 앞에 띄어쓰기가 남지 않음")
            picked = []
            view.picked.connect(picked.append)
            name = labels[5][1]
            QTest.mouseClick(view, guikit.LEFT, pos=QPoint(round(name.right()) - 3, round(name.center().y())))
            self.assertEqual(picked, ["d06"], step)
            view.set_selected("d01")
            view.clearFocus()
            view.setFocus(Qt.FocusReason.TabFocusReason)  # 마우스로 누른 초점은 글자색 고리라 키보드 초점으로 다시 줌
            guikit.pump()
            self.assertTrue(view.hasFocus(), step)
            image = guikit.shot(view)
            self.assertTrue(guikit.near(image.pixelColor(center.x() + 24, center.y()), "focus"), step)

    def test_splitter_keeps_and_remembers_the_ratio(self):
        """끌어 옮기는 칸 나누기의 손잡이 폭은 24(세로 나누기 16)이고 가운데에 무늬가 있음. 가로 칸은 320 아래로 줄지 않음. 옮긴 몫은 설정에
        0~1 값으로 남고 창이 커져도 그 몫을 지킴. 같은 key 로 다시 만들면 그 몫으로 시작함. 두 번 누르면 처음 몫으로 돌아감.
        잠그면 끌리지 않고 무늬가 사라짐."""
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder, True)
        settings = QSettings(os.path.join(folder, "split.ini"), QSettings.Format.IniFormat)
        wide = kit.splitter(Qt.Orientation.Horizontal, "test/split", 0.5, settings=settings)
        tall = kit.splitter(Qt.Orientation.Vertical, "test/split_v", 340 / 608, 16, settings)
        for split in (wide, tall):
            split.addWidget(QWidget())
            split.addWidget(QWidget())
            self.box.addWidget(split, 1)
        self.root.resize(900, 700)
        self.root.show()
        guikit.pump()
        handle = wide.handle(1)
        self.assertEqual((handle.width(), tall.handle(1).height()), (24, 16))
        self.assertEqual((wide.widget(0).minimumWidth(), tall.widget(0).minimumHeight()), (kit.PANE_MIN, 0))
        self.assertLessEqual(abs(wide.sizes()[0] - wide.sizes()[1]), 1)
        self.assertAlmostEqual(tall.sizes()[0] / sum(tall.sizes()), 340 / 608, delta=0.01)
        middle = QPoint(handle.width() // 2, handle.height() // 2)
        self.assertEqual(guikit.shot(handle).pixelColor(middle).name(), theme.color("border"))
        self.assertEqual(guikit.shot(handle).pixelColor(2, 2).name(), theme.color("bg"))
        QTest.mouseMove(handle, middle)  # 올리면 무늬가 짙어짐
        guikit.pump()
        self.assertEqual(guikit.shot(handle).pixelColor(middle).name(), theme.color("scroll_hover"))
        guikit.drag(handle, -100)
        ratio = wide.sizes()[0] / sum(wide.sizes())
        self.assertLess(ratio, 0.45)
        self.assertAlmostEqual(float(settings.value("test/split")), ratio, places=3)
        self.root.resize(1300, 700)
        guikit.pump()
        self.assertAlmostEqual(wide.sizes()[0] / sum(wide.sizes()), ratio, delta=0.005)
        self.assertAlmostEqual(kit.splitter(Qt.Orientation.Horizontal, "test/split", 0.5, settings=settings).ratio, ratio, places=3)
        QTest.mouseDClick(wide.handle(1), guikit.LEFT, Qt.KeyboardModifier.NoModifier, middle)
        guikit.pump()
        self.assertLessEqual(abs(wide.sizes()[0] - wide.sizes()[1]), 1)
        self.assertEqual(float(settings.value("test/split")), 0.5)
        before = wide.sizes()
        wide.set_locked(True)
        guikit.drag(wide.handle(1), -150)
        self.assertEqual(wide.sizes(), before)
        self.assertEqual(float(settings.value("test/split")), 0.5)
        self.assertEqual(guikit.shot(wide.handle(1)).pixelColor(middle).name(), theme.color("bg"))
        self.assertEqual(wide.handle(1).cursor().shape(), Qt.CursorShape.ArrowCursor)
        wide.set_locked(False)
        guikit.drag(wide.handle(1), -150)
        self.assertLess(wide.sizes()[0], before[0])
        self.assertEqual(wide.handle(1).cursor().shape(), Qt.CursorShape.SplitHCursor)
        for bad in ("넓게", 1.5, 0):  # 0~1 사이의 수가 아니면 처음 몫으로 시작함
            settings.setValue("test/split", bad)
            self.assertEqual(kit.splitter(Qt.Orientation.Horizontal, "test/split", 0.5, settings=settings).ratio, 0.5)
        self.assertEqual(kit.splitter(Qt.Orientation.Horizontal, ratio=0.4).ratio, 0.4)  # 설정이 없으면 기억하지 않음

    def test_banner_action_sits_right_of_the_text(self):
        """띠의 행동 단추는 글 오른쪽의 보조 단추 m 임. 보통·큰 글자에서 높이 44임. 바탕은 띠 바탕과 구분되는 surface 이고
        꺼지면 띠가 비치며 글만 faint 가 됨. 글이 한 줄이면 단추와 같은 가운데 높이에 옴. 두 줄이면 앞 낱말이 첫 줄에 붙고 글이 잘리지 않음.
        단추가 없는 띠의 action 은 None."""
        plain = kit.banner("단추 없는 띠입니다.", "warning")
        one = kit.banner("보스 문제가 열렸습니다.", "success", action="보스 풀기")
        two = kit.banner("처음으로 통과했습니다. 해설이 열렸습니다. " * 3, "success", action="해설 보기")
        for banner in (plain, one, two):
            self.box.addWidget(banner)
        self.box.addStretch(1)
        self.root.resize(600, 500)
        self.root.show()
        guikit.pump()
        self.assertIsNone(plain.action)
        for banner in (one, two):
            button = banner.action
            self.assertEqual((button.height(), button.objectName(), button.property("scale")), (44, "", "m"))
            self.assertGreater(button.x(), banner.text.mapTo(banner, QPoint(banner.text.width(), 0)).x())
            image = guikit.shot(banner)
            self.assertEqual(image.pixelColor(button.x() + 8, button.y() + 20).name(), theme.color("surface"))
            self.assertEqual(image.pixelColor(4, banner.height() // 2).name(), theme.color("ok_weak"))
        self.assertLessEqual(abs(one.text.mapTo(one, QPoint(0, one.text.height() // 2)).y() - (one.action.y() + 22)), 2)
        self.assertEqual(one.height(), 12 + 44 + 12)
        self.assertGreaterEqual(two.text.height(), two.text.heightForWidth(two.text.width()))
        self.assertGreater(two.text.height(), 44)
        mark_center = two.word.mapTo(two.pair, QPoint()).y() + two.word.sizeHint().height() / 2
        text_center = two.text.mapTo(two.pair, QPoint()).y() + two.pair.text_center()
        self.assertLessEqual(abs(mark_center - text_center), 1)
        one.action.setEnabled(False)
        guikit.pump()
        image = guikit.shot(one)
        button = one.action.geometry()
        self.assertEqual(image.pixelColor(button.x() + 8, button.y() + 20).name(), theme.color("ok_weak"))
        self.assertEqual(guikit.ink(image, theme.color("ok_weak"), button.adjusted(12, 8, -12, -8)).name(), theme.color("faint"))
        theme.set_text("large")
        kit.refont(self.root)
        guikit.pump()
        self.assertEqual((one.action.height(), one.action.font().pixelSize()), (44, 19))

    def test_chips_on_the_background_and_switched_off(self):
        """바탕 위 칩(onbg)은 높이 44이고 평소에는 바탕이 비치며 고르면 흰 알약(surface)이 됨. 꺼진 칩은 고른 알약을 남기고 글만
        faint 로 바뀜. 표준 칩과 바탕 위 칩의 고름·안 고름 넷을 밝게·어둡게에서 봄."""
        self.addCleanup(theme.set_mode, "light")
        chips = {}
        for onbg in (False, True):
            for checked in (False, True):
                for enabled in (True, False):
                    chip = kit.chip("Python", onbg=onbg)
                    chip.setChecked(checked)
                    chip.setEnabled(enabled)
                    self.box.addWidget(chip, 0, Qt.AlignmentFlag.AlignLeft)
                    chips[onbg, checked, enabled] = chip
        self.root.resize(600, 520)
        self.show()
        backs = {(False, False): "surface", (False, True): "selection", (True, False): "bg", (True, True): "surface"}
        offs = {(False, False): "primary_off", (False, True): "selection", (True, False): "bg", (True, True): "surface"}
        for scheme in ("light", "dark"):
            theme.set_mode(scheme)
            guikit.pump()
            image = guikit.shot(self.root)
            for (onbg, checked, enabled), chip in chips.items():
                where = (scheme, onbg, checked, enabled)
                self.assertEqual(chip.height(), 44, where)
                self.assertEqual(chip.property("onbg"), True if onbg else None, where)
                box = chip.geometry()
                back = theme.color((backs if enabled else offs)[onbg, checked])
                self.assertEqual(image.pixelColor(box.x() + 8, box.y() + 20).name(), back, where)
                if not enabled:
                    self.assertEqual(guikit.ink(image, back, box.adjusted(16, 8, -16, -8)).name(), theme.color("faint"), where)

    def test_flat_scroll_area_in_a_card_keeps_the_round_corners(self):
        """카드 끝까지 닿는 스크롤 칸은 flat 이면 바탕을 칠하지 않아 카드의 둥근 모서리가 보임. flat 이 아니면 칸 바탕(surface)이 모서리를 덮음."""
        from gui.docview import DocView
        views = {}
        for flat in (True, False):
            card, card_box = kit.card(0, 0)
            view = DocView(flat=flat)
            view.set_markdown("본문 문단", "", "python")
            card_box.addWidget(view)
            self.box.addWidget(card, 1)
            views[flat] = card
        self.root.resize(500, 500)
        self.show()
        image = guikit.shot(self.root)
        for flat, card in views.items():
            box = card.geometry()
            corners = {image.pixelColor(x, y).name() for x, y in ((box.left() + 1, box.top() + 1), (box.right() - 1, box.top() + 1),
                                                                (box.left() + 1, box.bottom() - 1), (box.right() - 1, box.bottom() - 1))}
            self.assertEqual(corners, {theme.color("bg" if flat else "surface")}, flat)
            self.assertEqual(image.pixelColor(box.center()).name(), theme.color("surface"), flat)

    def test_code_editor_keeps_a_small_find_bar_and_a_round_corner(self):
        """새 규칙 안의 편집기는 모서리가 12 이고 줄 번호 칸이 그 모서리 밖으로 나오지 않음. 찾기 막대는 입력칸·단추 규칙(46·36)을
        받지 않아 높이가 40 이하이고 단추 글자는 코드 크기(보통 15, 크게 17)임."""
        from gui.editor import CodeEditor, FindBar
        editor = CodeEditor()
        editor.setPlainText("answer = 0\n" * 30)
        self.box.addWidget(editor)
        bar = FindBar(editor, self.root)
        self.show()
        for step in ("normal", "large"):
            theme.set_text(step)
            bar.reveal()
            guikit.pump()
            self.assertLessEqual(bar.height(), 40, step)
            self.assertEqual(bar.prev_btn.font().pixelSize(), theme.TYPE["code"][0], step)
            bar.dismiss()
        guikit.pump()
        image = guikit.shot(self.root)
        box = editor.geometry()
        for x, y in ((box.left() + 2, box.top() + 2), (box.left() + 2, box.bottom() - 2), (box.right() - 2, box.top() + 2)):
            self.assertEqual(image.pixelColor(x, y).name(), theme.color("bg"), (x, y))  # 모서리 6 이면 편집기 색
        self.assertEqual(image.pixelColor(box.left() + 4, box.top() + 20).name(), theme.EDITOR["gutter"])

    def test_para_grows_with_its_text_and_keeps_px_line_height(self):
        text = kit.para("긴 안내 글입니다. " * 20)
        short = kit.label("짧은 글", "caption", "secondary")
        self.box.addWidget(text)
        self.box.addWidget(short)
        self.show()
        guikit.pump()
        self.assertEqual((text.line, text.font().pixelSize()), (28, 17))
        self.assertGreater(text.height(), 28 * 3)
        self.assertEqual(short.property("tone"), "secondary")
        self.assertEqual(short.font().pixelSize(), 14)
        text.setText("한 줄 글")  # 폭이 그대로여도 긴 글의 높이가 남지 않음
        guikit.pump()
        self.assertLessEqual(max(text.heightForWidth(text.width()), text.minimumSizeHint().height()), 28)

    def test_para_in_a_card_gets_its_whole_wrapped_height(self):
        """카드 안에 겹친 상자에서도 긴 글이 줄바꿈한 높이를 다 받음. Para 의 최소 높이 알림이 꺼지면 아래가 잘림."""
        card, card_box = kit.card(24, 8)
        text = kit.para("긴 안내 글입니다. " * 30)
        card_box.addWidget(text)
        self.box.addWidget(card)
        self.box.addStretch(1)
        self.root.resize(420, 300)  # 글이 다 들어가기에 모자란 높이를 달라고 해도 창이 글 높이만큼은 커져야 함
        self.root.show()
        guikit.pump()
        self.assertGreaterEqual(text.height(), text.heightForWidth(text.width()))

    def test_refont_follows_the_text_step(self):
        """글자 크기 단계를 바꾼 뒤 refont 가 문단·이름표·목록 줄·꼬리표·시계·체크 상자의 글꼴과 크기를 지금 단계로 다시 줌."""
        text = kit.para("긴 안내 글입니다. " * 10)
        short = kit.label("짧은 글", "caption", "secondary")
        rows = kit.RowList()
        row = rows.add(kit.Row("제목", "둘째 줄"))
        tag = kit.badge("통과", "success")
        clock_box, _, num = kit.clock()
        checks = kit.CheckList()
        checks.set_items([("항목", "", "", "", False)])
        for widget in (text, short, rows, tag, clock_box, checks):
            self.box.addWidget(widget)
        self.show()
        narrow = num.minimumWidth()
        theme.set_text("larger")
        kit.refont(self.root)
        guikit.pump()
        self.assertEqual((text.font().pixelSize(), text.line, short.font().pixelSize()), (21, 36, 18))
        self.assertEqual((row.title.font().pixelSize(), row.title.height(), row.second.height()), (21, 28, 28))
        self.assertEqual((tag.font().pixelSize(), tag.height(), checks.rows[0].box.height()), (18, 30, 36))
        self.assertGreater(num.minimumWidth(), narrow)
        self.assertGreater(text.height(), 36 * 3)
        theme.set_text("normal")
        kit.refont(self.root)
        guikit.pump()
        self.assertEqual((text.font().pixelSize(), text.line, row.title.height(), tag.height(), num.minimumWidth()), (17, 28, 24, 24, narrow))

    def test_web_documents_use_the_type_scale(self):
        """웹 문서의 본문·제목·코드 글자가 설계 크기(17·22·15)이고, 코드 상자 칸은 둥근 바탕을 덮지 않게 투명함."""
        import mdlite
        from gui.docview import TextPiece
        piece = TextPiece(mdlite.to_html("# 제목\n\n본문 문단\n\n```js\nconst a = 1;\n```\n"), theme.web_css())
        sizes = {}
        block = piece.document().begin()
        while block.isValid():
            if block.text().strip():
                sizes[block.text()] = block.begin().fragment().charFormat().font().pixelSize()
            block = block.next()
        self.assertEqual((sizes["제목"], sizes["본문 문단"], sizes["const a = 1;"]),
                         (theme.TYPE["headline"][0], theme.TYPE["body"][0], theme.TYPE["code"][0]))
        self.assertIn("td.codebox { background-color: transparent;", theme.web_css().split("body { font-size: 17px; }")[1])

    def test_code_fields_keep_the_code_font_size(self):
        """새 화면의 입력칸 규칙이 글자 크기를 정하지 않아, 코드 칸(원문 상자, 비교, 설치 로그)에 준 코드 글꼴 크기가 남음."""
        from PyQt6.QtWidgets import QPlainTextEdit
        edit = QPlainTextEdit("const a = 1")
        edit.setObjectName("plain")
        edit.setFont(theme.code_font(-1))
        self.box.addWidget(edit)
        self.show()
        self.assertEqual(edit.font().pixelSize(), theme.code_font(-1).pixelSize())

    def test_message_dialog_roles(self):
        """되돌릴 수 없는 확인 창은 오른쪽 끝이 빨간 옅은 단추이고 Enter 로 눌리지 않음. 안내 창의 확인 단추는 Enter 로 눌림."""
        ask = dialogs.MessageDialog(None, "실전 끝내기", "지금 코드로 마지막 검사를 합니다.", (("끝내기", "finish", "danger"), ("닫기", "")))
        ask.show()
        guikit.pump()
        self.addCleanup(ask.close)
        self.assertEqual(ask.buttons["finish"].objectName(), "danger")
        self.assertEqual(ask.buttons[""].objectName(), "")
        self.assertFalse(ask.buttons["finish"].isDefault())
        self.assertEqual(ask.property("ui"), "2")
        self.assertEqual(ask.buttons["finish"].height(), 48)
        self.assertGreater(ask.buttons["finish"].x(), ask.buttons[""].x())
        plain = dialogs.MessageDialog(None, "알림", "글")
        plain.show()
        guikit.pump()
        self.addCleanup(plain.close)
        self.assertEqual(plain.buttons["ok"].objectName(), "primary")
        self.assertTrue(plain.buttons["ok"].isDefault())
        self.assertLessEqual(plain.width(), 560)
        self.assertGreaterEqual(plain.width(), 480)

    def test_message_dialog_buttons_keep_their_whole_label(self):
        """글자가 긴 단추도 어느 글자 크기에서나 잘리지 않음. 한 줄에 들어가지 않으면 한 줄에 하나씩 쌓고 첫 번째(주 단추)를 위에 둠."""
        long = (("다른 컴퓨터의 풀이 가져오기", "remote"), ("이 컴퓨터 풀이로 올리기", "local"), ("나중에 정하기", ""))
        three = (("이어서 하기", "resume"), ("처음부터 다시 받기", "again", "danger_text"), ("닫기", ""))
        self.addCleanup(theme.set_text, "normal")
        for step in theme.TEXT_STEPS:
            theme.set_text(step)
            for buttons, detail in ((long, "자세한 출력"), ((("다시 찾기", "find"), ("Node 위치 지정…", "pick"), ("닫기", "")), ""), (three, "")):
                ask = dialogs.MessageDialog(None, "알림", "글", buttons, detail=detail)
                ask.show()
                guikit.pump()
                self.addCleanup(ask.close)
                self.assertLessEqual(ask.width(), 560)
                self.assertGreaterEqual(ask.height(), ask.layout().totalHeightForWidth(ask.width()), step)
                for button in ask.buttons.values():
                    self.assertTrue(button.isVisible())
                    self.assertGreaterEqual(button.width(), button.sizeHint().width(), "%s: %s" % (step, button.text()))
                    self.assertLessEqual(button.geometry().right(), ask.width() - 32)
                    self.assertEqual(button.font().pixelSize(), theme.TYPE["label"][0], step)
        theme.set_text("normal")
        stacked = [ask_button.y() for ask_button in self.stacked(long)]
        self.assertEqual(stacked, sorted(stacked))  # 첫 번째 단추가 맨 위

    def stacked(self, buttons):
        ask = dialogs.MessageDialog(None, "알림", "글", buttons)
        ask.show()
        guikit.pump()
        self.addCleanup(ask.close)
        return [ask.buttons[item[1]] for item in buttons]


class LayoutPartsTest(unittest.TestCase):
    """번호 칩, 줄 앞 위젯, 옆 글, 줄무늬 목록, 붙은 칩 묶음, 판정 입력칸 바탕, 실행 결과 칸, 판정 표. 보통 글자 밝은 테마에서 봄."""

    def setUp(self):
        self.addCleanup(theme.set_text, theme.state["text"])
        self.addCleanup(theme.set_mode, theme.state["mode"])
        theme.set_text("normal")
        theme.set_mode("light")
        self.root = kit.page(QWidget())
        self.box = kit.box(self.root, (24, 24, 24, 24), 8)
        self.addCleanup(self.root.close)

    def show(self, width=720, height=480):
        self.root.resize(width, height)
        self.root.show()
        guikit.pump()

    def ink(self, widget, x, y):
        return guikit.shot(self.root).pixelColor(widget.mapTo(self.root, QPoint(x, y)))

    def test_number_chip_keeps_two_digit_width_and_follows_the_text_step(self):
        """번호 칩은 꼬리표 높이(caption 줄 높이 + 2, 24 이상)이고 한 자리와 두 자리 번호의 폭이 같음. 글자 단계를 키우면 높이와 폭이 같이 커짐."""
        heights = []
        for step in ("normal", "larger"):
            theme.set_text(step)
            one, two = kit.number_chip("3"), kit.number_chip("12", "accent")
            for chip in (one, two):
                self.box.addWidget(chip, 0, Qt.AlignmentFlag.AlignLeft)
            self.show()
            kit.refont(self.root)
            guikit.pump()
            self.assertEqual((one.objectName(), one.property("number"), one.text()), ("badge", True, "3"), step)
            self.assertEqual(one.height(), max(24, theme.TYPE["caption"][1] + 2), step)
            self.assertEqual(one.width(), two.width(), step)
            self.assertGreaterEqual(two.width(), two.fontMetrics().horizontalAdvance("00") + 16, step)
            heights.append(one.height())
            if step == "normal":
                self.assertTrue(guikit.near(self.ink(two, 3, two.height() // 2), "selection"))
                self.assertIsNone(kit.number_chip("1", "neutral").property("tone"))
        self.assertLess(heights[0], heights[1])
        theme.set_text("normal")
        solid = kit.number_chip("4", "solid")  # 이어서 할 일 줄의 채운 칩
        self.box.addWidget(solid, 0, Qt.AlignmentFlag.AlignLeft)
        self.show()
        self.assertTrue(guikit.near(self.ink(solid, 3, solid.height() // 2), "primary"))

    def test_row_lead_sits_between_the_mark_and_the_text(self):
        """lead 를 주면 상태 점 다음, 제목 앞에 놓임. 주지 않은 줄은 제목 자리가 그대로임. 높이·클릭은 그대로임."""
        rows = kit.RowList()
        lead = kit.number_chip("07", "accent")
        with_lead = rows.add(kit.Row("문제", "둘째 줄", mark=kit.Dot("todo"), lead=lead))
        plain = rows.add(kit.Row("문제", "둘째 줄", mark=kit.Dot("todo")))
        self.box.addWidget(rows)
        self.show()
        self.assertIs(with_lead.lead, lead)
        self.assertIsNone(plain.lead)
        self.assertGreater(lead.x(), with_lead.mark.geometry().right())
        title_x = with_lead.title.mapTo(with_lead, QPoint(0, 0)).x()
        self.assertGreaterEqual(title_x, lead.geometry().right() + 12)
        self.assertEqual(plain.title.mapTo(plain, QPoint(0, 0)).x(), kit.ROW_TEXT)
        self.assertEqual((with_lead.height(), plain.height()), (theme.CONTROL["row2"], theme.CONTROL["row2"]))
        self.assertLessEqual(abs(lead.geometry().center().y() - with_lead.height() / 2), 1)
        opened = []
        with_lead.clicked.connect(lambda: opened.append(True))
        guikit.click(with_lead)
        self.assertEqual(opened, [True])

    def test_next_card_side_text_sits_right_of_the_title_and_drops_below_when_narrow(self):
        """옆 글은 처음에 숨어 있고 set_side 로 제목 오른쪽 같은 줄에 옴. 좁은 카드에서는 제목 아래로 내려가고 빈 글이면 숨음.
        plain_next 카드는 surface 바탕임. 옆 글이 생겨도 카드 높이는 108 아래로 줄지 않음."""
        from PyQt6.QtWidgets import QBoxLayout
        card = kit.NextCard(compact=True)
        card.setProperty("plain_next", True)
        card.set_item("반복문", "", "이어서 풀기")
        self.box.addWidget(card)
        self.box.addStretch(1)
        self.show(1000)
        self.assertFalse(card.side.isVisibleTo(card))
        card.set_side("파이썬 스터디 3회차")
        guikit.pump()
        self.assertTrue(card.side.isVisibleTo(card))
        self.assertEqual(card.title_row.direction(), QBoxLayout.Direction.LeftToRight)
        self.assertGreater(card.side.x(), card.title.geometry().right())
        self.assertLessEqual(abs(card.side.geometry().center().y() - card.title.geometry().center().y()), 2)
        self.assertGreaterEqual(card.height(), 108)
        self.assertEqual(card.title.text(), "반복문")
        self.assertTrue(guikit.near(self.ink(card, card.width() // 2, card.height() - 4), "surface"))
        card.setFixedWidth(220)
        guikit.pump()
        card.arrange()
        guikit.pump()
        self.assertEqual(card.title_row.direction(), QBoxLayout.Direction.TopToBottom)
        self.assertGreater(card.side.y(), card.title.geometry().bottom())
        card.set_side("")
        self.assertFalse(card.side.isVisibleTo(card))

    def test_striped_row_list_shades_every_second_row_without_lines(self):
        """striped 목록은 줄 사이 선이 없고 둘째·넷째 줄에 stripe 속성과 surface_alt 바탕을 줌. 첫째 줄은 카드 바탕(surface)임."""
        rows = kit.RowList(striped=True)
        for name in ("하나", "둘", "셋", "넷"):
            rows.add(kit.Row(name, inert=True))
        self.box.addWidget(rows)
        self.box.addStretch(1)
        self.show()
        self.assertEqual(rows.lines, [])
        self.assertEqual([row.property("stripe") for row in rows.rows], [None, True, None, True])
        first, second = rows.rows[:2]
        self.assertTrue(guikit.near(self.ink(second, second.width() // 2, second.height() // 2), "surface_alt"))
        self.assertTrue(guikit.near(self.ink(first, first.width() // 2, first.height() // 2), "surface"))
        self.assertEqual(second.y(), first.geometry().bottom() + 1)

    def test_segmented_chips_touch_and_keep_one_checked(self):
        """붙은 칩 묶음은 칩 사이 간격이 0 이고 양 끝 칩에 seg 속성이 붙음. 누르면 하나만 골라지고 고른 칩은 soft 면 emphasis_bg,
        solid 면 primary 바탕임. 묶음 테두리는 line 색임."""
        from PyQt6.QtWidgets import QButtonGroup, QHBoxLayout
        groups = {}
        for kind in ("soft", "solid"):
            holder = QWidget()
            row = QHBoxLayout(holder)
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(8)
            group = QButtonGroup(holder)
            chips = [kit.chip(name) for name in ("Python", "JavaScript", "Node.js")]
            for chip in chips:
                group.addButton(chip)
                row.addWidget(chip)
            chips[0].setChecked(True)
            self.assertIs(kit.segmented(holder, kind), holder)
            self.box.addWidget(holder, 0, Qt.AlignmentFlag.AlignLeft)
            groups[kind] = (holder, chips)
        self.box.addStretch(1)
        self.show()
        for kind, (holder, chips) in groups.items():
            self.assertEqual(holder.layout().spacing(), 0)
            self.assertEqual([chip.property("seg") for chip in chips], ["first", "middle", "last"])
            self.assertEqual(chips[1].x(), chips[0].geometry().right() + 1, kind)
            guikit.click(chips[1])
            self.assertEqual([chip.isChecked() for chip in chips], [False, True, False], kind)
            back = {"soft": "emphasis_bg", "solid": "primary"}[kind]
            self.assertTrue(guikit.near(self.ink(chips[1], chips[1].width() // 2, 6), back), kind)
            self.assertTrue(guikit.near(self.ink(holder, holder.width() // 2, 0), "line"), kind)

    def test_judged_line_edit_gets_a_weak_background(self):
        """판정한 입력칸(읽기 전용)은 테두리와 같은 색 계열의 약한 바탕(wrong_weak·ok_weak)을 칠함. 판정 전과 고칠 수 있는 칸은 surface 임."""
        from PyQt6.QtWidgets import QLineEdit
        fields = {tone: QLineEdit("답") for tone in ("", "danger", "success")}
        for tone, field in fields.items():
            field.setReadOnly(True)
            self.box.addWidget(field)
            kit.set_tone(field, tone)
        self.box.addStretch(1)
        self.show()
        for tone, back in (("", "surface"), ("danger", "wrong_weak"), ("success", "ok_weak")):
            field = fields[tone]
            self.assertTrue(guikit.near(self.ink(field, field.width() - 8, field.height() // 2), back), tone)
        typing = QLineEdit("고치는 중")  # 테스트 추가 창처럼 아직 고칠 수 있는 칸은 테두리만 칠하고 바탕은 그대로 둠
        self.box.insertWidget(0, typing)
        kit.set_tone(typing, "danger")
        guikit.pump()
        self.assertTrue(guikit.near(self.ink(typing, typing.width() - 8, typing.height() // 2), "surface"))

    def test_code_panel_console_has_a_line_edge_and_a_movable_reset_button(self):
        """실행 결과 칸은 line 색 테두리를 그림. 복원 단추는 공개 속성이라 화면이 다른 자리로 옮길 수 있고, 옮기면 안내 줄을 세로로 쌓지 않음."""
        from gui.widgets import CodePanel
        area = kit.dense(QWidget())
        inner = kit.box(area)
        panel = CodePanel()
        inner.addWidget(panel)
        self.box.addWidget(area, 1)
        self.show(720, 520)
        console = panel.console
        self.assertEqual(console.objectName(), "console")
        self.assertTrue(guikit.near(self.ink(console, console.width() // 2, 0), "line"))
        holder = QWidget()
        kit.box(holder).addWidget(panel.reset_btn)
        self.box.insertWidget(0, holder)
        panel.resize(120, panel.height())
        panel.arrange()
        self.assertEqual(panel.top.direction(), panel.top.Direction.LeftToRight)

    def test_dense_stepper_lines_fill_the_row(self):
        """dense 단계 표시는 원 사이 선을 늘려 줄 폭을 채우고(상한 400), 기본 단계 표시는 선 상한 160 을 지킴."""
        steps = [(0, "먼저", "done"), (1, "개념", "now"), (2, "확인", "lock")]
        bars = {dense: kit.Stepper(dense=dense) for dense in (False, True)}
        for bar in bars.values():
            bar.set_steps(steps)
            self.box.addWidget(bar)
        self.box.addStretch(1)
        self.show(900)

        def last_mark(bar):
            image = guikit.shot(bar)
            back = image.pixelColor(image.width() - 1, 2)
            return max(x for x in range(image.width()) if image.pixelColor(x, image.height() // 2) != back)

        self.assertGreater(last_mark(bars[True]), bars[True].width() - 40)
        self.assertLess(last_mark(bars[False]), bars[False].width() - 100)

    def test_verdict_table_draws_bottom_lines_only_and_tags_use_weak_backs(self):
        """판정 표(table.verdict, border=0)는 칸 아래에 grid 색 선만 긋고 세로선이 없음. 꼬리표 span 은 약한 바탕을 칠함."""
        from PyQt6.QtWidgets import QTextBrowser
        view = QTextBrowser()
        view.document().setDefaultStyleSheet(theme.web_css())
        view.setHtml('<body><table class="verdict" border="0" cellspacing="0" cellpadding="10"><tr><th>단원</th><th>판정</th></tr>'
                     '<tr><td>1</td><td><span class="tag-wrong">오답</span></td></tr></table></body>')
        self.box.addWidget(view)
        self.show()
        image = view.viewport().grab().toImage()
        column = [image.pixelColor(20, y).name() for y in range(image.height())]
        self.assertIn(theme.color("grid"), column)
        colors = {image.pixelColor(x, y).name() for x in range(image.width()) for y in range(0, min(image.height(), 140))}
        self.assertIn(theme.color("wrong_weak"), colors)
        self.assertIn(theme.color("surface_alt"), colors)
        self.assertNotIn("#000000", colors)


if __name__ == "__main__":
    unittest.main()
