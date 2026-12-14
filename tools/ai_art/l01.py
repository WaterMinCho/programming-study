# -*- coding: utf-8 -*-
"""1차시 학습 노트 그림(ai/learn/l01/assets). matplotlib(Agg)과 Pillow 로 그림.

출제자 컴퓨터에서만 돌림. 창을 띄우지 않고 파일만 씀. 그림에 찍는 숫자는 여기서 다시 계산하고 assert 로 확인함.
  python tools/ai_art/l01.py            전부 그림
  python tools/ai_art/l01.py 1a-2 1d-3  고른 것만 그림
한도(설계 7.4): 파일 폭 1120px, 높이 600px 이하, GIF 250KB·10장·장 1600~2500ms·64색, PNG 150KB.
"""
import math
import os
import sys
from decimal import Decimal
from fractions import Fraction

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch, Rectangle  # noqa: E402
from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from tools.ai_art import iso, quantize  # noqa: E402

OUT = os.path.join(ROOT, "ai", "learn", "l01", "assets")
FONTS = os.path.join(ROOT, "gui", "fonts")
for name in ("NanumGothic-Regular.ttf", "NanumGothic-Bold.ttf", "D2Coding-Regular.ttf", "D2Coding-Bold.ttf"):
    font_manager.fontManager.addfont(os.path.join(FONTS, name))
plt.rcParams.update({
    "font.family": ["NanumGothic", "DejaVu Sans"], "axes.unicode_minus": False, "font.size": 22,
    "axes.titlesize": 24, "axes.labelsize": 22, "xtick.labelsize": 20, "ytick.labelsize": 20,
    "axes.edgecolor": "#9ca3af", "figure.facecolor": "white", "axes.facecolor": "white", "savefig.facecolor": "white",
    "mathtext.fontset": "dejavusans",
})

INK, MUTED, FAINT, GRID = "#1f2937", "#6b7280", "#d1d5db", "#eef0f3"
BLUE, RED, ORANGE, GREEN, PURPLE = "#2563eb", "#dc2626", "#ea580c", "#059669", "#7c3aed"
BLUE_L, ORANGE_L, GREEN_L, GRAY_L, HL = "#dbeafe", "#ffedd5", "#d1fae5", "#f3f4f6", "#fef3c7"
PURPLE_L = "#ede9fe"
CODE = ["D2Coding", "DejaVu Sans Mono"]
# 한 단원 안에서 한 색은 한 뜻이고, 뜻은 그 그림의 캡션이나 장 설명에 적음. 검정과 회색은 뜻 없는 글자, 선, 바탕임
# 1a 단원 색: 파랑은 순전파와 예측, 빨강은 손실 계산과 손실, 주황은 역전파와 기울기, 초록은 갱신과 갱신한 w.
#   1a-3 은 세 칸 모두 갱신한 w 를 초록으로 찍고 학습률은 칸 제목으로 나눔
# 1b 단원 색: 초록은 w 와 w 를 바꾸는 step, 주황은 w 의 기울기와 그 칸을 채우는 backward, 파랑은 예측, 빨강은 손실,
#   노랑은 실행한 줄이 다룬 칸, 보라는 노트북 01 이 미리 보여 주는 단계. 진한 코드 칸의 밝은 줄은 지금 실행하는 줄
# 1c 단원 색: 파랑은 numpy 배열(1c-1), 보라는 같은 상자를 함께 가리키는 이름(y = x 의 y, x2), 초록은 copy() 가 만든
#   새 상자와 그 이름, 노랑은 값을 바꾼 칸. 처음 만든 이름 x, x1 은 검정
# 1d 단원 색: 파랑은 순전파, 주황은 기울기(접선의 기울기)와 그것을 구하는 역전파, 초록은 중앙 차분, 회색 점선은 전진 차분,
#   노랑은 출력, 빨강은 가로 변화 dx, 보라는 세로 변화 dy. 1d-4 의 픽셀 칸은 밝기 값이 클수록 밝은 회색
# 1e 단원 색: 보라는 수치 미분(fdiff)과 그 오차, 초록은 fdiff 가 돌려준 함수 diff, 파랑은 자동 미분(backward),
#   주황은 기울기, 빨강은 오차가 가장 작은 h. 함수 곡선은 검정
# 1f 단원 색: 보라는 클래스 Point, 파랑은 __call__, 초록은 forward, 노랑은 결과, 주황은 자식 draw 가 그린 원.
#   검은 점은 Point 의 점이고, 1f-2 의 회색 점은 p 가 있던 자리
# 1g 단원 색: 파랑은 몫, 주황은 나머지, 초록은 코드가 고르거나 돌려준 결과, 빨강은 오류, 보라는 f-string 의 서식 .4f
M = "−"  # 빼기표
WIDTH = 1120
MAX_H = 600
KB = 1024
FIGS = {}


def figure(name):
    def wrap(fn):
        FIGS[name] = fn
        return fn
    return wrap


def sign(text):
    """화면에 보일 숫자 글. 빼기는 빼기표로."""
    return str(text).replace("-", M)


def dec(value, places=None):
    """Fraction·float 을 짧은 소수 글로."""
    if places is not None:
        value = round(float(value), places)
    d = Decimal(str(float(value))) if not isinstance(value, Fraction) else Decimal(value.numerator) / Decimal(value.denominator)
    out = format(d.normalize(), "f")
    if "." in out:
        out = out.rstrip("0").rstrip(".")
    return sign("0" if out == "-0" else out)


# 그리기 도우미. 캔버스는 가로 112칸(칸 하나 10px), 세로 h칸

def canvas(h):
    assert h * 10 <= MAX_H
    fig = plt.figure(figsize=(WIDTH / 100, h / 10), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 112)
    ax.set_ylim(0, h)
    ax.axis("off")
    return fig, ax


def box(ax, x, y, w, h, text="", fc="white", ec=INK, size=22, color=INK, lw=2.0, weight="normal", family=None, ls="-"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.2", fc=fc, ec=ec, lw=lw, ls=ls, zorder=2))
    if text:
        kw = {"family": family} if family else {}
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=size, color=color, weight=weight, zorder=3, **kw)


def label(ax, x, y, text, size=22, color=INK, ha="left", va="center", weight="normal", family=None, bg=None):
    kw = {"family": family} if family else {}
    if bg:
        kw["bbox"] = {"boxstyle": "round,pad=0.25", "fc": bg, "ec": bg}
    return ax.text(x, y, text, ha=ha, va=va, fontsize=size, color=color, weight=weight, zorder=4, **kw)


def arrow(ax, x1, y1, x2, y2, color=INK, lw=2.5, style="-|>", rad=0.0, ms=22):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle=style, mutation_scale=ms, color=color, lw=lw,
                                 connectionstyle="arc3,rad=%s" % rad, zorder=3))


def title(ax, text, h, size=24):
    label(ax, 3, h - 3.2, text, size=size, weight="bold")


