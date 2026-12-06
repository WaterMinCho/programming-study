"""직무를 탐색하고 선택 의도만 콜백으로 전달함. 개인 기록은 쓰지 않음."""
import math
from pathlib import Path

from PyQt6.QtCore import QEvent, QPoint, QPointF, QRectF, QSize, QSizeF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QPainter, QPen, QPixmap, QTextLayout, QTextOption
from PyQt6.QtWidgets import QBoxLayout, QComboBox, QDialog, QGridLayout, QMenu, QSizePolicy, QWidget

from career.catalog import COURSE_LABELS, RELATION_LABELS, load_catalog
from career.practice import PRACTICES
from gui import kit, theme
from gui.career_learning_path import CareerLearningPath
from gui.career_map_viewer import RoadmapImageDialog
from gui.career_scene import RoleScene
from gui.career_role_gallery import RoleGallery
from gui.dialog_layout import DialogLayout
from gui.disclosure import DisclosureButton


ROBOT_ROLES = frozenset(("robot_control", "robot_navigation", "robot_vision", "field_integration",
                         "robot_policy", "robot_backend"))
ROLE_VIDEOS = (
    ("로봇 개발자의 업무", "H89Az-iZZrc", ROBOT_ROLES),
    ("로봇 개발 프로젝트 준비", "HCx2ICUe0eA", ROBOT_ROLES),
    ("OpenCV로 이미지 읽기", "OkBfpY0dXCY", {"robot_vision"}),
    ("로봇 파운데이션 모델", "YUN-ajOxS_o", {"robot_policy"}),
)


