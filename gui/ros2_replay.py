"""채점이 끝난 뒤 실제 turtlesim 화면을 해당 시각에 실행한 코드와 같이 보여 줌."""
from pathlib import Path

from PyQt6.QtCore import QRect, QTimer
from PyQt6.QtGui import QPainter, QPixmap
from PyQt6.QtWidgets import QWidget

from gui import kit, theme
from gui.ai_learn import CodeLines

# 0.1초마다 한 장씩, 한 줄에 1초씩 저장함. 각 동작에 2초를 배정함.
FRAME = 280
MOTION = """cmd = Twist()
if t < 4:
    cmd.linear.x = 1.0
if 2 <= t < 6:
    cmd.angular.z = pi / 4
pub.publish(cmd)"""
STOP = """cmd = raw
if front < 0.5:
    cmd = Twist()
pub.publish(cmd)"""
LIFECYCLE = """if t == 0:
    node.trigger_configure()
if t == 2:
    node.trigger_activate()
if t == 4:
    node.trigger_deactivate()"""
CLIPS = {
    "twist": ("직진과 회전", MOTION,
              "0.1초마다 속도를 정합니다. t는 경과 시간(초)이고 pi는 원주율입니다."),
    "distance": ("앞이 막힐 때와 다시 열릴 때", STOP,
                 "이 녹화에서는 거북이가 받는 Twist로 속도를 보냅니다. raw는 속도 0.8로 전진하는 명령입니다. front에는 예시 거리를 넣었습니다."),
    "lifecycle": ("노드 상태에 따른 전진과 정지", LIFECYCLE,
                  "t는 경과 시간(초)입니다. 전진 명령은 0.1초마다 들어옵니다. 노드는 비활성화 직전에 정지 명령을 한 번 보냅니다."),
}
# 동작 이름, 명령이나 상태를 결정한 줄 번호, 화면에 표시할 값
STEPS = {
    "twist": (
        ("직진", (3,), "linear.x = 1.0   ·   angular.z = 0"),
        ("곡선", (3, 5), "linear.x = 1.0   ·   angular.z = pi / 4"),
        ("제자리 회전", (5,), "linear.x = 0   ·   angular.z = pi / 4"),
        ("정지", (1,), "linear.x = 0   ·   angular.z = 0"),
    ),
    "lifecycle": (
        ("준비", (2,), "inactive   ·   명령을 보내지 않음"),
        ("활성화", (4,), "active   ·   전진 명령을 전달"),
        ("비활성화", (6,), "inactive   ·   정지 후 전송 중단"),
    ),
    "distance": (
        ("전진", (1,), "앞쪽 0.80 m   ·   보낸 속도 0.8"),
        ("정지", (3,), "앞쪽 0.35 m   ·   보낸 속도 0"),
        ("다시 전진", (1,), "앞쪽 0.70 m   ·   보낸 속도 0.8"),
    ),
}


def add_replay(box, key):
    if key in ("bw2-twist", "m1-command"):
        clip = "twist"
    elif key in ("p2-stop-rule", "p3-trace", "m11-stop-trace"):
        clip = "distance"
    elif key in ("p4-idle", "m11-deactivate"):
        clip = "lifecycle"
    else:
        return
    frames = QPixmap(str(Path(__file__).with_name("ros2_frames") / (clip + ".png")))
    if frames.width() == 10 * FRAME and frames.height() == len(STEPS[clip]) * 2 * FRAME:
        box.addWidget(MotionReplay(clip, frames))


class _Screen(QWidget):
    def __init__(self, frames):
        super().__init__()
        self.frames = frames
        self.source = QRect(0, 0, FRAME, FRAME)
        self.setMinimumSize(156, 156)
        self.setMaximumSize(FRAME, FRAME)

    def paintEvent(self, event):
        side = min(self.width(), self.height())
        target = QRect(0, 0, side, side)
        target.moveCenter(self.rect().center())
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.drawPixmap(target, self.frames, self.source)


class MotionReplay(QWidget):
    def __init__(self, clip, frames):
        super().__init__()
        self.steps = STEPS[clip]
        self.index = -1
        self.timer = QTimer(self, interval=100)
        self.timer.timeout.connect(self.advance)
        layout = kit.box(self, (0, 12, 0, 0), spacing=12)
        title, code, caption = CLIPS[clip]
        self.title = title
        layout.addWidget(kit.para("turtlesim 녹화  ·  " + title, "learn_body", bold=True))
        layout.addWidget(kit.para(caption, "learn_caption", "secondary"))
        pair = kit.box(None, spacing=16, horizontal=True)
        layout.addLayout(pair)
        self.view = _Screen(frames)
        pair.addWidget(self.view, 2)
        panel = QWidget()
        column = kit.box(panel, spacing=8)
        self.code = CodeLines(code)
        column.addWidget(self.code)
        self.values = kit.label("", "learn_caption", "accent", True)
        column.addWidget(self.values)
        pair.addWidget(panel, 3)
        controls = kit.box(None, spacing=4, horizontal=True)
        layout.addLayout(controls)
        self.play = kit.button("재생", "primary")
        self.play.setAccessibleName(title + " 재생")
        self.play.clicked.connect(self.toggle)
        self.play.setToolTip("녹화를 반복 재생하거나 현재 장면에서 멈춥니다.")
        controls.addWidget(self.play)
        self.buttons = []
        for i, (name, _, _) in enumerate(self.steps):
            button = kit.chip(name)
            button.setProperty("scale", "s")
            button.setAccessibleName(name + " 장면 보기")
            button.clicked.connect(lambda _, step=i: self.seek(step))
            self.buttons.append(button)
            controls.addWidget(button, 3 if len(name) > 3 else 2)
        self.clock = kit.label("", "caption", "secondary")
        self.clock.setProperty("measure", "  8.8초")
        controls.addWidget(self.clock)
        self.refont()
        self.show_frame(0)

    def refont(self):
        # 수치가 바뀔 때 장면 버튼이 움직이지 않도록 한 줄 높이를 유지함.
        self.values.setFixedHeight(theme.TYPE["learn_caption"][1])

    def show_frame(self, index):
        second, tenth = divmod(index, 10)
        step = second // 2
        self.view.source.moveTo(tenth * FRAME, second * FRAME)
        self.view.update()
        self.clock.setText(f"  {second}.{tenth}초")
        if step != self.index // 20:
            name, lines, values = self.steps[step]
            self.view.setAccessibleName("turtlesim " + name)
            active = [self.code.labels[i - 1].text().strip() for i in lines]
            self.view.setAccessibleDescription(values + " · " + " · ".join(active))
            self.values.setText(values)
            for i, label in enumerate(self.code.labels, 1):
                label.setProperty("executing", i in lines)
                kit.repolish(label)
            for i, button in enumerate(self.buttons):
                button.setChecked(i == step)
        self.index = index

    def advance(self):
        if self.timer.isActive() and self.visibleRegion().isEmpty():
            self.pause()
            return
        self.show_frame((self.index + 1) % (len(self.steps) * 20))

    def pause(self):
        self.timer.stop()
        self.play.setText("재생")
        self.play.setAccessibleName(self.title + " 재생")

    def toggle(self):
        if self.timer.isActive():
            self.pause()
        else:
            self.play.setText("멈춤")
            self.play.setAccessibleName(self.title + " 멈춤")
            self.timer.start()

    def seek(self, step):
        self.pause()
        self.show_frame(step * 20)
        self.buttons[step].setChecked(True)

    def hideEvent(self, event):
        self.pause()
        super().hideEvent(event)