def tidy(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.grid(True, color=GRID, lw=1.0)
    ax.set_axisbelow(True)


def to_image(fig):
    fig.canvas.draw()
    buf = np.asarray(fig.canvas.buffer_rgba())
    img = Image.fromarray(buf[..., :3].copy())
    plt.close(fig)
    assert img.size[0] == WIDTH and img.size[1] <= MAX_H, img.size
    return img


def save_gif(name, frames, durations):
    assert 2 <= len(frames) <= 10 and len(frames) == len(durations), name
    assert all(1600 <= d <= 2500 for d in durations), name
    w, h = frames[0].size
    for f in frames:
        assert f.size == (w, h)
    q = quantize(frames)
    path = os.path.join(OUT, name + ".gif")
    q[0].save(path, save_all=True, append_images=q[1:], duration=durations, loop=0, optimize=False, disposal=1)
    size = os.path.getsize(path)
    assert size <= 250 * KB, (name, size)
    with Image.open(path) as check:
        assert check.n_frames == len(frames), (name, check.n_frames)
    return path, size


def save_png(name, img):
    q = quantize([img])[0]
    path = os.path.join(OUT, name + ".png")
    q.save(path, optimize=True)
    size = os.path.getsize(path)
    assert size <= 150 * KB, (name, size)
    return path, size


# 1a 학습 한 바퀴: x = 2, w = 2, 정답 5, 손실 = (예측 − 정답)^2, 학습률 0.1

X1A, T1A, LR1A = 2, 5, Fraction(1, 10)


def rounds(n):
    w, out = Fraction(2), []
    for _ in range(n):
        pred = w * X1A
        loss = (pred - T1A) ** 2
        grad = 2 * (pred - T1A) * X1A
        new = w - LR1A * grad
        out.append((w, pred, loss, grad, new))
        w = new
    return out


R1A = rounds(3)
assert [dec(r[0]) for r in R1A] == ["2", "2.4", "2.48"]
assert [dec(r[1]) for r in R1A] == ["4", "4.8", "4.96"]
assert [dec(r[2]) for r in R1A] == ["1", "0.04", "0.0016"]
assert [dec(r[3]) for r in R1A] == [M + "4", M + "0.8", M + "0.16"]
assert dec(R1A[1][4]) == "2.48"


@figure("1a-1")
def loss_png():
    fig, ax = canvas(36)
    title(ax, "순전파로 예측을 내고 정답과 비교해 손실을 측정합니다", 36)
    pred = 2 * X1A
    loss = (pred - T1A) ** 2
    assert (pred, loss) == (4, 1)
    for x, w, name, val, fc in ((3, 13, "입력", "x = 2", GRAY_L), (21, 17, "파라미터", "× w(= 2)", GRAY_L), (43, 11, "예측", "4", BLUE_L)):
        label(ax, x + w / 2, 25, name, size=20, color=MUTED, ha="center")
        box(ax, x, 15, w, 7, val, fc=fc, ec=BLUE if name == "예측" else INK, size=24)
    arrow(ax, 16.4, 18.5, 20.6, 18.5)
    arrow(ax, 38.4, 18.5, 42.6, 18.5)
    label(ax, 3, 8, "순전파: 2 × 2 = 4", size=22, color=BLUE)
    # 수직선
    x0, x1 = 62, 108
    def at(v):
        return x0 + (x1 - x0) * v / 6
    ax.plot([x0, x1], [14, 14], color=INK, lw=2)
    for v in range(7):
        ax.plot([at(v), at(v)], [13.3, 14.7], color=INK, lw=2)
        label(ax, at(v), 11.3, str(v), size=20, color=MUTED, ha="center")
    ax.add_patch(Circle((at(4), 14), 0.9, color=BLUE, zorder=5))
    ax.add_patch(Circle((at(5), 14), 0.9, color=INK, zorder=5))
    label(ax, at(4) - 0.6, 18, "예측 4", size=22, color=BLUE, ha="right")
    label(ax, at(5) + 0.6, 18, "정답 5", size=22, color=INK, ha="left")
    ax.annotate("", xy=(at(5), 22), xytext=(at(4), 22), arrowprops={"arrowstyle": "<->", "color": RED, "lw": 2.5})
    label(ax, (at(4) + at(5)) / 2, 24.5, "차이 1", size=22, color=RED, ha="center")
    label(ax, 62, 5, "손실 = $(4 - 5)^2$ = 1", size=24, color=RED, weight="bold")
    return save_png("1a-1", to_image(fig))


# 1a-2 는 iso.Sheet(파일 px, y 아래로)로 그림. 고리 카드는 지금 단계만 진한 칠과 흰 굵은 글(solid), 나머지는 옅은 칠(seen).
# 화살표는 출발 카드 색. 오른쪽 판의 옅은 칠 띠는 그 장에서 새로 계산한 줄
RING = {"순전파": (310, 112), "손실 계산": (510, 272), "역전파": (310, 432), "갱신": (110, 272)}
RING_TONE = {"순전파": "blue", "손실 계산": "red", "역전파": "orange", "갱신": "green"}
RING_ARROWS = [(((404, 120), (510, 236)), "blue"), (((510, 308), (404, 424)), "red"),
               (((216, 424), (110, 308)), "orange"), (((110, 236), (216, 120)), "green")]
PANEL = (640, 70, 1090, 456)


def ring(s, on=None):
    for name, at in RING.items():
        s.card(at, [name], RING_TONE[name], "solid" if name == on else "seen", size=26, pad=(20, 14), width=176)
    for (start, end), tone in RING_ARROWS:
        s.arrow(start, end, iso.TONES[tone][1], bend=0.28, width=3)


def panel(s, lines):
    """lines 항목은 (글, 색, 띠 색 이름 또는 None). 띠 색이 같은 줄이 이어지면 띠 하나로 묶음."""
    s.plate(PANEL)
    ys = [PANEL[1] + 48 + 64 * k for k in range(len(lines))]
    assert ys[-1] + 32 <= PANEL[3]
    for k, (_, _, tone) in enumerate(lines):
        if tone and (k == 0 or lines[k - 1][2] != tone):
            end = k
            while end + 1 < len(lines) and lines[end + 1][2] == tone:
                end += 1
            s.plate((PANEL[0] + 12, ys[k] - 28, PANEL[2] - 12, ys[end] + 28), iso.TONES[tone][0], None, 8)
    for y, (text, color, tone) in zip(ys, lines):
        s.prose((PANEL[0] + 26, y), text, 28, color, bold=tone is not None)


@figure("1a-2")
def cycle_gif():
    frames, durs = [], []
    r1, r2, r3 = R1A
    steps = [
        (None, [("시작: w = 2", INK, None), ("입력 x = 2, 정답 5", MUTED, None), ("학습률 0.1", MUTED, None)], 2200),
        ("순전파", [("w = 2", INK, None), ("예측 = 2 × 2 = %s" % dec(r1[1]), BLUE, "blue")], 2000),
        ("손실 계산", [("w = 2", INK, None), ("예측 4", BLUE, None),
                   ("손실 = (4 %s 5)² = %s" % (M, dec(r1[2])), RED, "red")], 2000),
        ("역전파", [("w = 2", INK, None), ("예측 4, 손실 1", MUTED, None), ("w의 기울기 = %s" % dec(r1[3]), ORANGE, "orange")],
         2200),
        ("갱신", [("w = 2 %s 0.1 × (%s)" % (M, dec(r1[3])), GREEN, "green"), ("   = %s" % dec(r1[4]), GREEN, "green"),
                ("기울기가 음수라 w가 커집니다", MUTED, None)], 2400),
        (None, [("둘째 바퀴", INK, None), ("예측 %s" % dec(r2[1]), BLUE, None), ("손실 %s" % dec(r2[2]), RED, None),
                ("기울기 %s" % dec(r2[3]), ORANGE, None), ("새 w = %s" % dec(r2[4]), GREEN, None)], 2400),
    ]
    for on, lines, ms in steps:
        s = iso.Sheet(WIDTH, 500)
        s.text((30, 34), "학습 한 바퀴", 30, INK, True, anchor="lm")
        ring(s, on)
        panel(s, lines)
        frames.append(s.image())
        durs.append(ms)
    s = iso.Sheet(WIDTH, 500)
    s.text((30, 34), "학습 한 바퀴를 세 번", 30, INK, True, anchor="lm")
    ring(s)
    rows = [[str(k + 1), dec(r[0]), dec(r[2])] for k, r in enumerate(R1A)]
    assert [row[2] for row in rows] == ["1", "0.04", "0.0016"]
    rect = s.table(PANEL[0], PANEL[1], [120, 140, 150], ["바퀴", ("w", MUTED, False, True), "손실"], rows, "llr", size=28,
                   row_h=66, band=("손실이 1 → %s → %s" % (rows[1][2], rows[2][2]), "red"))
    assert rect == PANEL, rect
    frames.append(s.image())
    durs.append(2500)
    frames[-1].save(os.path.join(OUT, "_1a-5.tmp.png"))
    out = save_gif("1a-2", frames, durs)
    img = Image.open(os.path.join(OUT, "_1a-5.tmp.png")).convert("RGB")
    os.remove(os.path.join(OUT, "_1a-5.tmp.png"))
    save_png("1a-5", img)
    return out


def lr_path(lr, n):
    ws = [Fraction(2)]
    for _ in range(n):
        ws.append(ws[-1] - lr * (8 * ws[-1] - 20))
    return ws


def L(w):
    return (2 * w - 5) ** 2


LRS = (Fraction(1, 100), Fraction(1, 10), Fraction(3, 10))
PATHS = [lr_path(lr, 4) for lr in LRS]
assert [dec(w, 2) for w in PATHS[0]] == ["2", "2.04", "2.08", "2.11", "2.14"]
assert [dec(w) for w in PATHS[1]] == ["2", "2.4", "2.48", "2.496", "2.4992"]
assert [dec(w, 2) for w in PATHS[2]] == ["2", "3.2", "1.52", "3.87", "0.58"]
assert [dec(L(w), 2) for w in PATHS[2]] == ["1", "1.96", "3.84", "7.53", "14.76"]
assert dec(L(PATHS[0][4]), 2) == "0.51"


@figure("1a-3")
def lr_gif():
    frames, durs = [], []
    ws = np.linspace(0, 4.4, 200)
    texts = ["시작: 세 칸 모두 w = 2, 손실 1", "1번 갱신", "2번 갱신", "3번 갱신", "4번 갱신"]
    for k in range(6):
        fig = plt.figure(figsize=(11.2, 5.2), dpi=100)
        upto = min(k, 4)
        fig.text(0.015, 0.94, texts[k] if k < 5 else "네 번 갱신한 뒤", fontsize=24, weight="bold", color=INK)
        for p, (lr, path) in enumerate(zip(LRS, PATHS)):
            ax = fig.add_axes([0.06 + p * 0.325, 0.22, 0.27, 0.6])
            tidy(ax)
            ax.plot(ws, (2 * ws - 5) ** 2, color=MUTED, lw=2)
            ax.set_xlim(0, 4.4)
            ax.set_ylim(-0.8, 16)
            ax.set_xticks([0, 1, 2, 2.5, 4])
            ax.set_xticklabels(["0", "1", "2", "", "4"])
            ax.set_yticks([0, 5, 10, 15])
            ax.set_title("학습률 %s" % dec(lr), fontsize=22, color=INK, pad=6)
            ax.axvline(2.5, color=FAINT, lw=1.5, ls="--")
            xs = [float(w) for w in path[:upto + 1]]
            ys = [float(L(w)) for w in path[:upto + 1]]
            ax.plot(xs, ys, color=GREEN, lw=2, marker="o", ms=9, zorder=4)
            ax.plot(xs[-1:], ys[-1:], marker="o", ms=14, color=GREEN, zorder=5)
            w_now = path[upto]
            loss_now = L(w_now)
            loss_txt = "0.0001 미만" if loss_now < Fraction(1, 10000) else dec(loss_now, 4 if p == 1 else 2)
            ax.set_xlabel("w = %s,  손실 %s" % (dec(w_now, 4 if p == 1 else 2), loss_txt), fontsize=20, color=INK)
            if k == 5:
                ax.text(2.2, 12.5, ["느림", "최적점에 가까워짐", "발산"][p], fontsize=24, color=INK, weight="bold", ha="center",
                        bbox={"boxstyle": "round,pad=0.3", "fc": "white", "ec": FAINT})
        frames.append(to_image(fig))
        durs.append(2500 if k == 5 else 2400 if k == 4 else 2200)
    return save_gif("1a-3", frames, durs)


@figure("1a-4")
def traits_png():
    fig, ax = canvas(40)
    title(ax, "학습의 특징", 40)
    label(ax, 3, 31.5, "점진적 개선", size=22, weight="bold")
    vals = [float(r[2]) for r in R1A]
    for k, v in enumerate(vals):
        hgt = max(0.4, 18 * v)
        ax.add_patch(Rectangle((5 + 10 * k, 6), 6, hgt, color=RED, zorder=2))
        label(ax, 8 + 10 * k, 6 + hgt + 1.6, dec(R1A[k][2]), size=19, ha="center", color=INK)
        label(ax, 8 + 10 * k, 3.5, "%d바퀴" % (k + 1), size=17, ha="center", color=MUTED)
    label(ax, 39, 31.5, "자동화", size=22, weight="bold")
    box(ax, 39, 17, 34, 9, "사람이 정하는 것\n모델, 손실, 학습률", fc=GRAY_L, ec=FAINT, size=18)
    box(ax, 39, 5, 34, 9, "컴퓨터가 하는 것\n기울기 계산, 갱신", fc="white", ec=INK, size=18)
    label(ax, 77, 31.5, "일반화", size=22, weight="bold")
    box(ax, 77, 17, 32, 9, "학습에 쓴 데이터\n손실을 줄이며 학습", fc=GRAY_L, ec=FAINT, size=18)
    box(ax, 77, 5, 32, 9, "처음 보는 데이터\n잘 맞히는지 따로 확인", fc="white", ec=INK, size=18)
    return save_png("1a-4", to_image(fig))


# 1b PyTorch 다섯 줄

@figure("1b-1")
def roles_png():
    fig, ax = canvas(40)
    title(ax, "누가 무엇을 맡나", 40)
    box(ax, 3, 3, 42, 29, fc=GRAY_L, ec=FAINT)
    label(ax, 6, 28, "사람이 정하는 것", size=22, weight="bold")
    for k, t in enumerate(["모델 구조(층을 몇 개, 어떻게)", "손실 함수 고르기", "학습률"]):
        label(ax, 7, 22 - 6 * k, "· " + t, size=20)
    box(ax, 48, 3, 61, 29, fc="white", ec=INK)
    label(ax, 51, 28, "PyTorch가 맡는 것", size=22, weight="bold")
    for k, t in enumerate(["자동 미분(Autograd): 기울기 계산", "손실 함수와 옵티마이저 모듈",
                           "텐서 연산(numpy와 비슷한 문법)", "GPU 가속"]):
        label(ax, 52, 22 - 5.2 * k, "· " + t, size=20)
    return save_png("1b-1", to_image(fig))


CODE5 = ["optimizer.zero_grad()", "output = model(input)", "loss = fn(output, target)", "loss.backward()", "optimizer.step()"]


def five_lines(ax, on, h=50):
    box(ax, 3, 4, 54, h - 12, fc="#253747", ec="#253747")
    for k, line in enumerate(CODE5):
        y = h - 13 - 7 * k
        if k == on:
            ax.add_patch(Rectangle((4, y - 3), 52, 6, color="#3d6187", zorder=2.5))
        label(ax, 6, y, "%d  %s" % (k + 1, line), size=21, family=CODE, color="#e0e8f0" if k == on else "#9fb2c4")


def cells(ax, vals, lit, h=50):
    names = ["w", "w의 기울기", "예측", "손실"]
    colors = [GREEN, ORANGE, BLUE, RED]
    for k, (n, v) in enumerate(zip(names, vals)):
        y = h - 16 - 8.5 * k
        label(ax, 62, y, n, size=21, color=MUTED)
        box(ax, 82, y - 3, 26, 6, v, fc=HL if n in lit else "white", ec=colors[k] if n in lit else FAINT,
            size=22, color=colors[k] if v not in ("", "비어 있음") else MUTED, lw=3 if n in lit else 2)


@figure("1b-2")
def five_gif():
    r1, r2 = R1A[0], R1A[1]
    states = [
        (None, ["2", "비어 있음", "", ""], [], 2200),
        (0, ["2", "비어 있음", "", ""], ["w의 기울기"], 1800),
        (1, ["2", "비어 있음", dec(r1[1]), ""], ["예측"], 1800),
        (2, ["2", "비어 있음", dec(r1[1]), dec(r1[2])], ["손실"], 1800),
        (3, ["2", dec(r1[3]), dec(r1[1]), dec(r1[2])], ["w의 기울기"], 2200),
        (4, [dec(r1[4]), dec(r1[3]), dec(r1[1]), dec(r1[2])], ["w"], 2200),
    ]
    frames, durs = [], []
    for on, vals, lit, ms in states:
        fig, ax = canvas(50)
        title(ax, "다섯 줄을 한 줄씩 실행하기 (x = 2, 정답 5, 학습률 0.1)", 50, size=22)
        five_lines(ax, on)
        cells(ax, vals, lit)
        frames.append(to_image(fig))
        durs.append(ms)
    frames[-1].copy().save(os.path.join(OUT, "_1b-5.tmp.png"))
    fig, ax = canvas(50)
    title(ax, "다음 바퀴도 같은 다섯 줄", 50, size=22)
    five_lines(ax, None)
    cells(ax, [dec(r2[4]), dec(r2[3]), dec(r2[1]), dec(r2[2])], ["w", "w의 기울기", "예측", "손실"])
    frames.append(to_image(fig))
    durs.append(2500)
    out = save_gif("1b-2", frames, durs)
    img = Image.open(os.path.join(OUT, "_1b-5.tmp.png")).convert("RGB")
    os.remove(os.path.join(OUT, "_1b-5.tmp.png"))
    save_png("1b-5", img)
    return out


@figure("1b-3")
def train_eval_png():
    fig, ax = canvas(40)
    title(ax, "학습할 때와 평가할 때", 40)
    label(ax, 3, 28, "학습", size=22, weight="bold")
    names = ["zero_grad", "model", "fn", "backward", "step"]
    fills = {3: (ORANGE_L, ORANGE), 4: (GREEN_L, GREEN)}
    for k, n in enumerate(names):
        fc, ec = fills.get(k, (GRAY_L, FAINT))
        box(ax, 14 + 19 * k, 24.5, 16, 7, n, fc=fc, ec=ec, size=20, family=CODE)
        if k:
            arrow(ax, 14 + 19 * k - 3, 28, 14 + 19 * k - 0.4, 28, lw=2)
    label(ax, 14, 21, "기울기 기록을 켜 두고 다섯 줄을 모두 실행", size=18, color=MUTED)
    label(ax, 3, 11, "평가", size=22, weight="bold")
    box(ax, 13, 4, 55, 13, fc=GRAY_L, ec=INK, ls="--")
    label(ax, 15, 14.5, "with torch.no_grad():", size=19, family=CODE)
    box(ax, 17, 5.5, 18, 6, "model", fc="white", ec=FAINT, size=20, family=CODE)
    arrow(ax, 35.5, 8.5, 39, 8.5, lw=2)
    box(ax, 39.5, 5.5, 26, 6, "정확도 계산", fc="white", ec=FAINT, size=20)
    for k, n in enumerate(["backward", "step"]):
        box(ax, 73 + 18 * k, 7, 15, 6, n, fc="white", ec=FAINT, size=19, family=CODE, color=FAINT)
        ax.plot([73 + 18 * k, 88 + 18 * k], [7, 13], color=INK, lw=2.5, zorder=4)
    label(ax, 73, 3, "평가에서는 부르지 않는 줄", size=18, color=MUTED)
    return save_png("1b-3", to_image(fig))


@figure("1b-4")
def dev_order_png():
    fig, ax = canvas(46)
    title(ax, "딥러닝 개발 순서 아홉 단계와 노트북 01", 46)
    steps = ["문제 정의", "데이터 수집", "전처리", "모델 설계", "학습", "평가", "개선", "배포", "모니터링"]
    notes = {"데이터 수집": "이미지 폴더\n받기", "전처리": "크기와 값\n맞추기", "모델 설계": "마지막 층\n바꾸기",
             "학습": "fit 의\n다섯 줄", "평가": "fit 의\n평가 부분"}
    assert len(steps) == 9
    for k, s in enumerate(steps):
        row, col = divmod(k, 5)
        x = 3 + col * 22 if row == 0 else 3 + (col + 0.5) * 22
        y = 30 if row == 0 else 9
        lit = s in notes
        box(ax, x, y, 18, 7, s, fc=PURPLE_L if lit else GRAY_L, ec=PURPLE if lit else FAINT, size=20,
            color=PURPLE if lit else INK, weight="bold" if s == "학습" else "normal")
        if lit:
            label(ax, x + 9, y - 4.2, notes[s], size=16, color=MUTED, ha="center", va="center")
        if k % 5 != 0 and not (row == 1 and col == 0):
            px = x - 4 + 0.4
            arrow(ax, px, y + 3.5, x - 0.4, y + 3.5, lw=2)
    ax.plot([100, 100, 25], [30, 20, 20], color=MUTED, lw=2, zorder=2)
    arrow(ax, 25, 20, 25, 16.4, color=MUTED, lw=2)
    label(ax, 64, 2.5, "보라 칸: 노트북 01 이 미리 보여 주는 부분", size=18, color=PURPLE)
    return save_png("1b-4", to_image(fig))


# 1c 대입과 copy

def cells_row(ax, x, y, vals, fc="white", ec=INK, w=6, h=6, lit=None, size=22, color=INK):
    for k, v in enumerate(vals):
        box(ax, x + w * k, y, w, h, sign(v), fc=HL if lit == k else fc, ec=ec, size=size, color=color, lw=2)


@figure("1c-1")
def plus_png():
    fig, ax = canvas(40)
    title(ax, "리스트의 +와 numpy 배열의 +", 40)
    label(ax, 3, 27, "리스트", size=22, weight="bold")
    cells_row(ax, 22, 24, [1, 2, 3], fc=GRAY_L)
    label(ax, 42, 27, "+", size=26, ha="center")
    cells_row(ax, 45, 24, [4, 5, 6], fc=GRAY_L)
    label(ax, 64.5, 27, "→", size=26, ha="center")
    cells_row(ax, 68, 24, [1, 2, 3, 4, 5, 6], fc=GRAY_L)
    label(ax, 68, 20.5, "이어 붙이기: 원소 여섯 개", size=18, color=MUTED)
    assert [1, 2, 3] + [4, 5, 6] == [1, 2, 3, 4, 5, 6]
    label(ax, 3, 10, "numpy 배열", size=22, weight="bold")
    cells_row(ax, 22, 7, [1, 2, 3], fc=BLUE_L, ec=BLUE)
    label(ax, 42, 10, "+", size=26, ha="center")
    cells_row(ax, 45, 7, [4, 5, 6], fc=BLUE_L, ec=BLUE)
    label(ax, 64.5, 10, "→", size=26, ha="center")
    total = [a + b for a, b in zip([1, 2, 3], [4, 5, 6])]
    assert total == [5, 7, 9]
    cells_row(ax, 68, 7, total, fc=BLUE_L, ec=BLUE)
    label(ax, 68, 3.5, "같은 자리끼리 더하기: 1+4, 2+5, 3+6", size=18, color=MUTED)
    return save_png("1c-1", to_image(fig))


def tag(ax, x, y, name, color):
    box(ax, x, y, 9, 6, name, fc="white", ec=color, size=24, color=color, weight="bold", family=CODE, lw=3)


@figure("1c-2")
def alias_gif():
    a = [5, 7, 9]
    b_alias = a
    b_alias[0] = 100
    assert b_alias == [100, 7, 9] and a is b_alias
    a2 = [5, 7, 9]
    b2 = list(a2)
    a2[0] = 100
    assert (a2, b2) == ([100, 7, 9], [5, 7, 9])
    x = np.array([5, 7, 9])
    y = x
    x[0] = 100
    assert str(y) == "[100   7   9]"  # print(y) 가 찍는 글
    states = [
        ("x = np.array([5, 7, 9])", [5, 7, 9], None, False, None, 2200),
        ("y = x", [5, 7, 9], None, True, None, 2200),
        ("x[0] = 100", [100, 7, 9], None, True, 0, 2000),
        ("print(y)  →  [100   7   9]", [100, 7, 9], None, True, None, 2400),
        ("y = x.copy()", [5, 7, 9], [5, 7, 9], False, None, 2400),
        ("x[0] = 100", [100, 7, 9], [5, 7, 9], False, 0, 2400),
    ]
    frames, durs = [], []
    for code, box_a, box_b, shared, lit, ms in states:
        fig, ax = canvas(46)
        label(ax, 3, 41, code, size=26, family=CODE, color=INK, weight="bold", bg=GRAY_L)
        label(ax, 60, 34, "메모리", size=20, color=MUTED)
        box(ax, 58, 3, 51, 28, fc="#fafafa", ec=FAINT, ls="--")
        tag(ax, 6, 22, "x", INK)
        cells_row(ax, 66, 21, box_a, w=10, h=7, lit=lit, size=24)
        arrow(ax, 15.5, 25, 65.5, 24.5, color=INK, lw=3)
        if shared:
            tag(ax, 6, 8, "y", PURPLE)
            arrow(ax, 15.5, 11, 65.5, 22.5, color=PURPLE, lw=3)
        if box_b is not None:
            tag(ax, 6, 8, "y", GREEN)
            cells_row(ax, 66, 7, box_b, w=10, h=7, size=24, fc=GREEN_L, ec=GREEN)
            arrow(ax, 15.5, 11, 65.5, 10.5, color=GREEN, lw=3)
            label(ax, 97, 4.5, "새 상자", size=18, color=GREEN)
        frames.append(to_image(fig))
        durs.append(ms)
    return save_gif("1c-2", frames, durs)


@figure("1c-3")
def assign_copy_png():
    fig, ax = canvas(40)
    title(ax, "x[0] = 100 을 실행한 뒤", 40)
    for side, (code, shared) in enumerate((("y = x", True), ("y = x.copy()", False))):
        ox = 3 + side * 56
        box(ax, ox, 3, 52, 30, fc=GRAY_L, ec=FAINT)
        label(ax, ox + 2, 29, code, size=24, family=CODE, weight="bold")
        tag(ax, ox + 2, 17, "x", INK)
        tag(ax, ox + 2, 6, "y", PURPLE if shared else GREEN)
        cells_row(ax, ox + 22, 17, [100, 7, 9], w=8, h=6, lit=0, size=22)
        arrow(ax, ox + 11.5, 20, ox + 21.5, 20, color=INK, lw=3)
        if shared:
            arrow(ax, ox + 11.5, 9, ox + 21.5, 18.5, color=PURPLE, lw=3)
            label(ax, ox + 22, 9, "y도 [100, 7, 9]", size=20, color=PURPLE)
        else:
            cells_row(ax, ox + 22, 6, [5, 7, 9], w=8, h=6, size=22, fc=GREEN_L, ec=GREEN)
            arrow(ax, ox + 11.5, 9, ox + 21.5, 9, color=GREEN, lw=3)
    return save_png("1c-3", to_image(fig))


@figure("1c-4")
def tensor_share_png():
    fig, ax = canvas(40)
    title(ax, "텐서와 numpy 배열의 메모리", 40)
    x1 = [1.0] * 5
    x2 = x1  # .data.numpy() 는 같은 메모리를 봄
    x3 = list(x1)  # .copy() 는 새 메모리
    x1[1] = -1.0
    assert x2 == [1.0, -1.0, 1.0, 1.0, 1.0] and x3 == [1.0] * 5
    box(ax, 3, 18, 15, 6, "x1 (텐서)", fc="white", ec=INK, size=19, color=INK)
    box(ax, 3, 9, 15, 6, "x2", fc="white", ec=PURPLE, size=20, color=PURPLE, family=CODE)
    cells_row(ax, 30, 14, ["1.", "-1.", "1.", "1.", "1."], w=9, h=6, lit=1, size=22)
    arrow(ax, 18.5, 21, 29.5, 18, color=INK, lw=3)
    arrow(ax, 18.5, 12, 29.5, 16, color=PURPLE, lw=3)
    label(ax, 30, 24, "같은 메모리: x1[1] = −1 이 x2에도 보임", size=18, color=MUTED)
    label(ax, 30, 10.5, "x2 = x1.data.numpy()", size=18, family=CODE, color=PURPLE)
    box(ax, 3, 1.5, 15, 6, "x3", fc="white", ec=GREEN, size=20, color=GREEN, family=CODE)
    cells_row(ax, 30, 1.5, ["1."] * 5, w=9, h=6, size=22, fc=GREEN_L, ec=GREEN)
    arrow(ax, 18.5, 4.5, 29.5, 4.5, color=GREEN, lw=3)
    label(ax, 77, 4.5, "x3 = x1.data.numpy().copy()", size=17, family=CODE, color=GREEN)
    return save_png("1c-4", to_image(fig))


# 1d 합성 함수와 미분: f(x) = 2x^2 + 2

def f2x(x):
    return 2 * x * x + 2


assert f2x(3) == 20 and (3 ** 2, 2 * 9, 18 + 2) == (9, 18, 20)


@figure("1d-1")
def compose_gif():
    vals = [3, 9, 18, 20]
    assert vals[1] == vals[0] ** 2 and vals[2] == vals[1] * 2 and vals[3] == vals[2] + 2 == f2x(3)
    names = [("f1", "제곱"), ("f2", "× 2"), ("f3", "+ 2")]
    frames, durs = [], []
    for k in range(6):
        fig, ax = canvas(40)
        title(ax, "합성 함수 f3(f2(f1(x)))", 40)
        box(ax, 3, 15, 12, 8, "x = 3", fc=GRAY_L, ec=FAINT, size=22)
        for j, (n, op) in enumerate(names):
            x = 22 + 24 * j
            lit = k in (j + 1,)
            box(ax, x, 13, 15, 12, "%s\n%s" % (n, op), fc=BLUE_L if lit else "white", ec=BLUE if (k >= j + 1 and k < 5) or lit else FAINT,
                size=22, color=BLUE if k >= j + 1 else INK)
            arrow(ax, x - 6.5, 19, x - 0.5, 19, color=BLUE if k >= j + 1 else FAINT, lw=2.5)
            if k >= j + 1:
                label(ax, x - 3.5, 23, str(vals[j]), size=22, color=BLUE, ha="center")
        arrow(ax, 89.5, 19, 95.5, 19, color=BLUE if k >= 3 else FAINT, lw=2.5)
        box(ax, 96, 15, 13, 8, "20" if k >= 3 else "y", fc=HL if k >= 3 else "white", ec=FAINT, size=24,
            weight="bold" if k >= 3 else "normal")
        if k >= 3:
            label(ax, 92.5, 23, str(vals[3]), size=22, color=BLUE, ha="center")
        if k == 3:
            label(ax, 22, 7, "입력에서 출력 쪽으로 차례로 계산: 순전파", size=20, color=BLUE)
        if k == 4:
            box(ax, 20.5, 10, 67.5, 18, fc="none", ec=INK, lw=3, ls="--")
            label(ax, 22, 6, "세 상자를 묶은 함수  f(x) = $2x^2 + 2$,  f(3) = 20", size=21, color=INK)
        if k == 5:
            arrow(ax, 102, 9, 9, 9, color=ORANGE, lw=3.5)
            label(ax, 55, 5, "역전파: 출력에서 입력 쪽으로 거슬러 가기", size=20, color=ORANGE, ha="center")
        frames.append(to_image(fig))
        durs.append([2200, 1800, 1800, 2400, 2200, 2400][k])
    return save_gif("1d-1", frames, durs)


@figure("1d-2")
def tangent_png():
    d = f2x(Fraction(3001, 1000)) - f2x(3)
    assert d == Fraction(12002, 1000000) and 4 * 3 == 12
    fig = plt.figure(figsize=(11.2, 5.0), dpi=100)
    ax = fig.add_axes([0.08, 0.14, 0.52, 0.74])
    tidy(ax)
    xs = np.linspace(0, 4.5, 200)
    ax.plot(xs, f2x(xs), color=INK, lw=2.5)
    ax.plot(xs, 20 + 12 * (xs - 3), color=ORANGE, lw=3)
    ax.plot([3], [20], "o", color=INK, ms=12)
    ax.set_xlim(0, 4.5)
    ax.set_ylim(0, 44)
    ax.set_xlabel("x")
    ax.set_ylabel("f(x)")
    ax.set_title("f(x) = $2x^2 + 2$ 와 x = 3 의 접선", loc="left", fontsize=22)
    ax.annotate("접선의 기울기 12", (2.05, 2.5), color=ORANGE, fontsize=22)
    fig.text(0.64, 0.80, "x = 3 에서 0.001 키우면", fontsize=21, color=INK)
    fig.text(0.64, 0.66, "x: 3 → 3.001", fontsize=21, color=MUTED, family=CODE)
    fig.text(0.64, 0.55, "f: 20 → %s" % dec(f2x(Fraction(3001, 1000))), fontsize=21, color=MUTED, family=CODE)
    fig.text(0.64, 0.40, "약 0.012 증가", fontsize=21, color=ORANGE)
    fig.text(0.64, 0.29, "0.012 ÷ 0.001 = 12", fontsize=21, color=ORANGE)
    fig.text(0.64, 0.13, "미분한 식 4x 에 x = 3 을 넣은 값", fontsize=19, color=MUTED)
    assert dec(f2x(Fraction(3001, 1000))) == "20.012002"
    return save_png("1d-2", to_image(fig))


DIFFS = []
for _h in (Fraction(1), Fraction(1, 2), Fraction(1, 10)):
    DIFFS.append((_h, (f2x(3 + _h) - f2x(3)) / _h, (f2x(3 + _h) - f2x(3 - _h)) / (2 * _h)))
assert [(dec(h), dec(fw), dec(c)) for h, fw, c in DIFFS] == [("1", "14", "12"), ("0.5", "13", "12"), ("0.1", "12.2", "12")]
assert (f2x(4), f2x(2), f2x(4) - f2x(2)) == (34, 10, 24)


@figure("1d-3")
def central_gif():
    xs = np.linspace(1.4, 4.6, 200)
    frames, durs = [], []

    def base(t):
        fig = plt.figure(figsize=(11.2, 5.4), dpi=100)
        ax = fig.add_axes([0.08, 0.13, 0.56, 0.75])
        tidy(ax)
        ax.plot(xs, f2x(xs), color=INK, lw=2.5)
        ax.plot(xs, 20 + 12 * (xs - 3), color=ORANGE, lw=2.5)
        ax.plot([3], [20], "o", color=INK, ms=11)
        ax.set_xlim(1.4, 4.6)
        ax.set_ylim(0, 46)
        ax.set_xlabel("x")
        ax.set_ylabel("f(x)")
        ax.set_title(t, loc="left", fontsize=22)
        return fig, ax

    def secant(ax, a, b, color, ls):
        fa, fb = float(f2x(a)), float(f2x(b))
        s = (fb - fa) / float(b - a)
        ax.plot(xs, fa + s * (xs - float(a)), color=color, lw=2.5, ls=ls)
        ax.plot([float(a), float(b)], [fa, fb], "o", color=color, ms=10)

    def side(fig, lines):
        y = 0.82
        for t, c in lines:
            fig.text(0.67, y, t, fontsize=21, color=c)
            y -= 0.11

    fig, ax = base("x = 3 에서 닿는 접선")
    side(fig, [("접선의 기울기 12", ORANGE)])
    frames.append(to_image(fig)); durs.append(2200)
    h, fw, c = DIFFS[0]
    fig, ax = base("h = 1 전진 차분")
    secant(ax, 3, 4, MUTED, "--")
    side(fig, [("점 (3, 20), (4, 34)", MUTED), ("(34 %s 20) ÷ 1 = %s" % (M, dec(fw)), MUTED), ("접선 12", ORANGE)])
    frames.append(to_image(fig)); durs.append(2200)
    fig, ax = base("h = 1 중앙 차분")
    secant(ax, 3, 4, FAINT, "--")
    secant(ax, 2, 4, GREEN, "-")
    side(fig, [("점 (2, 10), (4, 34)", GREEN), ("24 ÷ 2 = %s" % dec(c), GREEN), ("접선과 나란한 선", GREEN), ("전진 차분 14", MUTED)])
    frames.append(to_image(fig)); durs.append(2400)
    for (h, fw, c), ms in zip(DIFFS[1:], (2200, 2400)):
        fig, ax = base("h = %s" % dec(h))
        secant(ax, 3, 3 + h, MUTED, "--")
        secant(ax, 3 - h, 3 + h, GREEN, "-")
        side(fig, [("전진 차분 %s" % dec(fw), MUTED), ("중앙 차분 %s" % dec(c), GREEN), ("접선 12", ORANGE)])
        frames.append(to_image(fig)); durs.append(ms)
    fig, ax = base("이 함수의 x = 3 에서 중앙 차분은 h와 상관없이 12")
    for h, fw, c in DIFFS:
        secant(ax, 3, 3 + h, FAINT, "--")
    secant(ax, 2, 4, GREEN, "-")
    fig.text(0.67, 0.82, "h      전진   중앙", fontsize=21, color=MUTED, family=CODE)
    for k, (h, fw, c) in enumerate(DIFFS):
        fig.text(0.67, 0.70 - 0.1 * k, "%-6s %-6s %s" % (dec(h), dec(fw), dec(c)), fontsize=22, family=CODE)
    fig.text(0.67, 0.30, "접선 기울기 12", fontsize=21, color=ORANGE)
    frames.append(to_image(fig)); durs.append(2500)
    frames[-1].save(os.path.join(OUT, "_1d-5.tmp.png"))
    out = save_gif("1d-3", frames, durs)
    img = Image.open(os.path.join(OUT, "_1d-5.tmp.png")).convert("RGB")
    os.remove(os.path.join(OUT, "_1d-5.tmp.png"))
    save_png("1d-5", img)
    return out


@figure("1d-4")
def hog_png():
    grid = [[15, 20, 25], [10, 30, 40], [35, 60, 55]]
    left, right, up, down = grid[1][0], grid[1][2], grid[0][1], grid[2][1]
    dx, dy = right - left, down - up
    mag, ang = math.hypot(dx, dy), math.degrees(math.atan2(dy, dx))
    assert (dx, dy, mag, round(ang, 1)) == (30, 40, 50.0, 53.1)
    fig, ax = canvas(44)
    title(ax, "가운데 픽셀의 밝기 변화 구하기", 44)
    for r in range(3):
        for c in range(3):
            v = grid[r][c]
            shade = 0.30 + 0.65 * (v - 10) / 50  # 밝기 값이 클수록 밝은 회색
            fc = (shade, shade, shade)
            ec = RED if (r, c) in ((1, 0), (1, 2)) else PURPLE if (r, c) in ((0, 1), (2, 1)) else FAINT
            box(ax, 6 + 10 * c, 26 - 10 * r, 9, 9, str(v), fc=fc, ec=ec, lw=3 if ec != FAINT else 1.5, size=24,
                color="white" if shade < 0.5 else INK)
    label(ax, 6, 3.5, "숫자 = 픽셀 밝기(직접 만든 예)", size=17, color=MUTED)
    label(ax, 40, 31, "dx = 오른쪽 %s 왼쪽 = 40 %s 10 = %d" % (M, M, dx), size=22, color=RED)
    label(ax, 40, 24, "dy = 아래 %s 위 = 60 %s 20 = %d" % (M, M, dy), size=22, color=PURPLE)
    label(ax, 40, 16, "크기 $\\sqrt{30^2 + 40^2}$ = %d" % mag, size=22, color=INK)
    label(ax, 40, 9, "방향 arctan(40 ÷ 30) ≈ %.1f°" % ang, size=22, color=INK)
    label(ax, 40, 3.5, "[%s1, 0, 1] 필터 = 중앙 차분의 분자" % M, size=19, color=GREEN)
    ox, oy, s = 96, 18, 0.24  # 왼쪽 격자처럼 아래쪽을 dy 의 + 방향으로 그림
    arrow(ax, ox, oy, ox + dx * s, oy, color=RED, lw=3)
    arrow(ax, ox + dx * s, oy, ox + dx * s, oy - dy * s, color=PURPLE, lw=3)
    arrow(ax, ox, oy, ox + dx * s, oy - dy * s, color=INK, lw=3.5)
    return save_png("1d-4", to_image(fig))


# 1e 수치 미분 코드와 자동 미분

def fdiff(f):
    def diff(x):
        h = 1e-6
        return (f(x + h) - f(x - h)) / (2 * h)
    return diff


FD = fdiff(lambda x: 2 * x ** 2 + 2)(3.0)
assert repr(FD) == "12.000000001677336"


@figure("1e-1")
def fdiff_png():
    fig, ax = canvas(36)
    title(ax, "fdiff는 함수를 받아 함수를 돌려줍니다", 36)
    box(ax, 3, 18, 22, 8, "함수 f\n$2x^2 + 2$", fc=GRAY_L, ec=FAINT, size=20)
    arrow(ax, 25.5, 22, 32.5, 22)
    box(ax, 33, 17, 20, 10, "fdiff", fc=PURPLE_L, ec=PURPLE, size=26, family=CODE, color=PURPLE, weight="bold")
    arrow(ax, 53.5, 22, 60.5, 22)
    box(ax, 61, 18, 22, 8, "함수 diff", fc=GREEN_L, ec=GREEN, size=22, color=GREEN)
    label(ax, 3, 13, "함수를 넣으면 함수가 나옵니다", size=19, color=MUTED)
    box(ax, 33, 3, 12, 7, "3.0", fc=GRAY_L, ec=FAINT, size=22, family=CODE)
    arrow(ax, 45.5, 6.5, 52.5, 6.5)
    box(ax, 53, 3, 14, 7, "diff", fc=GREEN_L, ec=GREEN, size=22, family=CODE, color=GREEN)
    arrow(ax, 67.5, 6.5, 72.5, 6.5)
    label(ax, 73, 6.5, repr(FD), size=22, family=CODE, color=INK, weight="bold")
    label(ax, 73, 12, "숫자를 넣어야 숫자가 나옵니다", size=19, color=MUTED)
    return save_png("1e-1", to_image(fig))


HS = [10.0 ** -e for e in range(1, 13)]
ERRS = [abs(((1 + h) ** 3 - (1 - h) ** 3) / (2 * h) - 3) for h in HS]
assert "%.1e" % ERRS[0] == "1.0e-02" and "%.1e" % ERRS[3] == "1.0e-08" and "%.1e" % ERRS[5] == "8.0e-11"
assert "%.1e" % ERRS[11] == "1.0e-04" and min(range(12), key=lambda k: ERRS[k]) == 5


@figure("1e-2")
def h_error_png():
    fig = plt.figure(figsize=(11.2, 5.0), dpi=100)
    ax = fig.add_axes([0.11, 0.16, 0.58, 0.72])
    tidy(ax)
    ax.loglog(HS, ERRS, "o-", color=PURPLE, lw=2.5, ms=9)
    ax.invert_xaxis()
    ax.set_xlabel("h (오른쪽으로 갈수록 작음)")
    ax.set_title("$x^3$ 의 x = 1 에서 중앙 차분 오차", loc="left", fontsize=22)
    ax.plot([HS[5]], [ERRS[5]], "o", color=RED, ms=14, zorder=5)
    ax.set_ylim(1e-12, 1)
    ax.xaxis.set_major_locator(FixedLocator([10.0 ** -e for e in (1, 3, 6, 9, 12)]))
    ax.yaxis.set_major_locator(FixedLocator([10.0 ** -e for e in (0, 3, 6, 9, 12)]))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.yaxis.set_minor_locator(NullLocator())
    tick = FuncFormatter(lambda v, _: "1" if v >= 1 else "1e%s%d" % (M, round(-math.log10(v))))
    ax.xaxis.set_major_formatter(tick)
    ax.yaxis.set_major_formatter(tick)
    rows = [("h", "오차", MUTED), ("0.1", sign("%.1e" % ERRS[0]), INK), ("1e%s4" % M, sign("%.1e" % ERRS[3]), INK),
            ("1e%s6" % M, sign("%.1e" % ERRS[5]), RED), ("1e%s12" % M, sign("%.1e" % ERRS[11]), INK)]
    for k, (a, b, c) in enumerate(rows):
        fig.text(0.73, 0.82 - 0.09 * k, a, fontsize=20, color=c, family=CODE)
        fig.text(0.84, 0.82 - 0.09 * k, b, fontsize=20, color=c, family=CODE)
    fig.text(0.73, 0.30, "1e%s6 근처에서 가장 작고" % M, fontsize=19, color=RED)
    fig.text(0.73, 0.21, "더 줄이면 반올림 오차로", fontsize=19)
    fig.text(0.73, 0.12, "다시 커집니다", fontsize=19)
    return save_png("1e-2", to_image(fig))


@figure("1e-3")
def compare_png():
    fig, ax = canvas(52)
    title(ax, "같은 기울기를 구하는 두 방법 (f(x) = $2x^2 + 2$, x = 3)", 52, size=22)
    box(ax, 3, 30, 51, 15, fc=PURPLE_L, ec=PURPLE)
    label(ax, 6, 41.5, "수치 미분 (fdiff)", size=22, weight="bold", color=PURPLE)
    label(ax, 6, 36.5, "f(3 + h)와 f(3 %s h)를 두 번 계산" % M, size=19, color=MUTED)
    label(ax, 6, 32.5, repr(FD), size=22, family=CODE, color=PURPLE)
    box(ax, 58, 30, 51, 15, fc=BLUE_L, ec=BLUE)
    label(ax, 61, 41.5, "자동 미분 (backward)", size=22, weight="bold", color=BLUE)
    label(ax, 61, 36.5, "계산 기록을 거꾸로 따라가며 미분 규칙", size=19, color=MUTED)
    label(ax, 61, 32.5, "tensor(12.)", size=22, family=CODE, color=BLUE)
    rows = [("방식", "두 점의 값 차이로 어림", "미분 규칙을 그대로 적용"),
            ("오차", "h에 따라 오차가 있음", "식으로 구한 값"),
            ("속도", "파라미터마다 두 번 계산", "순전파 한 번 + 역전파 한 번"),
            ("쓰는 곳", "검증, 디버깅", "학습")]
    for k, (a, b, c) in enumerate(rows):
        y = 23 - 5.4 * k
        label(ax, 4, y, a, size=19, weight="bold", color=MUTED)
        label(ax, 16, y, b, size=19, color=PURPLE)
        label(ax, 61, y, c, size=19, color=BLUE)
    return save_png("1e-3", to_image(fig))


@figure("1e-4")
def sigmoid_png():
    sig = lambda v: 1 / (1 + np.exp(-v))  # noqa: E731
    y2 = float(sig(2))
    assert round(y2, 4) == 0.8808 and round(y2 * (1 - y2), 3) == 0.105 and float(sig(0)) == 0.5
    fig = plt.figure(figsize=(11.2, 5.0), dpi=100)
    ax = fig.add_axes([0.08, 0.15, 0.6, 0.72])
    tidy(ax)
    xs = np.linspace(-6, 6, 300)
    ys = sig(xs)
    grads = np.array([fdiff(sig)(float(v)) for v in xs])  # 캡션대로 fdiff 로 구함
    assert np.max(np.abs(grads - ys * (1 - ys))) < 1e-8 and round(float(fdiff(sig)(2.0)), 3) == 0.105
    ax.plot(xs, ys, color=INK, lw=3, label="g(x)")
    ax.plot(xs, grads, color=ORANGE, lw=3, label="기울기")
    ax.plot([0], [0.25], "o", color=ORANGE, ms=11)
    ax.plot([2, 2], [y2, y2 * (1 - y2)], "o", color=INK, ms=9)
    ax.annotate("x = 0 에서 0.25", (0, 0.25), xytext=(-5.8, 0.36), fontsize=20, color=ORANGE)
    ax.set_ylim(-0.05, 1.05)
    ax.set_xlabel("x")
    ax.set_title("시그모이드와 그 기울기", loc="left", fontsize=22)
    fig.text(0.71, 0.80, "검은 선 g(x): 0 과 1 사이", fontsize=19, color=INK)
    fig.text(0.71, 0.70, "주황 선: 기울기 y(1 %s y)" % M, fontsize=19, color=ORANGE)
    fig.text(0.71, 0.52, "x = 0: y = 0.5", fontsize=20)
    fig.text(0.71, 0.43, "  0.5 × 0.5 = 0.25", fontsize=20, color=ORANGE)
    fig.text(0.71, 0.29, "x = 2: y ≈ %.4f" % y2, fontsize=20)
    fig.text(0.71, 0.20, "  기울기 ≈ %.3f" % (y2 * (1 - y2)), fontsize=20, color=ORANGE)
    return save_png("1e-4", to_image(fig))


# 1f 클래스

@figure("1f-1")
def class_png():
    fig, ax = canvas(44)
    title(ax, "클래스 Point 하나로 만든 인스턴스 둘", 44)
    box(ax, 3, 4, 34, 32, fc=PURPLE_L, ec=PURPLE)
    label(ax, 6, 32, "class Point", size=24, family=CODE, weight="bold", color=PURPLE)
    label(ax, 6, 25.5, "속성", size=20, color=MUTED)
    label(ax, 6, 21, "x, y", size=22, family=CODE)
    label(ax, 6, 14.5, "메서드", size=20, color=MUTED)
    label(ax, 6, 10, "move(dx, dy)", size=21, family=CODE)
    label(ax, 6, 6, "coord()", size=21, family=CODE)
    for k, (name, x, y) in enumerate((("p1", 2, 3), ("p2", -1, -2))):
        oy = 22 - 15 * k
        box(ax, 45, oy, 30, 12, fc="white", ec=INK)
        label(ax, 47, oy + 8.5, "%s = Point(%s, %s)" % (name, sign(x), sign(y)), size=20, family=CODE)
        label(ax, 47, oy + 3.5, "x = %s, y = %s" % (sign(x), sign(y)), size=20, color=MUTED)
        arrow(ax, 37.5, 20, 44.5, oy + 6, color=PURPLE)
    label(ax, 45, 3, "인스턴스마다 자기 속성 값", size=18, color=MUTED)
    gx, gy, s = 92, 20, 3.2
    ax.plot([gx - 4 * s, gx + 4 * s], [gy, gy], color=FAINT, lw=1.5)
    ax.plot([gx, gx], [gy - 4 * s, gy + 4 * s], color=FAINT, lw=1.5)
    for name, x, y in (("p1", 2, 3), ("p2", -1, -2)):
        ax.add_patch(Circle((gx + x * s, gy + y * s), 1.0, color=INK, zorder=5))
        label(ax, gx + x * s + 1.5, gy + y * s, "%s(%s, %s)" % (name, sign(x), sign(y)), size=18)
    return save_png("1f-1", to_image(fig))


@figure("1f-2")
def point_gif():
    states = [((2, 3), "p = Point(2, 3)", "p.x = 2, p.y = 3", 2200),
              ((2, 3), "p.move(1, -1)", "self → p", 2000),
              ((3, 3), "self.x += 1", "p.x: 2 → 3", 2000),
              ((3, 2), "self.y += -1", "p.y: 3 → 2", 2200),
              ((3, 2), "p.coord()", "(3, 2) 를 돌려줌", 2000),
              ((4, 1), "p.move(1, -1)", "다시 옮기면 (4, 1)", 2400)]
    x, y = 2, 3
    x, y = x + 1, y - 1
    assert (x, y) == (3, 2) and (x + 1, y - 1) == (4, 1)
    frames, durs = [], []
    trail = []
    for (px, py), code, note, ms in states:
        fig = plt.figure(figsize=(11.2, 5.0), dpi=100)
        ax = fig.add_axes([0.07, 0.14, 0.42, 0.76])
        tidy(ax)
        ax.set_xlim(-1, 5)
        ax.set_ylim(-1, 4)
        ax.set_xticks(range(-1, 6))
        ax.set_yticks(range(-1, 5))
        ax.set_aspect("equal")
        for t in trail:
            ax.plot(*t, "o", color=FAINT, ms=12)
        ax.plot(px, py, "o", color=INK, ms=16, zorder=5)
        ax.annotate("(%d, %d)" % (px, py), (px, py), xytext=(10, 10), textcoords="offset points", fontsize=21, color=INK)
        fig.text(0.55, 0.80, code.replace("-", M), fontsize=26, family=CODE, weight="bold",
                 bbox={"boxstyle": "round,pad=0.3", "fc": GRAY_L, "ec": GRAY_L})
        fig.text(0.55, 0.60, note.replace("-", M), fontsize=24, color=INK)
        fig.text(0.55, 0.36, "속성", fontsize=20, color=MUTED)
        fig.text(0.55, 0.24, "p.x = %d,  p.y = %d" % (px, py), fontsize=24, family=CODE)
        trail.append((px, py))
        frames.append(to_image(fig))
        durs.append(ms)
    return save_gif("1f-2", frames, durs)


@figure("1f-3")
def override_png():
    fig = plt.figure(figsize=(11.2, 4.6), dpi=100)
    cases = [("Circle1", "draw를 정의하지 않은 자식", True, False), ("Circle2", "draw를 재정의한 자식", False, True),
             ("Circle3", "super().draw() 뒤 원 그리기", True, True)]
    for k, (name, how, dot, circ) in enumerate(cases):
        ax = fig.add_axes([0.04 + 0.33 * k, 0.08, 0.27, 0.62])
        ax.set_xlim(-2, 4)
        ax.set_ylim(-3, 3)
        ax.set_aspect("equal")
        ax.set_xticks([])
        ax.set_yticks([])
        for s in ax.spines.values():
            s.set_color(FAINT)
        if circ:
            ax.add_patch(Circle((1, 0), 2, fc=ORANGE_L, ec=ORANGE, lw=2.5))
        if dot:
            ax.plot(1, 0, "o", color=INK, ms=12, zorder=5)
        fig.text(0.04 + 0.33 * k, 0.88, name, fontsize=24, family=CODE, weight="bold")
        fig.text(0.04 + 0.33 * k, 0.77, how, fontsize=19, color=MUTED)
        res = "점만" if dot and not circ else "원만" if circ and not dot else "점과 원"
        fig.text(0.04 + 0.33 * k + 0.2, 0.88, res, fontsize=22, color=INK)
    return save_png("1f-3", to_image(fig))


@figure("1f-4")
def call_png():
    assert 2 * 3 + 2 == 8
    fig, ax = canvas(36)
    title(ax, "괄호로 부르면 __call__ 이 불립니다", 36)
    row = [("h(3)", GRAY_L, FAINT), ("h.__call__(3)", BLUE_L, BLUE), ("2 × 3 + 2", GRAY_L, FAINT), ("8", HL, FAINT)]
    xs = [3, 25, 61, 90]
    ws = [17, 31, 24, 19]
    for (t, fc, ec), x, w in zip(row, xs, ws):
        box(ax, x, 18, w, 7, t, fc=fc, ec=ec, size=21, family=CODE)
    for x0, x1 in ((20.4, 24.6), (56.4, 60.6), (85.4, 89.6)):
        arrow(ax, x0, 21.5, x1, 21.5)
    row = [("model(x)", GRAY_L, FAINT), ("nn.Module 의 __call__", BLUE_L, BLUE), ("forward(x)", GREEN_L, GREEN), ("출력", HL, FAINT)]
    for (t, fc, ec), x, w in zip(row, xs, ws):
        box(ax, x, 5, w, 7, t, fc=fc, ec=ec, size=18 if len(t) > 12 else 21, family=CODE if t != "출력" else None)
    for x0, x1 in ((20.4, 24.6), (56.4, 60.6), (85.4, 89.6)):
        arrow(ax, x0, 8.5, x1, 8.5)
    label(ax, 25, 1.8, "등록한 훅도 함께 실행", size=17, color=MUTED)
    return save_png("1f-4", to_image(fig))


# 1g 파이썬 기초

@figure("1g-1")
def notebook_png():
    fig, ax = canvas(50)
    box(ax, 3, 43, 106, 5, "", fc=GRAY_L, ec=FAINT)
    label(ax, 5, 45.5, "노트북 (.ipynb)", size=20, weight="bold")
    label(ax, 106, 45.5, "런타임 유형: GPU", size=18, color=MUTED, ha="right")
    cells = [("글 셀", "파이썬 입문", "white", None, None),
             ("코드 셀", "print(1 + 2)", "#f8fafc", "3", None),
             ("코드 셀", "!pip install matplotlib", "#f8fafc", None, "! 줄: 셸 명령"),
             ("코드 셀", "%pwd", "#f8fafc", None, "% 줄: 매직 명령")]
    y = 35
    for kind, text, fc, out, note in cells:
        hh = 9 if out else 6
        box(ax, 16, y - hh + 6, 60, hh, fc=fc, ec=FAINT)
        label(ax, 3, y + 3, kind, size=17, color=MUTED)
        label(ax, 18, y + 3.5 if out else y + 3, text, size=20, family=CODE if kind == "코드 셀" else None,
              weight="bold" if kind == "글 셀" else "normal")
        if out:
            label(ax, 18, y - 1.2, "출력  " + out, size=18, family=CODE, color=MUTED)
        if note:
            label(ax, 78, y + 3, note, size=17, color=INK)
        y -= hh + 2
    assert 1 + 2 == 3
    return save_png("1g-1", to_image(fig))


@figure("1g-2")
def division_png():
    q, r = divmod(13, 5)
    assert (q, r, 13 / 5) == (2, 3, 2.6) and 5 * q + r == 13
    fig, ax = canvas(36)
    title(ax, "13 을 5 개씩 묶기", 36)
    for k in range(13):
        g, j = divmod(k, 5)
        x = 6 + g * 22 + j * 4
        color = BLUE if g < q else ORANGE
        ax.add_patch(Circle((x, 22), 1.4, color=color, zorder=3))
    for g in range(q):
        box(ax, 3 + g * 22, 18, 20, 8, fc="none", ec=BLUE, lw=2)
        label(ax, 13 + g * 22, 14.5, "묶음 %d" % (g + 1), size=18, color=BLUE, ha="center")
    label(ax, 3 + q * 22 + 6, 14.5, "남은 %d개" % r, size=18, color=ORANGE, ha="center")
    label(ax, 72, 26, "13 / 5  = 2.6", size=22, family=CODE)
    label(ax, 72, 20, "13 // 5 = 2   몫", size=22, family=CODE, color=BLUE)
    label(ax, 72, 14, "13 %% 5  = %d   나머지" % r, size=22, family=CODE, color=ORANGE)
    label(ax, 3, 5, "13 = 5 × 2 + 3   (나누는 수 × 몫 + 나머지)", size=21)
    return save_png("1g-2", to_image(fig))


@figure("1g-3")
def slice_png():
    data = [1, 2, 3, 4, 5]
    assert data[1:-1] == [2, 3, 4] and data[:-1] == [1, 2, 3, 4] and data[::-1] == [5, 4, 3, 2, 1]
    fig, ax = canvas(42)
    title(ax, "인덱스와 슬라이스", 42)
    x0, w = 6, 10
    for k, v in enumerate(data):
        inside = 1 <= k <= 3
        box(ax, x0 + w * k, 17, w, 8, str(v), fc=GREEN_L if inside else "white", ec=GREEN if inside else INK, size=24)
        label(ax, x0 + w * k + w / 2, 28, str(k), size=20, color=MUTED, ha="center")
        label(ax, x0 + w * k + w / 2, 13.5, sign(k - 5), size=20, color=MUTED, ha="center")
    label(ax, x0 - 1, 31.5, "인덱스", size=17, color=MUTED)
    ax.plot([x0 + w + 0.5, x0 + w * 4 - 0.5], [10, 10], color=GREEN, lw=3)
    for xx in (x0 + w + 0.5, x0 + w * 4 - 0.5):
        ax.plot([xx, xx], [10, 11.5], color=GREEN, lw=3)
    label(ax, x0, 6, "[1:%s1]: 인덱스 1 부터 %s1 앞까지" % (M, M), size=19, color=GREEN)
    label(ax, 64, 26, "list1[:%s1]   → [1, 2, 3, 4]" % M, size=20, family=CODE)
    label(ax, 64, 20, "list1[1:%s1]  → [2, 3, 4]" % M, size=20, family=CODE, color=GREEN)
    label(ax, 64, 14, "list1[::%s1]  → [5, 4, 3, 2, 1]" % M, size=20, family=CODE)
    label(ax, 64, 9, "[::%s1] 은 정렬이 아니라 뒤집기" % M, size=18, color=MUTED)
    return save_png("1g-3", to_image(fig))


@figure("1g-4")
def tuple_dict_png():
    scores = {"수학": 90, "영어": 85}
    assert list(scores.items()) == [("수학", 90), ("영어", 85)]
    fig, ax = canvas(36)
    title(ax, "튜플, 딕셔너리, items()", 36)
    label(ax, 3, 27, "튜플", size=21, weight="bold")
    cells_row(ax, 3, 15, [1, 2, 3, 4], w=7, h=7, fc=GRAY_L, ec=MUTED)
    label(ax, 3, 10.5, "t[1] = 10 → TypeError", size=17, family=CODE, color=RED)
    label(ax, 3, 6, "원소를 바꿀 수 없는 묶음", size=17, color=MUTED)
    label(ax, 40, 27, "딕셔너리", size=21, weight="bold")
    for k, (key, val) in enumerate(scores.items()):
        y = 18 - 8 * k
        box(ax, 40, y, 12, 6, "'%s'" % key, fc=GRAY_L, ec=INK, size=20)
        arrow(ax, 52.5, y + 3, 57.5, y + 3, color=INK)
        box(ax, 58, y, 9, 6, str(val), fc="white", ec=INK, size=21)
    label(ax, 40, 6, "키 → 값", size=17, color=MUTED)
    label(ax, 75, 27, "scores.items()", size=21, weight="bold", family=CODE)
    for k, (key, val) in enumerate(scores.items()):
        label(ax, 77, 20 - 7 * k, "('%s', %d)" % (key, val), size=21, family=CODE, color=GREEN)
    label(ax, 75, 6, "for k, v in ... 로 나눠 받기", size=17, color=MUTED)
    return save_png("1g-4", to_image(fig))


@figure("1g-5")
def fstring_png():
    a1, a2 = 1 / 7, 123
    rows = [(".4f", f"{a1:.4f}", "a1"), ("04", f"{a2:04}", "a2"), (".04e", f"{a1:.04e}", "a1"), ("#x", f"{a2:#x}", "a2"),
            (".1%", f"{0.9:.1%}", "0.9")]
    assert [r[1] for r in rows] == ["0.1429", "0123", "1.4286e-01", "0x7b", "90.0%"]
    fig, ax = canvas(46)
    title(ax, "f-string 서식 읽기", 46)
    cw = 2.09  # D2Coding 30pt 한 글자 폭(칸)
    parts = [("f'{", INK), ("a1", INK), (":", MUTED), (".4", PURPLE), ("f", PURPLE), ("}'", INK)]
    i = 0
    for text, color in parts:
        for ch in text:
            label(ax, 6 + i * cw, 32.5, ch, size=30, family=CODE, weight="bold", color=color)
            i += 1
    assert "".join(t for t, _ in parts) == "f'{a1:.4f}'"
    for x, text, color in ((6, "a1: 끼워 넣을 값", INK), (32, "콜론: 서식 시작", MUTED), (56, ".4: 소수점 아래 네 자리", PURPLE),
                           (88, "f: 고정소수점", PURPLE)):
        label(ax, x, 26, text, size=18, color=color)
    label(ax, 40, 32.5, "a1 = 1 / 7 = 0.142857…,  a2 = 123", size=20, color=MUTED)
    for k, (spec, out, var) in enumerate(rows):
        y = 20 - 4.2 * k
        label(ax, 6, y, "{%s:%s}" % (var, spec), size=21, family=CODE)
        label(ax, 34, y, "→ %s" % out.replace("-", M), size=21, family=CODE, color=GREEN)
    notes = ["소수 넷째 자리까지 반올림", "0 으로 채운 네 자리", "지수 표기(1.4286 × 10의 %s1제곱)" % M, "0x를 붙인 16진수", "100 을 곱하고 % 붙임"]
    for k, t in enumerate(notes):
        label(ax, 62, 20 - 4.2 * k, t, size=18, color=MUTED)
    return save_png("1g-5", to_image(fig))


# 세 수준으로 다시 보기 블록 그림. 크기·글자·여백은 tools/ai_art/levels.py 를 따름(화면 520×280, 파일 1040×560, 글자 22 이상).
# levels 의 그리기 함수는 setup() 으로 rcParams 를 바꾸므로 같은 크기의 캔버스를 여기서 만들어, 같은 실행에서 그리는 단원 그림이
# 바뀌지 않게 함. 좌표는 논리 px(왼쪽 아래 0, 0). 글자가 캔버스 밖으로 나가거나 서로 겹치는지, 칸 글이 칸을 넘는지 lv_save 가 봄

from tools.ai_art import levels as LV  # noqa: E402

LV_W, LV_H = LV.SIZE
LV_FONT, LV_BIG, LV_PAD = LV.FONT, LV.BIG, LV.PAD
LV_CODE, LV_MATH = LV.CODE_FONT, LV.MATH_FONT
LV_NAME = {7: 1, 15: 2, 20: 3}  # 그림 이름의 수준 번호


def lv_canvas():
    fig = plt.figure(figsize=(LV_W * 2 / 100, LV_H * 2 / 100), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, LV_W)
    ax.set_ylim(0, LV_H)
    ax.axis("off")
    return fig, ax


def lv_text(ax, x, y, text, size=LV_FONT, color=INK, ha="center", va="center", family=None, weight="normal"):
    kw = {"family": family} if family else {}
    return ax.text(x, y, text, ha=ha, va=va, fontsize=size, color=color, weight=weight, zorder=4, **kw)


def lv_cell(ax, x, y, w, h, text="", fc="white", ec=FAINT, color=INK, size=LV_FONT, lw=2.0, ls="-", family=None,
            weight="normal"):
    """둥근 칸 하나와 가운데 글. 글이 칸 안에 드는지는 lv_save 가 봄."""
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=6", fc=fc, ec=ec, lw=lw, ls=ls, zorder=2))
    if text == "":
        return None
    t = lv_text(ax, x + w / 2, y + h / 2, str(text), size=size, color=color, family=family, weight=weight)
    t.lv_box = (x, y, w, h)
    return t


def lv_arrow(ax, x1, y1, x2, y2, color=INK, lw=2.5):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=20, color=color, lw=lw, zorder=3))