class OrganisationGuide(QDialog):
    """조직 소속과 담당 업무를 구분하는 예시를 표시함."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("조직과 직무 구분하기")
        self.chrome = DialogLayout(self, "조직과 직무 구분하기")
        for title, examples in (("조직 · 어디에서 일하나요?", "사업부 · 연구소 · 개발팀"),
                                ("직무 · 어떤 일을 하나요?", "비전 개발 · 로봇 제어 · 서버 개발")):
            area, layout = kit.well(pad_x=24, pad_y=24, spacing=theme.GAP["title_description"])
            layout.addWidget(kit.para(title, "headline", bold=True))
            layout.addWidget(kit.para(examples, "body", "secondary"))
            self.chrome.content.addWidget(area)
        self.chrome.content.addWidget(kit.para(
            "사업부 안에도 연구·개발팀이 있습니다. 같은 비전 개발 직무라도 연구소에서는 모델 연구를, "
            "제품팀에서는 적용·검증을 맡을 수 있습니다.", "body"))
        self.chrome.content.addWidget(kit.para(
            "직무 목록은 하는 일을 기준으로 나눴습니다. 각 직무의 [팀과 담당 업무 펼치기]에서 "
            "회사의 조직·업무 사례를 확인할 수 있습니다.", "body", "secondary"))
        self.close_button = kit.button("닫기", "primary")
        self.close_button.clicked.connect(self.accept)
        self.chrome.actions.set_actions([], [self.close_button])
        self.chrome.fit(640)


def flow_buttons(*buttons):
    """글자 폭을 유지하고 같은 줄 단추의 세로 가운데를 맞춤."""
    out = QWidget()
    flow = kit.FlowLayout(out, spacing=theme.GAP["detail"])
    for button in buttons:
        flow.addWidget(button)
    return out


def clear_layout(layout):
    while layout.count():
        item = layout.takeAt(0)
        if item.widget() is not None:
            item.widget().hide()
            item.widget().deleteLater()


class CareerFilters(QWidget):
    """산업·제품 선택란을 가용 폭에 따라 한 줄 또는 두 줄로 배치함."""
    def __init__(self, groups):
        super().__init__()
        self.groups = groups
        self.pickers = [group.description for group in groups]
        self.wide = None
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(24)
        self._place()

    def _place(self):
        widths = [max((combo.fontMetrics().horizontalAdvance(combo.itemText(i)) for i in range(combo.count())),
                      default=0) for combo in self.pickers]
        wide = self.width() >= 2 * (max(widths) + theme.control_height("l")) + self.grid.spacing()
        if self.wide == wide:
            return
        self.wide = wide
        for group in self.groups:
            self.grid.removeWidget(group)
        self.grid.addWidget(self.groups[0], 0, 0)
        self.grid.addWidget(self.groups[1], 0 if wide else 1, 1 if wide else 0)
        self.grid.setColumnStretch(0, 1)
        self.grid.setColumnStretch(1, 1 if wide else 0)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._place()

    def refont(self):
        self._place()


class RoleHeading(QWidget):
    def __init__(self, title, action):
        super().__init__()
        self.title, self.action = title, action
        self.row = kit.box(self, spacing=theme.GAP["group"], horizontal=True)
        self.row.addWidget(title, 1)
        self.row.addWidget(action)

    def refont(self):
        needed = self.title.fontMetrics().horizontalAdvance(self.title.text())
        needed += self.action.sizeHint().width() + self.row.spacing()
        self.row.setDirection(QBoxLayout.Direction.LeftToRight if self.width() >= needed
                              else QBoxLayout.Direction.TopToBottom)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.refont()


class ReadingPage(QWidget):
    """화면 설정과 왕복 때 현재 문단의 화면 위치를 보관함."""
    busy_changed = pyqtSignal(bool)
    def __init__(self, parent=None, on_back=None, back_label="← 학습 현황"):
        super().__init__(parent)
        kit.page(self)
        self.setObjectName("page")
        self._anchor = None
        self._settling = False
        self._signature = None
        self._passes = 0
        outer = kit.box(self)
        self.top = kit.TopBar(back_label, plain=True)
        self.top.row.addStretch(1)
        outer.addWidget(self.top)
        self.top.setVisible(on_back is not None)
        self.top.back.setVisible(on_back is not None)
        if on_back:
            self.top.back.clicked.connect(on_back)
        self.content = QWidget()
        self.body = kit.box(self.content, (0, 24, 0, 48))
        column = kit.column(self.content)
        column.setContentsMargins(kit.MARGIN, 0, kit.MARGIN, 0)
        self.scroll = kit.scroll(column)
        outer.addWidget(self.scroll, 1)
        self.scroll.verticalScrollBar().valueChanged.connect(self._remember)
        self.scroll.verticalScrollBar().rangeChanged.connect(self._schedule_restore)
        self.scroll.viewport().installEventFilter(self)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._restore)
        theme.signals.changed.connect(self._appearance_changed)

    def _appearance_changed(self):
        kit.refont(self)
        self.update()

    def set_busy(self, busy, text=""):
        self.busy_changed.emit(busy)
        self.setEnabled(not busy)
        self.top.title.setText(text if busy else "")
        self.top.title.setToolTip(text if busy else "")
        self.top.title.setVisible(busy and bool(text))

    def _remember(self, *_):
        if self._settling:
            return
        viewport = self.scroll.viewport()
        candidates = []
        for child in self.content.findChildren(QWidget):
            if child.property("reading_anchor") and child.isVisibleTo(self.content):
                top = child.mapTo(viewport, QPoint(0, 0)).y()
                if top + child.height() > 0:
                    candidates.append((abs(top), child, top))
        if candidates:
            _, child, top = min(candidates, key=lambda row: row[0])
            self._anchor = child, top

    def _schedule_restore(self, *_):
        if self._anchor is None or not hasattr(self, "_timer"):
            return
        self._settling = True
        self._passes = 0
        self._signature = None
        self._timer.start(0)

    def _restore(self):
        self._passes += 1
        bar = self.scroll.verticalScrollBar()
        signature = (self.content.size(), bar.maximum(), self.scroll.viewport().size())
        if signature != self._signature and self._passes < 24:
            self._signature = signature
            self._timer.start(0)
            return
        try:
            child, top = self._anchor
            if child.isVisibleTo(self.content):
                offset = child.mapTo(self.scroll.viewport(), QPoint(0, 0)).y() - top
                bar.setValue(bar.value() + offset)
        except (TypeError, RuntimeError):
            self._anchor = None
        self._settling = False
        self._remember()

    def refont(self):
        self._schedule_restore()

    def eventFilter(self, target, event):
        if target is self.scroll.viewport() and event.type() == QEvent.Type.Resize:
            self._schedule_restore()
        return super().eventFilter(target, event)

    def showEvent(self, event):
        super().showEvent(event)
        self._schedule_restore()

    def hideEvent(self, event):
        self._remember()
        super().hideEvent(event)

    def add_section(self, title, description=""):
        self.body.addSpacing(theme.GAP["section"])
        head = kit.para(title, "headline")
        head.setProperty("reading_anchor", True)
        self.body.addWidget(kit.heading(head, kit.para(description, "body", "secondary")) if description else head)
        self.body.addSpacing(theme.GAP["description_content"])


def _layout_text(text, role, width, bold=False):
    layout = QTextLayout(text.replace("\n", "\u2028"), theme.font(role, bold))
    option = QTextOption()
    option.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
    layout.setTextOption(option)
    layout.beginLayout()
    y = 0
    while True:
        line = layout.createLine()
        if not line.isValid():
            break
        line.setLineWidth(max(1, width))
        line.setPosition(QPointF(0, y))
        y += max(theme.TYPE[role][1], math.ceil(line.height()))
    layout.endLayout()
    return layout, y


class CareerFlow(QWidget):
    """입력·업무·산출물의 연결을 그림. 좁으면 연결 방향을 세로로 바꿈."""
    def __init__(self, nodes=(), parent=None):
        super().__init__(parent)
        self.nodes = tuple(nodes)
        self.node_rects = []
        self.text_rects = []
        self.setAccessibleName("업무 흐름")
        policy = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)

    def set_nodes(self, nodes):
        self.nodes = tuple(nodes)
        self.setAccessibleDescription(". ".join(f"{title}: {text}" for title, text in self.nodes))
        self.updateGeometry()
        self.update()

    def _geometry(self, width):
        count = max(1, len(self.nodes))
        # 본문 글자 폭에 따라 가로 배치에 필요한 너비를 정함.
        horizontal = (width - 48 * (count - 1)) / count >= theme.TYPE["body"][0] * 12
        node_width = (width - 48 * (count - 1)) / count if horizontal else width - 32
        plans = []
        for title, text in self.nodes:
            title_layout, title_height = _layout_text(title, "body", node_width - 32, True)
            text_layout, text_height = _layout_text(text, "body", node_width - 32)
            plans.append((title_layout, title_height, text_layout, text_height))
        heights = [32 + title_h + 12 + text_h for _, title_h, _, text_h in plans]
        if horizontal:
            height = max(heights, default=0)
            rects = [QRectF(i * (node_width + 48), 0, node_width, height) for i in range(len(plans))]
        else:
            rects, y = [], 0
            for height in heights:
                rects.append(QRectF(32, y, node_width, height))
                y += height + 24
        return horizontal, rects, plans

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        _, rects, _ = self._geometry(max(96, width))
        return math.ceil(rects[-1].bottom()) + 1 if rects else 0

    def sizeHint(self):
        return QSize(960, self.heightForWidth(960))

    def minimumSizeHint(self):
        return QSize(0, 0)

    def refont(self):
        self.updateGeometry()
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        horizontal, rects, plans = self._geometry(self.width())
        self.node_rects, self.text_rects = rects, []
        for index, (rect, plan) in enumerate(zip(rects, plans)):
            if index:
                previous = rects[index - 1]
                painter.setPen(QPen(theme.qcolor("link"), 2))
                if horizontal:
                    a, b = QPointF(previous.right() + 8, rect.center().y()), QPointF(rect.left() - 8, rect.center().y())
                    painter.drawLine(a, b)
                    painter.drawLine(b, b + QPointF(-6, -6))
                    painter.drawLine(b, b + QPointF(-6, 6))
                else:
                    painter.drawLine(QPointF(12, previous.center().y()), QPointF(12, rect.center().y()))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(theme.qcolor("surface_alt"))
            painter.drawRoundedRect(rect, 12, 12)
            if not horizontal:
                painter.setBrush(theme.qcolor("link"))
                painter.drawEllipse(QPointF(12, rect.center().y()), 4, 4)
                painter.setPen(QPen(theme.qcolor("link"), 2))
                painter.drawLine(QPointF(16, rect.center().y()), QPointF(24, rect.center().y()))
            title, title_h, text, text_h = plan
            origin = rect.topLeft() + QPointF(16, 16)
            painter.setPen(theme.qcolor("link"))
            title.draw(painter, origin)
            painter.setPen(theme.qcolor("ink"))
            text.draw(painter, origin + QPointF(0, title_h + 12))
            self.text_rects.append(QRectF(origin, QSizeF(rect.width() - 32, title_h + 12 + text_h)))


class CareerRoadmapPage(ReadingPage):
    view_changing = pyqtSignal()
    view_changed = pyqtSignal()
    goal_requested = pyqtSignal(str, str)

    def __init__(self, parent=None, *, catalog=None, repository=None, on_back=None, on_select_goal=None,
                 on_video=None, on_magazine=None, on_source=None, on_recommend=None):
        super().__init__(parent, on_back)
        self._on_back = on_back
        if on_back:
            self.top.back.clicked.disconnect(on_back)
            self.top.back.clicked.connect(lambda: on_back() if self.browsing else self.show_catalog())
        self.catalog = catalog if catalog is not None else load_catalog()
        self.image_dialog = None
        self.repository = Path(repository) if repository is not None else Path(__file__).resolve().parents[1]
        self.on_select_goal = on_select_goal
        self.on_source = on_source
        self.selected_role_id = None
        self.saved_role_id = None
        self.browsing = True
        self._catalog_anchor = None
        self._catalog_role_id = None
        self._detail_anchors = {}
        self._detail_index = 0
        self.role_switch_button = kit.button("직무 바꾸기", "secondary", "l")
        self.role_switch_button.setToolTip("다른 직무의 상세 화면으로 이동합니다. 목록으로 돌아가면 선택한 필터와 위치가 유지됩니다.")
        self.role_switch_button.setAccessibleDescription(self.role_switch_button.toolTip())
        self.role_menu = kit.typed(QMenu(self), "body")
        self.role_menu.setAccessibleName("직무 선택")
        for role in self.catalog.roles:
            action = self.role_menu.addAction(role["title"])
            action.setData(role["id"])
            action.setCheckable(True)
            action.triggered.connect(lambda checked=False, key=role["id"]: self._switch_detail_role(key))
        self.role_switch_button.setMenu(self.role_menu)
        if on_back:
            self.top.row.insertWidget(1, self.role_switch_button)
        self.intro, intro = kit.card(pad=24, spacing=theme.GAP["title_description"])
        title = kit.para("개발자 로드맵", "display")
        title.setProperty("reading_anchor", True)
        intro.addWidget(title)
        intro.addWidget(kit.para("관심 있는 직무를 고르세요. 하는 일과 준비할 기술을 그림으로 확인할 수 있습니다.", "body", "secondary"))
        self.organisation_help = kit.button("조직과 직무 구분하기", "text")
        self.organisation_help.setToolTip("R&D·사업부와 비전·제어 개발은 어떻게 다른지 예시로 확인합니다.")
        self.organisation_help.clicked.connect(self.show_organisation_guide)
        intro_actions = []
        if on_recommend is not None:
            self.recommend_button = kit.button("내 경험으로 직무 추천받기", "primary", "l")
            self.recommend_button.setToolTip("전공·경력·해본 활동과 관심을 함께 비교합니다. 입력은 서버로 보내지 않습니다.")
            self.recommend_button.setAccessibleDescription(self.recommend_button.toolTip())
            self.recommend_button.clicked.connect(on_recommend)
            intro_actions.append(self.recommend_button)
        intro_actions.append(self.organisation_help)
        intro.addWidget(flow_buttons(*intro_actions))
        self.body.addWidget(self.intro)
        self.catalog_gap = QWidget()
        self.catalog_gap.setFixedHeight(theme.GAP["paragraph"])
        self.body.addWidget(self.catalog_gap)
        self.industry, self.product, self.role_picker = (kit.typed(QComboBox(), "body") for _ in range(3))
        for combo, name in ((self.industry, "산업"), (self.product, "제품 예시"), (self.role_picker, "세부 직무")):
            combo.setAccessibleName(name)
            combo.setMinimumHeight(theme.control_height("l"))
            combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(1)
            combo.setMinimumWidth(0)
            combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.industry.setToolTip("선택한 산업에 해당하는 제품 예시와 직무만 보여 줍니다.")
        self.industry.setAccessibleDescription(self.industry.toolTip())
        self.product.setToolTip("선택한 제품과 관련된 직무만 보여 줍니다. 모든 제품 예시를 고르면 제품 필터를 해제합니다.")
        self.product.setAccessibleDescription(self.product.toolTip())
        self.role_picker.setToolTip("선택한 직무의 업무와 학습 로드맵을 엽니다. 관심 직무는 따로 저장하세요.")
        self.role_picker.setAccessibleDescription(self.role_picker.toolTip())
        controls = self.controls = QWidget()
        select = kit.box(controls, spacing=theme.GAP["detail"], horizontal=True)
        self.catalog_button = kit.button("직무 목록", "secondary", "l")
        self.catalog_button.setToolTip("산업·제품 필터를 유지한 채 직무 목록으로 돌아갑니다.")
        self.catalog_button.setAccessibleDescription(self.catalog_button.toolTip())
        self.catalog_button.clicked.connect(self.show_catalog)
        select.addWidget(self.catalog_button)
        if not on_back:
            select.addWidget(self.role_switch_button)
        select.addWidget(self.role_picker, 1)
        self.catalog_count = kit.para("", "label", "secondary")
        select.addWidget(self.catalog_count, 1)
        self.filter_toggle = kit.button("산업·제품 필터", "secondary", "l")
        self.filter_toggle.setCheckable(True)
        self.filter_toggle.setToolTip("산업·제품 선택란을 펼치거나 접습니다. 접어도 선택한 필터는 유지됩니다.")
        self.filter_toggle.setAccessibleDescription(self.filter_toggle.toolTip())
        select.addWidget(self.filter_toggle)
        self.body.addWidget(controls)
        self.filters = CareerFilters([kit.heading(kit.para(name, "label"), combo)
                                     for name, combo in (("산업", self.industry), ("제품 예시", self.product))])
        self.filters.grid.setContentsMargins(0, theme.GAP["paragraph"], 0, 0)
        self.body.addWidget(self.filters)
        self.filters.hide()
        self.filter_toggle.toggled.connect(self._toggle_filters)
        self.controls_gap = QWidget()
        self.controls_gap.setFixedHeight(theme.GAP["paragraph"])
        self.body.addWidget(self.controls_gap)
        self.industry.addItem("모든 산업", None)
        for row in self.catalog.industries:
            self.industry.addItem(row["label"], row["id"])
        self.notice = kit.para("", "body", "secondary")
        self.body.addWidget(self.notice)
        self.gallery = RoleGallery()
        self.gallery.picked.connect(self._open_catalog_role)
        self.body.addWidget(self.gallery)
        self.details = QWidget()
        self.body.addWidget(self.details)
        self.body.addStretch(1)
        details = kit.box(self.details)
        self.role_title = kit.para("", "title")
        self.role_title.setProperty("reading_anchor", True)
        self.goal_button = kit.button("관심 직무로 저장")
        self.goal_button.setToolTip("이 컴퓨터의 내 설정에 관심 직무를 저장합니다. 다른 직무를 저장하면 이전 선택을 바꿉니다.")
        self.goal_button.setAccessibleDescription(self.goal_button.toolTip() + " 학습 목표와 지난 풀이 기록은 바꾸지 않습니다.")
        self.goal_button.clicked.connect(self.choose_goal)
        self.role_heading = RoleHeading(self.role_title, self.goal_button)
        self.goal_button.setVisible(on_select_goal is not None)
        role_header, role_header_box = kit.card(pad=24, spacing=0)
        role_header_box.addWidget(self.role_heading)
        details.addWidget(role_header)
        details.addSpacing(theme.GAP["description_content"])
        self.detail_tabs = kit.NavigationTabs(("업무·결과", "학습 로드맵"))
        self.detail_tabs.buttons[0].setToolTip("직무의 업무 장면과 산출물 예시를 확인합니다.")
        self.detail_tabs.buttons[0].setAccessibleDescription(self.detail_tabs.buttons[0].toolTip())
        self.detail_tabs.buttons[1].setToolTip("준비할 기술을 추천 순서대로 읽고 ROKEY 수업에서 다루는 범위를 확인합니다.")
        self.detail_tabs.buttons[1].setAccessibleDescription(self.detail_tabs.buttons[1].toolTip())
        details.addWidget(self.detail_tabs)
        details.addSpacing(theme.GAP["description_content"])
        self.practice_section = QWidget()
        practice_outer = kit.box(self.practice_section, margins=(0, 0, 0, theme.GAP["description_content"]))
        practice_card, practice_layout = kit.card(pad=16, spacing=0)
        practice_outer.addWidget(practice_card)
        self.practice_toggle = DisclosureButton("직무 체험 펼치기")
        practice_layout.addWidget(self.practice_toggle)
        self.practice_box = QWidget()
        practice_layout.addWidget(self.practice_box)
        practice = kit.box(self.practice_box, margins=(0, theme.GAP["detail"], 0, 0),
                           spacing=theme.GAP["detail"])
        self.practice_task = kit.para("")
        self.practice_check = kit.para("", "body", "secondary")
        self.follow_up = kit.para("", "body", "secondary")
        practice.addWidget(self.practice_task)
        practice.addWidget(kit.heading(kit.para("확인할 결과", "label", bold=True), self.practice_check))
        self.follow_up_box = kit.heading(kit.para("이어서 해 볼 일", "label", bold=True), self.follow_up)
        practice.addWidget(self.follow_up_box)
        self.practice_toggle.toggled.connect(self.practice_box.setVisible)
        self.practice_toggle.toggled.connect(lambda opened: self.practice_toggle.setText(
            "직무 체험 접기" if opened else "직무 체험 펼치기"))
        details.addWidget(self.practice_section)
        self.work_panel, self.path_panel = QWidget(), QWidget()
        self.work_panel.setProperty("reading_anchor", True)
        details.addWidget(self.work_panel)
        details.addWidget(self.path_panel)
        self.path_panel.hide()
        work = kit.box(self.work_panel)
        path = kit.box(self.path_panel)
        self.detail_tabs.picked.connect(self.show_detail_tab)
        self.image_button = kit.button("전체 지도 보기")
        self.image_button.setToolTip("새 창에서 로드맵 그림을 확대하고 드래그로 이동할 수 있습니다.")
        self.image_button.setAccessibleDescription(self.image_button.toolTip())
        self.image_button.clicked.connect(self.open_image)
        self.scene = RoleScene()
        scene_panel, scene_box = kit.card(pad=24, spacing=0)
        scene_box.addWidget(self.scene)
        work.addWidget(scene_panel)
        self.image_notice = kit.para("", "caption", "secondary")
        self.image_notice.hide()
        work.addSpacing(theme.GAP["group"])
        team_panel, team_panel_box = kit.card(pad=24, spacing=0)
        work.addWidget(team_panel)
        self.team_toggle = DisclosureButton("팀과 담당 업무 펼치기")
        self.team_toggle.setToolTip("조직 사례와 입력·업무·산출물의 흐름을 펼치거나 접습니다.")
        self.team_toggle.setAccessibleDescription(self.team_toggle.toolTip())
        self.team_toggle.setProperty("reading_anchor", True)
        team_panel_box.addWidget(self.team_toggle)
        team_details = QWidget()
        team_box = kit.box(team_details, margins=(0, theme.GAP["paragraph"], 0, 0))
        team_panel_box.addWidget(team_details)
        team_details.hide()
        self.team_toggle.toggled.connect(team_details.setVisible)
        self.team_toggle.toggled.connect(lambda opened: self.team_toggle.setText(
            "팀과 담당 업무 접기" if opened else "팀과 담당 업무 펼치기"))
        self.context_flow = CareerFlow()
        self.context_flow.setAccessibleName("제품과 담당 조직 사례")
        team_box.addWidget(self.context_flow)
        team_box.addSpacing(theme.GAP["detail"])
        self.team_note = kit.para("", "caption", "secondary")
        team_box.addWidget(self.team_note)
        team_box.addSpacing(theme.GAP["description_content"])
        self.work_flow = CareerFlow()
        team_box.addWidget(self.work_flow)
        learn_title = kit.para("학습 순서와 수업 포함 여부", "headline", bold=True)
        learn_title.setProperty("reading_anchor", True)
        self.path_heading = RoleHeading(learn_title, self.image_button)
        path.addWidget(self.path_heading)
        path.addWidget(self.image_notice)
        path.addSpacing(theme.GAP["detail"])
        self.relation = kit.para("", "caption", "secondary")
        self.relation.setProperty("reading_anchor", True)
        path.addWidget(self.relation)
        path.addSpacing(theme.GAP["description_content"])
        self.course_scope = QWidget()
        self.course_scope_layout = kit.FlowLayout(self.course_scope, spacing=theme.GAP["detail"])
        path.addWidget(self.course_scope)
        path.addSpacing(theme.GAP["paragraph"])
        self.learning = QWidget()
        self.learning_box = kit.box(self.learning)
        path.addWidget(self.learning)
        self.sources_section = QWidget()
        sources = kit.box(self.sources_section, margins=(0, theme.GAP["group"], 0, 0))
        work.addWidget(self.sources_section)
        source_panel, source_panel_box = kit.card(pad=24, spacing=0)
        sources.addWidget(source_panel)
        self.sources_button = DisclosureButton("직무 소개 자료 펼치기")
        self.sources_button.setToolTip("회사의 공식 직무·팀 소개와 출처 링크를 펼치거나 접습니다.")
        self.sources_button.setAccessibleDescription(self.sources_button.toolTip())
        self.sources_button.setProperty("reading_anchor", True)
        source_panel_box.addWidget(self.sources_button)
        self.source_box = QWidget()
        self.sources_layout = kit.box(self.source_box, margins=(0, theme.GAP["group"], 0, 0), spacing=24)
        source_panel_box.addWidget(self.source_box)
        self.source_box.hide()
        self.sources_button.toggled.connect(self._toggle_sources)
        self.video_links = []
        self.media_section = QWidget()
        media = kit.box(self.media_section, margins=(0, theme.GAP["group"], 0, 0))
        work.addWidget(self.media_section)
        self.has_magazine = on_magazine is not None
        if on_video or on_magazine:
            video_panel, video_box = kit.card(pad=24, spacing=theme.GAP["paragraph"])
            media.addWidget(video_panel)
            videos_title = kit.para("더 읽고 보기", "headline", bold=True)
            videos_title.setProperty("reading_anchor", True)
            video_box.addWidget(videos_title)
            links = []
            if on_video:
                available = {video.video_id for video in self.catalog.videos}
                for label, video_id, roles in ROLE_VIDEOS:
                    if video_id not in available:
                        continue
                    link = kit.button(label)
                    link.setToolTip("매거진에서 관련 영상의 표지를 찾습니다. 표지를 누르면 재생 창을 엽니다.")
                    link.setAccessibleDescription(link.toolTip())
                    link.clicked.connect(lambda checked=False, key=video_id: on_video(key))
                    self.video_links.append((roles, link))
                    links.append(link)
            if on_magazine:
                magazine = kit.button("매거진 열기", "text")
                magazine.setToolTip("관련 영상과 논문 해설을 찾아봅니다.")
                magazine.setAccessibleDescription(magazine.toolTip())
                magazine.clicked.connect(on_magazine)
                links.append(magazine)
            video_box.addWidget(flow_buttons(*links))
        self.industry.currentIndexChanged.connect(self._industry_changed)
        self.product.currentIndexChanged.connect(self._filter_roles)
        self.role_picker.currentIndexChanged.connect(self._pick_role)
        self._industry_changed()

    def _reset_reading(self):
        self._timer.stop()
        self._settling = False
        self._anchor = None

    def _show_mode(self):
        has_role = self.catalog.role(self.selected_role_id) is not None
        self.intro.setVisible(self.browsing)
        self.catalog_gap.setVisible(self.browsing)
        self.gallery.setVisible(self.browsing)
        self.catalog_count.setVisible(self.browsing)
        self.role_picker.hide()
        self.filter_toggle.setVisible(self.browsing)
        self.filters.setVisible(self.browsing and self.filter_toggle.isChecked())
        self.controls.setVisible(self.browsing or self._on_back is None)
        self.controls_gap.setVisible(self.browsing or self._on_back is None)
        self.catalog_button.setVisible(not self.browsing)
        self.role_switch_button.setVisible(not self.browsing and has_role)
        self.top.back.setText("← 학습 현황" if self.browsing else "← 직무 목록")
        self.details.setVisible(not self.browsing and has_role)

    def show_catalog(self):
        self.view_changing.emit()
        self._reset_reading()
        self.browsing = True
        self._show_mode()
        self._anchor = self._catalog_anchor
        self._schedule_restore()
        card = self.gallery.cards.get(self._catalog_role_id)
        if card is not None and self._catalog_anchor is not None:
            card.setFocus(Qt.FocusReason.OtherFocusReason)
        self.view_changed.emit()

    def _open_catalog_role(self, role_id):
        index = self.role_picker.findData(role_id)
        if index < 0:
            return
        self._remember()
        self._catalog_anchor = self._anchor
        self._catalog_role_id = role_id
        self.role_picker.blockSignals(True)
        self.role_picker.setCurrentIndex(index)
        self.role_picker.blockSignals(False)
        self._pick_role()
        self.show_detail_tab(0)

    def _pick_role(self, *_, role_id=None):
        self.view_changing.emit()
        self._reset_reading()
        self._detail_anchors.clear()
        self.browsing = False
        self.selected_role_id = role_id if role_id is not None else self.role_picker.currentData()
        self._show_role()
        self.scroll.verticalScrollBar().setValue(0)
        (self.top.back if self._on_back else self.catalog_button).setFocus(Qt.FocusReason.OtherFocusReason)
        self.view_changed.emit()

    def _switch_detail_role(self, role_id):
        if self.browsing or self.catalog.role(role_id) is None:
            return
        if role_id != self.selected_role_id:
            self._pick_role(role_id=role_id)
        for action in self.role_menu.actions():
            action.setChecked(action.data() == self.selected_role_id)
        self.role_switch_button.setFocus(Qt.FocusReason.OtherFocusReason)

    def show_detail_tab(self, index):
        if index == self._detail_index:
            return
        self._remember()
        self._detail_anchors[self._detail_index] = self._anchor
        self._reset_reading()
        self._detail_index = index
        self.detail_tabs.set_current(index)
        self.practice_toggle.setChecked(index == 0)
        self.work_panel.setVisible(index == 0)
        self.path_panel.setVisible(index == 1)
        self.scroll.verticalScrollBar().setValue(0)
        self._anchor = self._detail_anchors.get(index)
        self._schedule_restore()

    def _toggle_filters(self, opened):
        top = self.controls.mapTo(self.scroll.viewport(), QPoint()).y()
        self._anchor = self.controls, top
        self.filters.setVisible(opened)

    def _toggle_sources(self, opened):
        self.source_box.setVisible(opened)
        self.sources_button.setText("직무 소개 자료 접기" if opened else "직무 소개 자료 펼치기")

    def _industry_changed(self, *_):
        current = self.product.currentData()
        self.product.blockSignals(True)
        self.product.clear()
        self.product.addItem("모든 제품 예시", None)
        industry = self.industry.currentData()
        for row in self.catalog.products:
            if not industry or industry in row["industry_ids"]:
                self.product.addItem(row["label"], row["id"])
        index = self.product.findData(current)
        self.product.setCurrentIndex(max(0, index))
        self.product.blockSignals(False)
        self.filters.refont()
        self._filter_roles()

    def _filter_roles(self, *_):
        current = self._catalog_role_id or self.selected_role_id
        self.role_picker.blockSignals(True)
        self.role_picker.clear()
        roles = self.catalog.roles_for(self.industry.currentData(), self.product.currentData())
        for row in roles:
            self.role_picker.addItem(row["title"], row["id"])
            self.role_picker.setItemData(self.role_picker.count() - 1, row["title"], Qt.ItemDataRole.ToolTipRole)
        self.role_picker.setCurrentIndex(max(0, self.role_picker.findData(current)) if self.role_picker.count() else -1)
        self.role_picker.blockSignals(False)
        self.gallery.set_roles(roles)
        self.gallery.set_saved(self.saved_role_id)
        self.gallery.set_selected(current)
        self.catalog_count.setText(f"직무 {len(roles)}개")
        active = any(combo.currentData() is not None for combo in (self.industry, self.product))
        self.filter_toggle.setText("산업·제품 필터 적용 중" if active else "산업·제품 필터")
        self.notice.setVisible(not roles)
        if not roles:
            state = self.catalog.states["roles"]
            if state == "ready":
                self.filter_toggle.setChecked(True)
                self.notice.setText("조건에 맞는 직무가 없습니다. 산업이나 제품을 바꿔 보세요.")
            elif state == "empty":
                self.notice.setText("공개한 직무 자료가 아직 없습니다.")
            else:
                self.notice.setText("직무 자료를 읽지 못했습니다. 프로그램을 업데이트한 뒤 다시 열어 주세요.")
        self._show_mode()

    def select_role(self, role_id):
        """목표를 저장하지 않고 지정한 직무를 보여 줌."""
        if self.catalog.role(role_id) is None:
            return False
        self.selected_role_id = role_id
        self._catalog_role_id = role_id
        self._catalog_anchor = None
        self.industry.blockSignals(True)
        self.industry.setCurrentIndex(0)
        self.industry.blockSignals(False)
        self.product.blockSignals(True)
        self.product.setCurrentIndex(0)
        self.product.blockSignals(False)
        self._industry_changed()
        self._pick_role()
        return True

    def show_organisation_guide(self):
        dialog = OrganisationGuide(self)
        try:
            dialog.exec()
        finally:
            dialog.deleteLater()

    def _show_role(self, *_):
        self._anchor = None
        role = self.catalog.role(self.selected_role_id)
        for action in self.role_menu.actions():
            action.setChecked(action.data() == self.selected_role_id)
        clear_layout(self.learning_box)
        clear_layout(self.sources_layout)
        self.sources_section.hide()
        self.image_notice.setText("")
        self.image_notice.hide()
        self.image_button.setEnabled(bool(role and role["goal_links"]))
        self.goal_button.setEnabled(role is not None)
        if self.on_select_goal:
            self.goal_button.setText("저장한 관심 직무" if self.saved_role_id == self.selected_role_id else "관심 직무로 저장")
        self._show_mode()
        self.notice.hide()
        if role is None:
            return
        practice = PRACTICES.get(role["id"])
        self.practice_section.setVisible(practice is not None)
        self.practice_toggle.setChecked(self._detail_index == 0)
        self.practice_task.setText(practice.task if practice else "")
        self.practice_check.setText(practice.check if practice else "")
        self.follow_up.setText(practice.follow_up if practice else "")
        self.follow_up_box.setVisible(bool(self.follow_up.text()))
        for roles, button in self.video_links:
            button.setVisible(role["id"] in roles)
        self.media_section.setVisible(self.has_magazine or any(role["id"] in roles for roles, _ in self.video_links))
        self.role_title.setText(role["title"])
        self.role_heading.refont()
        self.gallery.set_selected(self._catalog_role_id)
        self.scene.set_role(role)
        industry_id = self.industry.currentData()
        if industry_id not in role["industry_ids"]:
            industry_id = None
        candidates = [item for item in self.catalog.products if item["id"] in role["product_ids"]
                      and (not industry_id or industry_id in item["industry_ids"])]
        product_row = next((item for item in candidates if item["id"] == self.product.currentData()), candidates[0])
        industry_id = industry_id or next(key for key in role["industry_ids"] if key in product_row["industry_ids"])
        industry = next(item["label"] for item in self.catalog.industries if item["id"] == industry_id)
        product = product_row["label"]
        self.context_flow.set_nodes((("제품 예시", f"{industry} · {product}"), ("조직·업무 분류 사례", role["team_label"])))
        self.team_note.setText(role["team_note"] + " 회사마다 조직 이름과 업무 범위가 다릅니다.")
        self.work_flow.set_nodes((
            ("입력 예시", "\n".join(role["inputs"])),
            ("하는 일", "\n".join(role["tasks"])),
            ("산출물 예시", "\n".join(role["outputs"])),
        ))
        link = role["goal_links"][0] if role["goal_links"] else None
        goal = self.catalog.goal(link["goal_id"]) if link else None
        if goal:
            shared = link["relation"] != "primary"
            self.image_button.setText("공통 기술 참고 그림" if shared else "전체 지도 보기")
            self.image_button.setToolTip(f"{goal['title']} 전체 지도를 새 창에서 확대합니다.")
            self.image_button.setAccessibleDescription(self.image_button.toolTip())
            explanation = ("아래에는 이 직무와 겹치는 단계만 담았습니다." if shared
                           else "아래에는 이 직무에서 준비할 단계를 담았습니다.")
            caption = f"{RELATION_LABELS[link['relation']]} · {goal['title']}"
            if self.catalog.roadmap_updated:
                caption += f" · 지도 갱신 {self.catalog.roadmap_updated}"
            self.relation.setText(f"{caption}\n{explanation}")
        else:
            self.image_button.setText("전체 지도 보기")
            self.image_button.setToolTip("연결한 지도가 없습니다.")
            self.image_button.setAccessibleDescription(self.image_button.toolTip())
            self.relation.setText("연결한 기존 로드맵이 없습니다.")
        self.path_heading.refont()
        self.learning_path = CareerLearningPath(role["roadmap_nodes"], role["outputs"])
        self.learning_box.addWidget(self.learning_path)
        clear_layout(self.course_scope_layout)
        for status, label in COURSE_LABELS.items():
            count = sum(node["course_status"] == status for node in role["roadmap_nodes"])
            if count:
                badge = kit.badge(f"{label} {count}", {"taught": "accent", "partial": "warning"}.get(status, ""))
                badge.setToolTip("아래 단계에서 같은 표시를 찾으세요. 숫자는 해당 단계의 개수입니다.")
                self.course_scope_layout.addWidget(badge)
        for source in self.catalog.sources:
            if (source["id"] not in role["source_ids"]
                    or source.get("kind") not in ("employer_team_catalog", "employer_role_catalog")):
                continue
            box = QWidget()
            box.setProperty("reading_anchor", True)
            items = kit.box(box, spacing=12)
            items.addWidget(kit.para(source["title"], "body", bold=True))
            items.addWidget(kit.para(f"게시일 {source['published_date'] or '미확인'} · 확인일 {source['checked_date']}", "caption", "secondary"))
            items.addWidget(kit.para(source["summary"]))
            if self.on_source:
                label = {"employer_team_catalog": "팀 소개 열기",
                         "employer_role_catalog": "직무 소개 열기"}[source["kind"]]
                original = kit.button(label, "text")
                original.setToolTip(source["url"])
                original.setAccessibleDescription("브라우저에서 출처 원문을 엽니다.\n" + source["url"])
                original.clicked.connect(lambda checked=False, url=source["url"]: self.on_source(url))
                items.addWidget(flow_buttons(original))
            self.sources_layout.addWidget(box)
        self.sources_section.setVisible(self.sources_layout.count() > 0)

    def choose_goal(self):
        role = self.catalog.role(self.selected_role_id)
        if role:
            goal_id = role["goal_links"][0]["goal_id"] if role["goal_links"] else ""
            if self.on_select_goal:
                self.on_select_goal(role["id"], goal_id)
            self.goal_requested.emit(role["id"], goal_id)

    def set_saved_role(self, role_id):
        self.saved_role_id = role_id
        self.gallery.set_saved(role_id)
        self.goal_button.setText("저장한 관심 직무" if role_id == self.selected_role_id else "관심 직무로 저장")

    def open_image(self):
        role = self.catalog.role(self.selected_role_id)
        if not role or not role["goal_links"]:
            return
        self.show_detail_tab(1)
        goal_id = role["goal_links"][0]["goal_id"]
        path = self.repository / "docs" / "roadmap" / f"{goal_id}.png"
        if self.image_dialog is not None:
            self.image_dialog.raise_()
            self.image_dialog.activateWindow()
            return
        original = QPixmap(str(path))
        if original.isNull():
            self.image_notice.show()
            self.image_notice.setText("로드맵 그림을 읽지 못했습니다. 아래 추천 학습 순서를 확인하세요.")
            return
        self.image_notice.setText("")
        self.image_notice.hide()
        dialog = RoadmapImageDialog(original, self.catalog.goal(goal_id)["title"], self)
        self.image_dialog = dialog
        dialog.finished.connect(self._image_closed)
        dialog.finished.connect(dialog.deleteLater)
        dialog.showMaximized()

    def _image_closed(self):
        self.image_dialog = None
        self.image_button.setFocus(Qt.FocusReason.OtherFocusReason)


RoadmapPage = CareerRoadmapPage
