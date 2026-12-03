"""ViT에 사진을 넣을 때 패치와 배치, 분류 점수를 읽는 과정을 그림."""
from tools.ai_art import figure
from tools.ai_art.al10 import (
    BLUE_D, BLUE_L, INK, PANEL, PURPLE_D, PURPLE_L, RULE, SIZE, WHITE,
    arrow, box, center, left, sheet,
)


def patch_grid(s, x, y, pixel, first_row=False):
    # 같은 잎과 같은 크기의 사진에 분할선만 바꿔 그렸음.
    w, h = 288, 192
    s.plate((x, y, x + w, y + h), "#f8fafc", RULE, 2, 2)
    leaf = [(45, 158), (61, 94), (130, 45), (235, 30), (221, 97), (151, 148), (78, 162)]
    s.poly([(x + a, y + b) for a, b in leaf], "#d1fae5")
    s.path([(x + 40, y + 170), (x + 135, y + 105), (x + 220, y + 45)], "#047857", 4)
    cell = 6 * pixel
    for dx in range(cell, w, cell):
        s.path([(x + dx, y), (x + dx, y + h)], INK, 3)
    for dy in range(cell, h, cell):
        s.path([(x, y + dy), (x + w, y + dy)], INK, 3)
    if first_row:
        for i in range(w // cell):
            cx, cy = x + (i + 0.5) * cell, y + cell / 2
            s.plate((cx - 20, cy - 21, cx + 20, cy + 21), BLUE_D, BLUE_D, 7, 1)
            center(s, cx, cy, str(i + 1), 29, WHITE, True)


def patches(stage):
    titles = ('한 사진에서 패치가 몇 개 나올까요?', '맨 위 줄의 패치부터 셉니다',
              '한 줄의 칸 수에 줄 수를 곱합니다', '같은 사진에 더 작은 패치를 씁니다')
    s = sheet(titles[stage])
    center(s, 245, 142, '너비 48 × 높이 32픽셀', 32, INK, True)
    patch_grid(s, 101, 188, 16, stage == 1)
    center(s, 245, 426, '패치 한 변 16픽셀', 31, BLUE_D, True)
    arrow(s, (441, 282), (528, 282))
    if stage == 3:
        patch_grid(s, 618, 188, 8)
        center(s, 762, 426, '패치 한 변 8픽셀', 31, PURPLE_D, True)
    else:
        center(s, 760, 218, '48 ÷ 16 = 3칸', 39, BLUE_D, True)
        if stage != 1:
            center(s, 760, 303, '32 ÷ 16 = 2줄', 39, INK, True)
            center(s, 760, 402, '3칸 × 2줄 = 6개', 40, PURPLE_D, True)
    foot = ('패치끼리 겹치지 않게 사진을 나눕니다.', '두 번째 줄도 같은 크기의 칸으로 나눕니다.',
            '사진을 나눈 칸만 셉니다.', '사진의 너비와 높이는 양쪽 모두 같습니다.')
    center(s, 520, 506, foot[stage], 32, INK)
    return s.image()


def batch(stage):
    s = sheet(('사진 두 장을 한 배치로 묶습니다', '사진 한 장에는 색 채널이 세 개 있습니다',
               '네 숫자는 각각 무엇을 셀까요?', '사진 한 장을 꺼내는 두 가지 방법')[stage])
    if stage == 3:
        center(s, 520, 145, '입력 x의 모양   (2, 3, 224, 224)', 37, BLUE_D, True)
        for y, code, result in ((236, 'x[0]', '채널 · 높이 · 너비'), (356, 'x[0:1]', '배치 · 채널 · 높이 · 너비')):
            box(s, (67, y - 43, 385, y + 43), BLUE_L)
            center(s, 226, y, code, 42, BLUE_D, True, True)
            arrow(s, (410, y), (477, y))
            left(s, 515, y, result, 37, INK, True)
        center(s, 520, 503, '슬라이스로 꺼내면 맨 앞 배치 축이 남습니다.', 34, INK)
        return s.image()
    for i, x in enumerate((74, 568)):
        box(s, (x, 132, x + 400, 312), PANEL)
        center(s, x + 200, 177, '사진 ' + ('A', 'B')[i], 36, INK, True)
        for j, (name, color) in enumerate((('R', '#b91c1c'), ('G', '#047857'), ('B', BLUE_D))):
            xx = x + 59 + j * 99
            s.plate((xx, 219, xx + 82, 284), color, color, 8, 2)
            center(s, xx + 41, 252, name, 35, WHITE, True, True)
    if stage == 1:
        center(s, 520, 423, 'R은 빨강, G는 초록, B는 파랑입니다.', 38, INK, True)
    else:
        for j, (label, value) in enumerate(zip(('사진 수', '채널 수', '높이', '너비'), ('2', '3', '224', '224'))):
            cx = 165 + 237 * j
            center(s, cx, 395, value, 48, BLUE_D if j == 0 else INK, True, True)
            center(s, cx, 461, label, 34, INK, True)
    return s.image()


def class_scores(stage):
    s = sheet(('사진마다 가장 높은 점수의 열을 찾습니다', '한 줄에 사진 한 장의 점수를 적습니다',
               '같은 줄 안에서 점수를 비교합니다', '선택한 열 번호를 이름표에서 찾습니다')[stage])
    label_x, columns = 133, (330, 535, 740)
    for i, x in enumerate(columns):
        center(s, x, 150, f'열 {i}', 34, INK, True)
    for row, values in enumerate(((1, 4, 2), (3, 0, 1))):
        y = 238 + row * 112
        center(s, label_x, y, ('사진 A', '사진 B')[row], 34, INK, True)
        for col, value in enumerate(values):
            selected = stage != 1 and value == max(values)
            color = PURPLE_D if selected else RULE
            s.plate((columns[col] - 79, y - 40, columns[col] + 79, y + 40),
                    PURPLE_L if selected else PANEL, color, 10, 5 if selected else 2)
            center(s, columns[col], y, str(value), 42, PURPLE_D if selected else INK, True, True)
        if stage in (0, 3):
            left(s, 861, y, ('→ 나', '→ 가')[row], 34, PURPLE_D, True)
    if stage in (0, 3):
        center(s, 520, 493, '이름표      0 = 가       1 = 나       2 = 다', 35, INK, True)
    else:
        center(s, 520, 493, ('', '열 순서는 두 사진에서 같습니다.', '굵은 테두리가 그 줄에서 가장 큰 값입니다.')[stage], 34, INK)
    return s.image()


@figure("a14a-1", *SIZE)
def patch_count():
    return patches(0)


@figure("a14a-21", *SIZE)
def one_patch_row():
    return patches(1)


@figure("a14a-22", *SIZE)
def patch_rows():
    return patches(2)


@figure("a14a-23", *SIZE)
def smaller_patches():
    return patches(3)


@figure("a14d-1", *SIZE)
def rgb_batch():
    return batch(0)


@figure("a14d-21", *SIZE)
def rgb_channels():
    return batch(1)


@figure("a14d-22", *SIZE)
def batch_axes():
    return batch(2)


@figure("a14d-23", *SIZE)
def batch_slice():
    return batch(3)


@figure("a14e-1", *SIZE)
def score_table():
    return class_scores(0)


@figure("a14e-21", *SIZE)
def one_score_row():
    return class_scores(1)


@figure("a14e-22", *SIZE)
def row_maximum():
    return class_scores(2)


@figure("a14e-23", *SIZE)
def label_lookup():
    return class_scores(3)