def lv_width(fig, text, size=LV_FONT, family=None):
    kw = {"family": family} if family else {}
    piece = fig.text(0, 0, text, fontsize=size, **kw)
    width = piece.get_window_extent(fig.canvas.get_renderer()).width / 2.0
    piece.remove()
    return width


def lv_table(fig, ax, top, header, rows, row_h=46, tone=None, fill=None, family=None, size=LV_FONT):
    """표. header 는 열 머리(첫 칸은 행 머리 열의 머리), rows 의 첫 칸은 행 머리. tone(r, c)·fill(r, c) 는 값 칸(c 는 1부터)의
    글 색과 바탕. 칸 폭은 그 열에서 가장 긴 글 + 24. 가로 가운데, top 에서 아래로 그림."""
    table = [header] + rows
    widths = [max(max(lv_width(fig, str(row[c]), size, family) for row in table) + 24, 64) for c in range(len(header))]
    total = sum(widths)
    assert total <= LV_W - 2 * LV_PAD, (header, total)
    assert top - len(table) * row_h >= LV_PAD - 6, (header, top - len(table) * row_h)
    left = (LV_W - total) / 2.0
    for r, row in enumerate(table):
        x = left
        for c, text in enumerate(row):
            head = r == 0 or c == 0
            fc = GRAY_L if head else (fill(r - 1, c) if fill else "white")
            color = MUTED if head else (tone(r - 1, c) if tone else INK)
            lv_cell(ax, x, top - (r + 1) * row_h, widths[c], row_h, text, fc=fc, ec=FAINT, color=color, size=size, lw=1.5,
                    family=family)
            x += widths[c]
    return left, total


