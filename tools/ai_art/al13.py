"""응용 13차시의 상자 매칭, 결과 선택, 훈련 분할의 가중치를 그림."""
from tools.ai_art import figure
from tools.ai_art.al10 import (
    BLUE_D, BLUE_L, INK, PANEL, PURPLE_D, PURPLE_L, RED_D, RULE, SIZE, WHITE,
    box, center, left, sheet,
)
from tools.ai_art.al11 import outline


def matches(stage):
    s = sheet("어떤 기본 상자로 위치를 학습할까?")
    left(s, 64, 123, "실선  정답 상자", 32, INK, True)
    left(s, 390, 123, "점선  기본 상자", 32, BLUE_D, True)
    for i, (letter, iou) in enumerate(zip("ABC", (0.72, 0.55, 0.18))):
        x = 54 + i * 314
        box(s, (x, 173, x + 296, 444), PANEL, RULE)
        center(s, x + 148, 209, f"후보 {letter}", 34, INK, True)
        width = 116
        shift = width * (1 - iou) / (1 + iou)
        # 높이와 너비가 같은 두 사각형을 수평 이동해 표시한 IoU를 재현함.
        origin = x + (296 - width - shift) / 2
        outline(s, (origin, 254, origin + width, 320), INK, width=5)
        outline(s, (origin + shift, 254, origin + shift + width, 320),
                BLUE_D, dash=(11, 6), width=5)
        center(s, x + 148, 360, f"IoU  {iou:.2f}", 35, INK, True, True)
        if stage != 1:
            status = ("양성 · 최고", "양성", "배경")[i]
            if stage == 3:
                status = ("위치 손실 대상", "위치 손실 대상", "위치 손실 제외")[i]
            center(s, x + 148, 413, status, 34, PURPLE_D if i < 2 else INK, True)
    lines = ("위치 손실은 양성 상자에서만 계산합니다.", "두 상자가 겹친 넓이를 비교하세요.",
             "최고 IoU 상자를 고른 뒤 기준 0.50을 적용합니다.", "배경 후보는 위치 손실에서 뺍니다.")
    center(s, 520, 504, lines[stage], 34, INK, True)
    return s.image()


def filtered(stage):
    s = sheet("점수가 0.60을 넘어야 남습니다")
    x0, width = 277, 465
    threshold = x0 + 0.6 * width
    left(s, 57, 133, "인덱스 · 후보", 32, INK, True)
    for value in (0, 0.6, 1):
        center(s, x0 + value * width, 133, f"{value:g}", 31, INK, True, True)
    for i, score in enumerate((0.35, 0.60, 0.82)):
        y = 208 + i * 91
        left(s, 71, y, f"[{i}]   {'ABC'[i]}", 37, INK, True, True)
        s.plate((x0, y - 17, x0 + width, y + 17), PANEL, RULE, 5, 2)
        color = (BLUE_D, RED_D, PURPLE_D)[i]
        s.plate((x0, y - 16, x0 + score * width, y + 16), color, color, 4, 1)
        center(s, x0 + score * width / 2, y, f"{score:.2f}", 26, WHITE, True, True)
        if stage != 1:
            label = ("제외", "같음 · 제외", "남김")[i]
            if stage == 3:
                label = ("—", "—", "인덱스 2")[i]
            left(s, 784, y, label, 32, color, True)
    if stage != 1:
        s.path([(threshold, 158), (threshold, 427)], INK, 3, dash=(8, 6))
    foot = ("같은 인덱스의 상자 · 라벨 · 점수를 꺼냅니다.", "각 막대의 끝은 후보 하나의 점수입니다.",
            "기준선에 닿기만 한 후보는 제외합니다.", "boxes[2]와 labels[2]를 함께 읽습니다.")
    center(s, 520, 502, foot[stage], 34, INK, True)
    return s.image()


def weights(stage):
    s = sheet("가중치는 훈련 자료에서 구합니다")
    for x, name, a, b, fill, line in (
            (58, "훈련", 2, 6, BLUE_L, BLUE_D), (540, "검증", 2, 2, PANEL, INK)):
        box(s, (x, 123, x + 441, 300), fill, RULE)
        left(s, x + 25, 163, name, 37, line, True)
        for y, label, n in ((213, "A", a), (261, "B", b)):
            left(s, x + 26, y, label, 32, INK, True, True)
            for offset in range(n):
                xx = x + 83 + 39 * offset
                s.plate((xx, y - 13, xx + 25, y + 13), line, line, 3, 1)
            left(s, x + 347, y, f"{n}개", 32, INK)
    if stage in (0, 3):
        for y, label, expr, fraction in ((361, "A", "8 ÷ (2 × 2) = 2", 1),
                                         (432, "B", "8 ÷ (2 × 6) = 2/3", 1 / 3)):
            left(s, 80, y, label, 36, PURPLE_D, True, True)
            left(s, 159, y, expr, 33, INK, True)
            s.plate((600, y - 13, 600 + 333 * fraction, y + 13), PURPLE_D, PURPLE_D, 4, 1)
        caption = "A 한 건의 손실에 B의 3배 가중치를 줍니다." if stage == 0 else "두 막대의 길이는 한 건당 가중치에 비례합니다."
        center(s, 520, 511, caption, 34, INK, True)
    else:
        center(s, 520, 386, "훈련 8개 ÷ (클래스 2종 × 해당 클래스 개수)" if stage == 2
               else "훈련 묶음에서 A와 B를 따로 셉니다.", 36, INK, True)
        center(s, 520, 489, "검증 자료는 가중치를 계산할 때 제외합니다.", 32, BLUE_D)
    return s.image()


@figure("a13b-1", *SIZE)
def matching():
    return matches(0)


@figure("a13b-21", *SIZE)
def overlap():
    return matches(1)


@figure("a13b-22", *SIZE)
def positives():
    return matches(2)


@figure("a13b-23", *SIZE)
def locations():
    return matches(3)


@figure("a13c-1", *SIZE)
def result_rows():
    return filtered(0)


@figure("a13c-21", *SIZE)
def scores():
    return filtered(1)


@figure("a13c-22", *SIZE)
def boundary():
    return filtered(2)


@figure("a13c-23", *SIZE)
def keep_index():
    return filtered(3)


@figure("a13e-1", *SIZE)
def train_weights():
    return weights(0)


@figure("a13e-21", *SIZE)
def split():
    return weights(1)


@figure("a13e-22", *SIZE)
def count_training():
    return weights(2)


@figure("a13e-23", *SIZE)
def compare_weights():
    return weights(3)
