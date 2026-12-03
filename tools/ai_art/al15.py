"""강화학습에서 칸 이동, 할인 리턴, Q값 갱신, 고른 행동의 Q값 꺼내기를 그림."""
from tools.ai_art import figure
from tools.ai_art.al10 import (
    BLUE_D, BLUE_L, INK, PANEL, PURPLE_D, PURPLE_L, RED_D, RED_L, RULE, SIZE, WHITE,
    arrow, box, center, left, sheet,
)

LAKE = ("SFFF", "FHFH", "FFFH", "HFFG")
# 실습 노트북 셀 2의 저장 출력에 나온 무작위 행동 여섯 개와 그때의 칸 번호
MOVES = ((2, 1), (2, 2), (1, 6), (3, 2), (2, 3), (1, 7))
ACTION = {0: "왼쪽", 1: "아래", 2: "오른쪽", 3: "위"}


def lake_step(state, action):
    row, col = divmod(state, 4)
    row, col = {0: (row, max(col - 1, 0)), 1: (min(row + 1, 3), col),
                2: (row, min(col + 1, 3)), 3: (max(row - 1, 0), col)}[action]
    return row * 4 + col


def lake_frame(stage):
    state = 0 if stage == 0 else MOVES[stage - 1][1]
    fell = LAKE[state // 4][state % 4] == "H"
    titles = ["0번 칸에서 시작합니다"] + ["행동 %d(%s)를 고릅니다" % (a, ACTION[a]) for a, _ in MOVES]
    s = sheet(titles[stage], RED_D if fell else BLUE_D)
    x0, y0, cell = 70, 110, 100
    visited = [0] + [m[1] for m in MOVES[:stage]]
    for n in range(16):
        row, col = divmod(n, 4)
        x, y = x0 + col * cell, y0 + row * cell
        kind = LAKE[row][col]
        fill = PANEL
        line, width = RULE, 2
        if kind == "H":
            fill = "#e5e7eb"
        if kind == "G":
            fill = "#d1fae5"
        if n == state:
            fill, line, width = (RED_L, RED_D, 6) if fell else (BLUE_L, BLUE_D, 6)
        s.plate((x + 4, y + 4, x + cell - 4, y + cell - 4), fill, line, 10, width)
        center(s, x + 26, y + 26, str(n), 22, INK, True, True)
        if kind in "SHG":
            center(s, x + cell / 2, y + cell / 2 + 10, kind, 34,
                   "#047857" if kind == "G" else (RED_D if kind == "H" else INK), True)
    for a, b in zip(visited, visited[1:]):
        (ra, ca), (rb, cb) = divmod(a, 4), divmod(b, 4)
        # 경로는 칸 오른쪽 아래 구석을 지나 칸 번호와 S·H·G 글자를 가리지 않음
        s.path([(x0 + ca * cell + 78, y0 + ra * cell + 78), (x0 + cb * cell + 78, y0 + rb * cell + 78)], PURPLE_D, 4)
    px = 540
    if stage == 0:
        left(s, px, 190, "지금 상태  0", 38, BLUE_D, True)
        left(s, px, 270, "S 시작   G 목표", 32, INK)
        left(s, px, 330, "H 구멍", 32, RED_D, True)
        left(s, px, 420, "칸 번호 = 줄 × 4 + 칸", 32, INK)
        return s.image()
    action, nxt = MOVES[stage - 1]
    prev = visited[-2]
    assert lake_step(prev, action) == nxt
    left(s, px, 175, "%d번 칸 → %d번 칸" % (prev, nxt), 40, RED_D if fell else BLUE_D, True)
    left(s, px, 260, "reward  0", 34, INK, True, True)
    left(s, px, 325, "terminated  %s" % ("True" if fell else "False"), 34, RED_D if fell else INK, True, True)
    left(s, px, 390, "truncated  False", 34, INK, True, True)
    left(s, px, 470, "구멍에 빠져 끝납니다." if fell else "스텝 %d / 에피소드 계속" % stage, 32, INK)
    return s.image()


def discount_boxes():
    s = sheet("뒤에 받는 상자일수록 작게 셉니다")
    for i, label in enumerate(("1점", "0.5점", "?")):
        x = 110 + i * 300
        box(s, (x, 170, x + 220, 330), PURPLE_L if i == 2 else BLUE_L)
        center(s, x + 110, 250, label, 46, PURPLE_D if i == 2 else BLUE_D, True)
        center(s, x + 110, 380, ("첫째", "둘째", "셋째")[i], 34, INK, True)
        if i:
            arrow(s, (x - 70, 250), (x - 10, 250))
    center(s, 520, 470, "한 칸 뒤로 갈 때마다 앞 상자의 절반만 셉니다.", 32, INK)
    return s.image()


def discount_table():
    s = sheet("보상마다 할인율을 곱하는 횟수")
    columns = (330, 545, 760)
    for i, x in enumerate(columns):
        center(s, x, 150, "스텝 %d" % (i + 1), 34, INK, True)
    for row, (name, values) in enumerate((("보상", ("1", "1", "1")), ("곱하는 값", ("1", "γ", "γ²")))):
        y = 245 + row * 115
        center(s, 135, y, name, 34, INK, True)
        for x, value in zip(columns, values):
            box(s, (x - 85, y - 42, x + 85, y + 42), PANEL if row == 0 else PURPLE_L)
            center(s, x, y, value, 42, INK if row == 0 else PURPLE_D, True, row == 1)
    center(s, 520, 490, "γ = 0.5", 36, PURPLE_D, True, True)
    return s.image()


def backward_return():
    s = sheet("마지막 보상부터 거꾸로 합을 쌓습니다")
    for i, value in enumerate((1, 0, 2)):
        x = 150 + i * 280
        box(s, (x, 160, x + 180, 290), BLUE_L if i == 2 else PANEL)
        center(s, x + 90, 225, str(value), 50, BLUE_D if i == 2 else INK, True, True)
        center(s, x + 90, 330, "rewards[%d]" % i, 28, INK, False, True)
        if i < 2:
            arrow(s, (x + 265, 225), (x + 195, 225), PURPLE_D)
    center(s, 520, 420, "g = r + gamma * g", 38, PURPLE_D, True, True)
    center(s, 520, 490, "처음 g는 0이고 오른쪽 칸부터 읽습니다.", 32, INK)
    return s.image()


def q_update():
    s = sheet("목표를 만들고 차이의 일부만 반영합니다")
    left(s, 60, 140, "다음 상태의 Q값", 30, INK, True)
    values = (0.1, 0.5, 0.3, 0.0)
    best = max(values)
    for i, v in enumerate(values):
        x = 60 + i * 92
        chosen = v == best
        s.plate((x, 170, x + 80, 240), PURPLE_L if chosen else PANEL, PURPLE_D if chosen else RULE, 8, 5 if chosen else 2)
        center(s, x + 40, 205, "%.1f" % v, 30, PURPLE_D if chosen else INK, True, True)
    target = 0 + 0.9 * best
    assert abs(target - 0.45) < 1e-12
    arrow(s, (440, 205), (500, 205))
    box(s, (520, 160, 990, 250), PURPLE_L)
    center(s, 755, 205, "목표 = 0 + 0.9 × 0.5 = 0.45", 32, PURPLE_D, True, True)
    new = 0.2 + 0.1 * (target - 0.2)
    assert abs(new - 0.225) < 1e-12
    x_of = lambda v: 110 + (v - 0.15) / 0.35 * 820
    y = 400
    s.path([(x_of(0.15), y), (x_of(0.5), y)], INK, 4)
    for v, color, dy, label in ((0.2, INK, -55, "현재 0.2"), (0.225, BLUE_D, 50, "새 값 0.225"), (0.45, PURPLE_D, -55, "목표 0.45")):
        s.path([(x_of(v), y - 20), (x_of(v), y + 20)], color, 6)
        center(s, x_of(v) + (25 if v == 0.225 else 0), y + dy, label, 30, color, True, True)
    left(s, 60, 295, "TD 오차 0.25의 α = 0.1배(10%)만 반영합니다.", 30, BLUE_D, True, True)
    center(s, 520, 520, "Q 표의 지금 칸 하나만 바뀝니다.", 30, INK)
    return s.image()


def half_step():
    s = sheet("가고 싶은 값 쪽으로 절반만 옮깁니다")
    x_of = lambda v: 140 + v / 2.5 * 760
    y = 300
    s.path([(x_of(0), y), (x_of(2.5), y)], INK, 4)
    for k in range(0, 11):
        s.path([(x_of(k * 0.25), y - 10), (x_of(k * 0.25), y + 10)], RULE, 3)
    for v, label, color in ((0.25, "지금 값", BLUE_D), (2.25, "가고 싶은 값", PURPLE_D)):
        s.plate((x_of(v) - 44, y - 34, x_of(v) + 44, y + 34), WHITE, color, 34, 6)
        center(s, x_of(v), y, "%.2f" % v, 28, color, True, True)
        center(s, x_of(v), y + 85, label, 30, color, True)
    middle = (0.25 + 2.25) / 2
    s.path([(x_of(0.25), y - 40), (x_of(0.25), y - 85)], BLUE_D, 4)
    arrow(s, (x_of(0.25), y - 85), (x_of(middle), y - 85), BLUE_D, 6)
    s.path([(x_of(middle), y - 110), (x_of(middle), y - 60)], BLUE_D, 4)
    center(s, 520, 480, "두 값 사이 거리의 절반에서 멈춥니다.", 32, INK)
    return s.image()


def update_formula():
    s = sheet("차이에 학습률을 곱한 만큼만 더합니다")
    center(s, 520, 170, "새 Q = Q + α × (목표 − Q)", 42, PURPLE_D, True, True)
    for i, (name, value) in enumerate((("지금 Q", "0.25"), ("목표", "2.25"), ("α", "0.25"))):
        x = 200 + i * 320
        box(s, (x - 120, 260, x + 120, 400), BLUE_L if i < 2 else PURPLE_L)
        center(s, x, 300, name, 32, INK, True, name == "α")
        center(s, x, 360, value, 44, BLUE_D if i < 2 else PURPLE_D, True, True)
    center(s, 520, 480, "괄호 안의 차이를 먼저 구합니다.", 32, INK)
    return s.image()


def target_flow():
    s = sheet("다음 상태의 큰 값으로 목표를 만듭니다")
    for i, v in enumerate(("1.0", "3.0")):
        x = 70 + i * 140
        chosen = i == 1
        s.plate((x, 180, x + 120, 260), PURPLE_L if chosen else PANEL, PURPLE_D if chosen else RULE, 10, 5 if chosen else 2)
        center(s, x + 60, 220, v, 36, PURPLE_D if chosen else INK, True, True)
    center(s, 200, 140, "next_q", 30, INK, True, True)
    arrow(s, (360, 220), (430, 220))
    center(s, 395, 185, "max", 26, PURPLE_D, True, True)
    box(s, (450, 165, 990, 275), BLUE_L)
    center(s, 720, 220, "target = reward + gamma * max(next_q)", 27, BLUE_D, True, True)
    arrow(s, (715, 290), (715, 345))
    box(s, (330, 360, 1000, 460), PANEL)
    center(s, 665, 410, "q_now += alpha * (target - q_now)", 30, INK, True, True)
    return s.image()


def gather_table(stage):
    titles = ("행마다 고른 행동의 Q값을 꺼냅니다", "줄마다 칸 하나를 고릅니다",
              "열 번호는 0부터 셉니다", "행마다 a가 가리키는 칸을 꺼냅니다")
    s = sheet(titles[stage])
    if stage == 0:
        rows, picks, cols = ((1.5, 0.2), (0.3, 0.8), (2.0, 1.1)), (0, 1, 1), (300, 450)
        fmt = "%.1f"
    elif stage == 1:
        rows, picks, cols = ((4, 1), (2, 5), (3, 7)), (0, 1, 1), (380, 560)
        fmt = "%d"
    elif stage == 2:
        rows, picks, cols = ((1.0, 0.5, 2.5), (0.2, 3.0, 0.4)), (2, 0), (300, 470, 640)
        fmt = "%.1f"
    else:
        rows, picks, cols = ((0.5, 2.0), (1.5, 0.1)), (1, 0), (380, 560)
        fmt = "%.1f"
        assert tuple(rows[i][k] for i, k in enumerate(picks)) == (2.0, 1.5)
    top = 170 if len(rows) == 3 else 200
    for c, x in enumerate(cols):
        center(s, x, top - 45, "열 %d" % c, 30, INK, True)
    for r, values in enumerate(rows):
        y = top + 15 + r * 100
        for c, value in enumerate(values):
            chosen = c == picks[r]
            if stage == 1 and chosen:
                s.d.ellipse(((cols[c] - 62) * s.ss, (y - 42) * s.ss, (cols[c] + 62) * s.ss, (y + 42) * s.ss),
                            outline=PURPLE_D, width=6 * s.ss)
            elif chosen:
                s.plate((cols[c] - 68, y - 38, cols[c] + 68, y + 38), PURPLE_L, PURPLE_D, 10, 5)
            else:
                s.plate((cols[c] - 68, y - 38, cols[c] + 68, y + 38), PANEL, RULE, 10, 2)
            center(s, cols[c], y, fmt % value, 36, PURPLE_D if chosen else INK, True, True)
        if stage == 3:
            left(s, cols[-1] + 110, y, "a[%d] = %d" % (r, picks[r]), 30, BLUE_D, True, True)
        elif stage != 1:
            left(s, cols[-1] + 110, y, "행동 %d" % picks[r], 32, BLUE_D, True)
    if stage == 0:
        picked = [rows[r][a] for r, a in enumerate(picks)]
        assert picked == [1.5, 0.8, 1.1]
        left(s, 70, 490, "꺼낸 값", 32, INK, True)
        for i, v in enumerate(picked):
            x = 260 + i * 150
            s.plate((x - 60, 460, x + 60, 520), BLUE_L, BLUE_D, 10, 4)
            center(s, x + 0, 490, "%.1f" % v, 32, BLUE_D, True, True)
    return s.image()


@figure("a15a-1", *SIZE)
def lake_walk():
    durations = [2200, 2000, 2000, 2200, 2000, 2000, 2500]
    return [lake_frame(stage) for stage in range(7)], durations


@figure("a15b-21", *SIZE)
def discount_halves():
    return discount_boxes()


@figure("a15b-22", *SIZE)
def discount_powers():
    return discount_table()


@figure("a15b-23", *SIZE)
def discount_backward():
    return backward_return()


@figure("a15d-1", *SIZE)
def q_target_update():
    return q_update()


@figure("a15d-31", *SIZE)
def q_half_step():
    return half_step()


@figure("a15d-32", *SIZE)
def q_formula_slots():
    return update_formula()


@figure("a15d-33", *SIZE)
def q_target_flow():
    return target_flow()


@figure("a15e-1", *SIZE)
def gather_rows():
    return gather_table(0)


@figure("a15e-31", *SIZE)
def gather_circles():
    return gather_table(1)


@figure("a15e-32", *SIZE)
def gather_columns():
    return gather_table(2)


@figure("a15e-33", *SIZE)
def gather_squeeze():
    return gather_table(3)