def lv_save(name, fig):
    """글자 잘림·겹침과 칸 넘침을 본 뒤 PNG 로 씀. 파일 1040×560."""
    from matplotlib.text import Text
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    width, height = fig.canvas.get_width_height()
    boxes = []
    for t in fig.findobj(Text):
        if not t.get_visible() or not t.get_text().strip():
            continue
        b = t.get_window_extent(renderer)
        assert b.x0 >= 4 and b.y0 >= 4 and b.x1 <= width - 4 and b.y1 <= height - 4, (name, "잘림", t.get_text())
        cell = getattr(t, "lv_box", None)
        if cell:
            x, y, w, h = cell
            (cx0, cy0), (cx1, cy1) = t.axes.transData.transform([(x, y), (x + w, y + h)])
            assert b.x0 >= cx0 + 3 and b.x1 <= cx1 - 3 and b.y0 >= cy0 + 1 and b.y1 <= cy1 - 1, (name, "칸 넘침", t.get_text())
        boxes.append((t.get_text(), b))
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            a, b = boxes[i][1], boxes[j][1]
            if a.x0 < b.x1 - 1 and b.x0 < a.x1 - 1 and a.y0 < b.y1 - 1 and b.y0 < a.y1 - 1:
                raise AssertionError((name, "겹침", boxes[i][0], boxes[j][0]))
    buf = np.asarray(fig.canvas.buffer_rgba())
    img = Image.fromarray(buf[..., :3].copy())
    plt.close(fig)
    assert img.size == (LV_W * 2, LV_H * 2), (name, img.size)
    return save_png(name, img)


# 1b/4 블록 backward 와 step. 1b 단원 색: 초록은 w, 주황은 기울기, 빨강은 손실, 노랑은 그 줄이 바꾼 칸

def lv_backward_step(level):
    w0, _, loss0, grad0, w1 = R1A[0]
    assert (dec(w0), dec(grad0), dec(w1), dec(loss0)) == ("2", M + "4", "2.4", "1")
    assert w0 - LR1A * grad0 == w1
    assert (dec(R1A[2][0]), dec(R1A[2][3])) == ("2.48", M + "0.16")  # 7살 물음의 셋째 바퀴
    fig, ax = lv_canvas()
    if level == 7:
        groups = [("처음", dec(w0), "빈 칸", None), ("넷째 줄 뒤", dec(w0), dec(grad0), "grad"),
                  ("다섯째 줄 뒤", dec(w1), dec(grad0), "w")]
        gw = 132
        gap = (LV_W - 2 * LV_PAD - 3 * gw) / 2.0
        for i, (head, wv, gv, lit) in enumerate(groups):
            left = LV_PAD + i * (gw + gap)
            lv_text(ax, left + gw / 2, 238, head)
            lv_cell(ax, left + 16, 140, 100, 62, wv, fc=HL if lit == "w" else GREEN_L, ec=GREEN, lw=3.5 if lit == "w" else 2.5,
                    size=LV_BIG, weight="bold" if lit == "w" else "normal")
            empty = gv == "빈 칸"
            lv_cell(ax, left + 16, 56, 100, 62, gv, fc=HL if lit == "grad" else ("white" if empty else ORANGE_L), ec=ORANGE,
                    lw=3.5 if lit == "grad" else 2.5, size=LV_FONT if empty else LV_BIG, color=MUTED if empty else INK,
                    weight="bold" if lit == "grad" else "normal")
            if i < 2:
                lv_arrow(ax, left + gw + 4, 129, left + gw + gap - 4, 129)
    elif level == 15:
        lv_text(ax, LV_W / 2, 250, "새 w = 2 %s 0.1 × (%s4) = 2.4" % (M, M), family=LV_MATH)
        rows = [["다섯 줄 모두 · w"] + [dec(r[0]) for r in R1A],
                ["다섯 줄 모두 · 손실"] + [dec(r[2]) for r in R1A],
                ["넷째 줄까지 · w"] + [dec(w0)] * 3]  # 다섯째 줄을 빼면 w 는 바뀌지 않고 손실은 바퀴마다 1(15살 물음)
        assert rows[0][1:] == ["2", "2.4", "2.48"] and rows[1][1:] == ["1", "0.04", "0.0016"]
        assert (X1A * w0 - T1A) ** 2 == 1
        lv_table(fig, ax, 222, ["", "1바퀴", "2바퀴", "3바퀴"], rows, row_h=46, tone=lambda r, c: RED if r == 1 else GREEN)
    else:
        lv_text(ax, LV_W / 2, 250, "한 바퀴 안에서 zero_grad() 를 두는 자리", family=LV_CODE)
        rows = [["맨 앞", dec(grad0), dec(w1)], ["step() 뒤", dec(grad0), dec(w1)], ["backward()와 step() 사이", "None", dec(w0)]]
        lv_table(fig, ax, 222, ["zero_grad() 자리", "step() 때 w.grad", "바퀴 뒤 w"], rows, row_h=46, family=LV_CODE,
                 tone=lambda r, c: MUTED if rows[r][c] == "None" else (ORANGE if c == 1 else GREEN))
    return lv_save("1b-4%d" % LV_NAME[level], fig)


@figure("1b-41")
def lv_1b41():
    return lv_backward_step(7)


@figure("1b-42")
def lv_1b42():
    return lv_backward_step(15)


@figure("1b-43")
def lv_1b43():
    return lv_backward_step(20)


# 1c/3 블록 참조. 1c 단원 색: 보라는 x 와 같은 배열을 가리키는 이름 y 와 y 로 읽은 값, 노랑은 바뀐 칸. 처음 만든 이름 x 는 검정

def lv_reference(level):
    x = np.array([5, 7, 9])
    y = x
    before = x.tolist()
    x[0] = 100
    assert y is x and y.tolist() == [100, 7, 9] and before == [5, 7, 9]
    assert sum(before) == 21 and sum(y.tolist()) == 116
    fig, ax = lv_canvas()
    if level == 7:
        z = np.array([5, 7, 9])
        z2 = z
        z2[1] = 0
        assert z.tolist()[1] == 0  # 7살 물음
        pw = 228
        gap = LV_W - 2 * LV_PAD - 2 * pw
        for i, (head, vals) in enumerate((("바꾸기 전", before), ("바꾼 뒤", y.tolist()))):
            x0 = LV_PAD + i * (pw + gap)
            ax.add_patch(FancyBboxPatch((x0, 24), pw, 196, boxstyle="round,pad=0,rounding_size=8", fc=GRAY_L, ec=FAINT, lw=1.5,
                                        zorder=1))
            lv_text(ax, x0 + pw / 2, 244, head)
            lv_cell(ax, x0 + 12, 150, 70, 44, "이름표", fc="white", ec=INK, lw=2.5)
            lv_cell(ax, x0 + 12, 62, 70, 44, "이름표", fc="white", ec=PURPLE, color=PURPLE, lw=2.5)
            for k, v in enumerate(vals):
                lv_cell(ax, x0 + 104 + 38 * k, 103, 38, 54, str(v), fc=HL if (i == 1 and k == 0) else "white", ec=INK, lw=2.0,
                        size=24)
            lv_arrow(ax, x0 + 84, 168, x0 + 102, 144, color=INK)
            lv_arrow(ax, x0 + 84, 88, x0 + 102, 116, color=PURPLE)
    elif level == 15:
        z = np.array([5, 7, 9])
        z2 = z
        z3 = z2
        z3[1] = 0
        assert int(z.sum()) == 14  # 15살 물음
        lv_text(ax, LV_W / 2, 250, "y의 합 = 100 + 7 + 9 = 116", family=LV_MATH)
        rows = [["x에 5, 7, 9 를 담음", "1", "1", "없음"], ["y = x", "1", "2", str(sum(before))],
                ["x로 첫 칸을 100 으로", "1", "2", str(sum(y.tolist()))]]
        lv_table(fig, ax, 222, ["실행한 줄", "배열 수", "이름 수", "y로 구한 합"], rows, row_h=48,
                 tone=lambda r, c: (MUTED if rows[r][c] == "없음" else PURPLE) if c == 3 else INK,
                 fill=lambda r, c: HL if (r, c) == (2, 3) else "white")
    else:
        x = np.array([5, 7, 9])
        y = x
        rows = [["y = x", str(y is x), " ".join(map(str, x)), " ".join(map(str, y))]]
        y += 1
        rows.append(["y += 1", str(y is x), " ".join(map(str, x)), " ".join(map(str, y))])
        y = y + 1
        rows.append(["y = y + 1", str(y is x), " ".join(map(str, x)), " ".join(map(str, y))])
        assert rows == [["y = x", "True", "5 7 9", "5 7 9"], ["y += 1", "True", "6 8 10", "6 8 10"],
                        ["y = y + 1", "False", "6 8 10", "7 9 11"]]
        x2 = np.array([5, 7, 9])
        y2 = x2
        y2 *= 2
        assert x2[0] == 10  # 20살 물음
        lv_text(ax, LV_W / 2, 250, "x = np.array([5, 7, 9])", family=LV_CODE)
        changed = {(1, 2), (1, 3), (2, 3)}
        lv_table(fig, ax, 222, ["실행한 줄", "y is x", "x", "y"], rows, row_h=48, family=LV_CODE,
                 tone=lambda r, c: PURPLE if (c == 3 and r < 2) else INK, fill=lambda r, c: HL if (r, c) in changed else "white")
    return lv_save("1c-3%d" % LV_NAME[level], fig)


@figure("1c-31")
def lv_1c31():
    return lv_reference(7)


@figure("1c-32")
def lv_1c32():
    return lv_reference(15)


@figure("1c-33")
def lv_1c33():
    return lv_reference(20)


# 1d/3 블록 미분값. 1d 단원 색: 파랑은 순전파(넣는 수에서 나오는 수로), 주황은 기울기와 접선, 노랑은 출력

def lv_loss(w):
    """1a 단원의 손실 (2w − 5)^2."""
    return (X1A * w - T1A) ** 2


def lv_derivative(level):
    a, b = Fraction(3), Fraction(3001, 1000)
    assert f2x(a) == 20 and f2x(b) == Fraction(20012002, 1000000)
    assert round(float((f2x(b) - f2x(a)) / (b - a)), 3) == 12.002
    assert round(float((f2x(Fraction(2001, 1000)) - f2x(2)) / Fraction(1, 1000)), 3) == 8.002  # 7살 물음 약 8
    assert lv_loss(2) == 1 and lv_loss(Fraction(2001, 1000)) == Fraction(996004, 1000000)
    fig, ax = lv_canvas()
    if level == 7:
        assert dec(f2x(b), 3) == "20.012"
        lv_text(ax, LV_PAD, 196, "넣는 수", ha="left")
        lv_text(ax, LV_PAD, 84, "나오는 수", ha="left")
        lv_cell(ax, 128, 170, 74, 52, "3", ec=INK, size=LV_BIG)
        lv_cell(ax, 250, 170, 100, 52, dec(b), ec=INK, size=LV_BIG)
        lv_cell(ax, 128, 58, 74, 52, "20", fc=HL, ec=INK, size=LV_BIG)
        lv_cell(ax, 250, 58, 100, 52, dec(f2x(b), 3), fc=HL, ec=INK, size=LV_BIG)
        lv_arrow(ax, 206, 196, 246, 196)
        lv_arrow(ax, 206, 84, 246, 84)
        lv_arrow(ax, 165, 166, 165, 114, color=BLUE)
        lv_arrow(ax, 300, 166, 300, 114, color=BLUE)
        lv_text(ax, 362, 196, "0.001 커짐", ha="left")
        lv_text(ax, 362, 84, "0.012 커짐", ha="left")
        lv_arrow(ax, 368, 180, 368, 100, color=ORANGE)
        lv_text(ax, 380, 140, "12배쯤", ha="left", color=ORANGE, weight="bold")
    elif level == 15:
        assert lv_loss(Fraction(21, 10)) == Fraction(64, 100) and 1 + (-4) * Fraction(1, 10) == Fraction(6, 10)
        assert 1 - lv_loss(Fraction(21, 10)) == Fraction(36, 100)
        assert (-4) * Fraction(5, 100) == Fraction(-2, 10) and 1 - lv_loss(Fraction(205, 100)) == Fraction(19, 100)  # 15살 물음
        lv_text(ax, LV_W / 2, 256, "손실이 바뀌는 양 ≈ %s4 × 0.1 = %s0.4" % (M, M), family=LV_MATH)
        g = fig.add_axes([0.2, 0.2, 0.72, 0.6])
        ws = np.linspace(1.9, 2.25, 120)
        g.plot(ws, (2 * ws - 5) ** 2, color=INK, lw=3)
        tw = np.array([1.93, 2.2])
        g.plot(tw, 1 - 4 * (tw - 2), color=ORANGE, lw=3)
        g.plot([2], [1], "o", ms=11, color=INK, zorder=5)
        g.plot([2.1], [0.64], "o", ms=11, color=INK, zorder=5)
        g.plot([2.1], [0.6], "o", ms=11, color=ORANGE, zorder=5)
        g.annotate("w = 2, 손실 1", (2, 1), xytext=(14, 8), textcoords="offset points", ha="left", va="bottom", fontsize=LV_FONT,
                   color=INK)
        g.annotate("실제 0.64", (2.1, 0.64), xytext=(14, 4), textcoords="offset points", ha="left", va="bottom",
                   fontsize=LV_FONT, color=INK)
        g.annotate("어림 0.6", (2.1, 0.6), xytext=(-14, -6), textcoords="offset points", ha="right", va="top",
                   fontsize=LV_FONT, color=ORANGE)
        g.set_xlim(1.88, 2.27)
        g.set_ylim(0, 1.6)
        g.xaxis.set_major_locator(FixedLocator([1.9, 2.0, 2.1, 2.2]))
        g.yaxis.set_major_locator(FixedLocator([0, 0.5, 1.0, 1.5]))
        g.xaxis.set_major_formatter(FuncFormatter(lambda v, _: dec(v, 2)))
        g.yaxis.set_major_formatter(FuncFormatter(lambda v, _: dec(v, 2)))
        g.tick_params(labelsize=LV_FONT, colors=MUTED)
        g.set_xlabel("w", fontsize=LV_FONT, color=INK, labelpad=2)
        g.set_ylabel("손실", fontsize=LV_FONT, color=INK, labelpad=8)
        tidy(g)
    else:
        rows = []
        for h in (Fraction(1), Fraction(1, 10), Fraction(1, 100), Fraction(1, 1000)):
            ratio = (lv_loss(2 + h) - lv_loss(2)) / h
            assert ratio == 4 * h - 4
            rows.append([dec(h), dec(ratio)])
        assert [r[1] for r in rows] == ["0", M + "3.6", M + "3.96", M + "3.996"]
        assert f2x(4) - f2x(3) == 14  # 20살 물음
        rows.append(["0 에 다가감", M + "4 에 다가감"])
        lv_text(ax, LV_W / 2, 252, "(L(2 + h) - L(2)) / h", family=LV_CODE)
        lv_table(fig, ax, 232, ["h", "비율"], rows, row_h=34, family=LV_CODE, tone=lambda r, c: ORANGE if r == 4 else INK)
    return lv_save("1d-3%d" % LV_NAME[level], fig)


@figure("1d-31")
def lv_1d31():
    return lv_derivative(7)


@figure("1d-32")
def lv_1d32():
    return lv_derivative(15)


@figure("1d-33")
def lv_1d33():
    return lv_derivative(20)


# 1f/3 블록 __init__과 self. 1f 단원 색: 검은 점은 지금 자리, 노랑은 결과로 바뀐 값, 빨강은 오류(이 블록에서 더함)

class LvPoint:
    def __init__(self, x, y):
        self.x = x
        self.y = y

    def move(self, dx, dy):
        self.x += dx
        self.y += dy

    def coord(self):
        return (self.x, self.y)


class LvBad:
    """착각 칸의 __init__. self.x 대신 지역 이름 x 에 대입함."""

    def __init__(self, x, y):
        x = x  # noqa: F841
        self.y = y

    def move(self, dx, dy):
        self.x += dx
        self.y += dy


def lv_self(level):
    p, q = LvPoint(2, 3), LvPoint(2, 3)
    p.move(1, -1)
    assert p.coord() == (3, 2) and q.coord() == (2, 3)
    fig, ax = lv_canvas()
    if level == 7:
        q.move(1, -1)
        assert p.coord() == (3, 2)  # 7살 물음: 둘째 점을 옮긴 뒤 첫째 점의 가로 3
        g = fig.add_axes([0.3, 0.17, 0.42, 0.78])
        g.set_xlim(-0.4, 4.6)
        g.set_ylim(-0.4, 4.6)
        g.xaxis.set_major_locator(FixedLocator(range(5)))
        g.yaxis.set_major_locator(FixedLocator(range(5)))
        g.tick_params(labelsize=LV_FONT, colors=MUTED)
        g.set_xlabel("가로", fontsize=LV_FONT, color=INK, labelpad=2)
        g.set_ylabel("세로", fontsize=LV_FONT, color=INK, labelpad=6)
        tidy(g)
        g.add_patch(FancyArrowPatch((2, 3), (3, 2), arrowstyle="-|>", mutation_scale=20, color=INK, lw=2.5, shrinkA=9, shrinkB=9,
                                    zorder=4))
        g.plot([2, 3], [3, 2], "o", ms=13, color=INK, zorder=5)
        g.annotate("둘째 점", (2, 3), xytext=(-12, 8), textcoords="offset points", ha="right", va="bottom", fontsize=LV_FONT,
                   color=INK)
        g.annotate("첫째 점", (3, 2), xytext=(12, -4), textcoords="offset points", ha="left", va="top", fontsize=LV_FONT,
                   color=INK)
    elif level == 15:
        p.move(1, -1)
        q.move(-2, 4)
        assert q.y == 7  # 15살 물음
        lv_text(ax, LV_W / 2, 250, "p의 x = 2 + 1 = 3, p의 y = 3 + (%s1) = 2" % M, family=LV_MATH)
        rows = [["p", "2, 3", "3, 2"], ["q", "2, 3", "2, 3"]]
        lv_table(fig, ax, 206, ["", "만든 뒤 x, y", "p로 move를 부른 뒤 x, y"], rows, row_h=54,
                 fill=lambda r, c: HL if (r, c) == (0, 2) else "white")
    else:
        q3 = LvPoint(2, 3)
        LvPoint.move(q3, 0, 5)
        assert q3.coord() == (2, 8)  # 20살 물음
        bad = LvBad(2, 3)
        assert not hasattr(bad, "x") and bad.y == 3
        try:
            bad.move(1, -1)
            raise AssertionError("AttributeError 가 나야 함")
        except AttributeError as error:
            assert str(error) == "'LvBad' object has no attribute 'x'"
        lv_text(ax, LV_W / 2, 250, "__init__ 첫 줄에 따른 결과", family=LV_CODE)
        rows = [["Point(2, 3) 뒤 속성", "x 2, y 3", "y 3"], ["move(1, -1)", "(3, 2)", "AttributeError"]]
        lv_table(fig, ax, 214, ["", "self.x = x", "x = x"], rows, row_h=56, family=LV_CODE,
                 tone=lambda r, c: RED if rows[r][c] == "AttributeError" else INK)
    return lv_save("1f-3%d" % LV_NAME[level], fig)


@figure("1f-31")
def lv_1f31():
    return lv_self(7)


@figure("1f-32")
def lv_1f32():
    return lv_self(15)


@figure("1f-33")
def lv_1f33():
    return lv_self(20)


def main(argv):
    os.makedirs(OUT, exist_ok=True)
    names = argv or sorted(FIGS)
    for name in names:
        path, size = FIGS[name]()
        with Image.open(path) as img:
            w, h = img.size
            n = getattr(img, "n_frames", 1)
        print("%-5s %4dx%-3d %2d장 %6.1fKB" % (name, w, h, n, size / KB))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
