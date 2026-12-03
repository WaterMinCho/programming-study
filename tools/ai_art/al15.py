"""응용 15차시의 얼음판 이동, 할인 리턴, Q값 갱신, 행동별 Q값 선택을 그림."""
from tools.ai_art import figure
from tools.ai_art.al10 import (
    BLUE_D, BLUE_L, INK, PANEL, PURPLE_D, RED_D, RED_L, RULE,
    SIZE, WHITE, arrow, box, center, left, sheet,
)

LAKE = ("SFFF", "FHFH", "FFFH", "HFFG")
# 실습 01 셀 2에 저장된 행동 번호와 도착 칸임.
MOVES = ((2, 1), (2, 2), (1, 6), (3, 2), (2, 3), (1, 7))
ACTION = {0: "왼쪽", 1: "아래", 2: "오른쪽", 3: "위"}
SLATE, MUTED = "#334155", "#475569"


def lake_step(state, action):
    row, col = divmod(state, 4)
    dr, dc = ((0, -1), (1, 0), (0, 1), (-1, 0))[action]
    return 4 * min(3, max(0, row + dr)) + min(3, max(0, col + dc))


def lake_board(s, visited):
    cell = 96

    def corner(n):
        row, col = divmod(n, 4)
        return 52 + cell * col, 112 + cell * row

    for n, kind in enumerate("".join(LAKE)):
        x, y = corner(n)
        fill, line, ink = PANEL, RULE, INK
        if kind == "H":
            fill, line, ink = SLATE, SLATE, WHITE
        elif kind == "G":
            fill, line, ink = "#d1fae5", "#047857", "#065f46"
        current = n == visited[-1]
        if current:
            fill, line, ink = (RED_L, RED_D, RED_D) if kind == "H" else (BLUE_L, BLUE_D, BLUE_D)
        s.plate((x, y, x + 92, y + 92), fill, line, 10, 5 if current else 2)
        center(s, x + 20, y + 21, str(n), 24, ink, True, True)
        if kind in "SHG":
            center(s, x + 41, y + 53, kind, 29, ink, True)
        visits = [i for i, dest in enumerate(visited[1:], 1) if dest == n]
        for j, visit in enumerate(visits):
            cx, cy = x + 49 + 28 * j, y + 22
            s.plate((cx - 13, cy - 13, cx + 13, cy + 13), WHITE, PURPLE_D, 13, 2)
            center(s, cx, cy, str(visit), 22, PURPLE_D, True, True)
    # 왕복 구간의 두 세로선을 나란히 놓아 칸 번호와 H를 비켜감.
    path = []
    for first, last in zip(visited, visited[1:]):
        x, y = corner(first)
        xx, yy = corner(last)
        dx = 68 if yy < y else 80
        path.extend([(x + dx, y + 78), (xx + dx, yy + 78)])
    if path:
        s.path(path, PURPLE_D, 4)


def lake_frame(stage):
    step = min(stage, len(MOVES))
    visited = [0] + [n for _, n in MOVES[:step]]
    state = visited[-1]
    recap = stage > len(MOVES)
    ended = LAKE[state // 4][state % 4] == "H"
    accent = RED_D if ended else BLUE_D
    s = sheet("여섯 번 움직인 경로를 다시 봅니다" if recap else "행동을 따라 얼음판을 건넙니다", accent)
    lake_board(s, visited)
    center(s, 244, 523, "오른쪽으로 +1  ·  아래로 +4", 26, SLATE, True)
    box(s, (480, 111, 988, 278), PANEL)
    if recap:
        left(s, 506, 152, "방문 순서", 29, INK, True)
        center(s, 734, 221, "0 → 1 → 2 → 6 → 2 → 3 → 7", 30, INK, True, True)
    elif step:
        action, nxt = MOVES[step - 1]
        prev = visited[-2]
        assert lake_step(prev, action) == nxt
        left(s, 506, 152, f"{step}번째 이동   ·   행동 {action} ({ACTION[action]})", 29, INK, True)
        sign = "+" if nxt > prev else "−"
        center(s, 734, 221, f"{prev} {sign} {abs(nxt - prev)} = {nxt}", 54, accent, True, True)
    else:
        left(s, 506, 152, "시작 위치", 29, INK, True)
        center(s, 734, 221, "0번 칸에서 출발", 44, BLUE_D, True)
    for x, name, value in ((480, "terminated", str(ended)), (750, "reward", "0")):
        # reset은 보상이나 종료 여부를 반환하지 않으므로 시작 장면에는 빈값을 씀.
        box(s, (x, 300, x + 238, 410), RED_L if ended and x == 480 else PANEL)
        center(s, x + 119, 330, name, 26, SLATE, True, True)
        center(s, x + 119, 378, value if step else "—", 40, accent if x == 480 else INK, True, True)
    left(s, 490, 450, "truncated  False" if step else "S 시작   H 구멍   G 목표", 26, SLATE, True)
    note = "7번 구멍에서 끝납니다." if ended else "에피소드를 계속합니다."
    if recap:
        note = "원 안 숫자는 방문 순서입니다."
    left(s, 490, 514, note if step else "파란 테두리가 지금 위치입니다.", 28, accent, True)
    return s.image()


@figure("a15a-1", *SIZE)
def lake_walk():
    durations = [2200, 2000, 2000, 2200, 2000, 2000, 2500, 2500]
    return [lake_frame(stage) for stage in range(len(durations))], durations


@figure("a15d-1", *SIZE)
def q_target_update():
    values = (0.1, 0.5, 0.3, 0.0)
    best = max(values)
    target = 0 + 0.9 * best
    current, alpha = 0.2, 0.1
    new = current + alpha * (target - current)
    frames = []
    for stage, title in enumerate(("다음 상태에서 가장 큰 Q값을 찾습니다", "할인한 Q값을 보상에 더합니다", "차이의 10%만 현재 Q값에 더합니다")):
        s = sheet(title)
        for i, label in enumerate(("다음 상태의 최댓값", "이번 스텝의 목표", "현재 Q값 갱신")):
            x = 50 + i * 320
            box(s, (x, 116, x + 299, 182), BLUE_D if i == stage else PANEL)
            center(s, x + 149, 149, label, 28, WHITE if i == stage else MUTED, True)
        if stage == 0:
            for i, value in enumerate(values):
                x = 68 + 231 * i
                center(s, x + 105, 265, f"행동 {i}", 31, MUTED)
                fill, ink = (BLUE_D, WHITE) if value == best else (PANEL, INK)
                box(s, (x, 306, x + 210, 422), fill)
                center(s, x + 105, 364, f"{value:.1f}", 52, ink, True, True)
            center(s, 520, 495, f"목표를 계산할 때 {best}를 씁니다.", 32, BLUE_D, True)
        elif stage == 1:
            for x, label, val in ((195, "보상", "0"), (499, "할인율", "0.9"), (811, "최대 Q값", f"{best}")):
                center(s, x, 266, label, 32, MUTED)
                center(s, x, 352, val, 59, INK, True, True)
            for x, op in ((349, "+"), (652, "×")):
                center(s, x, 352, op, 42, SLATE, True)
            box(s, (189, 431, 851, 526), BLUE_L)
            center(s, 520, 479, f"목표 = {target:g}", 44, BLUE_D, True)
        else:
            center(s, 520, 254, f"{current} + {alpha} × ({target:g} − {current}) = {new:g}", 43, INK, True, True)
            x0, x1, y = 176, 860, 391
            x_new = x0 + (new - current) / (target - current) * (x1 - x0)
            s.path([(x0, y), (x1, y)], RULE, 8)
            s.path([(x0, y), (x_new, y)], BLUE_D, 9)
            for x, label, dy in ((x0, f"현재 {current}", -48), (x_new, f"새 값 {new:g}", 66), (x1, f"목표 {target:g}", -48)):
                s.path([(x, y - 13), (x, y + 13)], BLUE_D, 5)
                center(s, x, y + dy, label, 32, INK, True)
        frames.append(s.image())
    return frames, [2200, 2300, 2500]


@figure("a15e-1", *SIZE)
def gather_rows():
    s = sheet("행마다 고른 열에서 Q값을 하나씩 꺼냅니다")
    rows = ((1.5, 0.2), (0.3, 0.8), (2.0, 1.1))
    picks = (0, 1, 1)
    for x, label in ((176, "행동 번호"), (393, "열 0"), (557, "열 1"), (854, "꺼낸 값")):
        center(s, x, 144, label, 30, SLATE, True)
    for r, (values, pick) in enumerate(zip(rows, picks)):
        y = 230 + 124 * r
        center(s, 176, y, f"actions[{r}] = {pick}", 29, INK, True, True)
        for c, value in enumerate(values):
            x = 393 + c * 164
            box(s, (x - 71, y - 44, x + 71, y + 44), BLUE_D if c == pick else PANEL)
            center(s, x, y, f"{value:.1f}", 42, WHITE if c == pick else MUTED, True, True)
        # 왼쪽 열을 고른 행은 다른 값 아래를 돌아 같은 행의 출력까지 이음.
        start = 393 + pick * 164 + 71
        if pick == 0:
            s.path([(start, y), (start + 9, y), (start + 9, y + 52), (667, y + 52), (667, y)], BLUE_D, 4)
            start = 667
        arrow(s, (start, y), (763, y), BLUE_D)
        box(s, (777, y - 44, 933, y + 44), BLUE_L)
        center(s, 855, y, f"{values[pick]:.1f}", 43, BLUE_D, True, True)
    return s.image()


@figure("a15b-21", *SIZE)
def discount_halves():
    s = sheet("한 칸 늦을 때마다 절반만 셉니다")
    for i, (order, score) in enumerate(zip(("첫째", "둘째", "셋째"), ("1점", "0.5점", "?"))):
        x = 179 + 340 * i
        box(s, (x - 118, 241, x + 118, 402), BLUE_L if i == 2 else PANEL)
        center(s, x, 321, score, 58, BLUE_D if i == 2 else INK, True)
        center(s, x, 469, order, 33, SLATE, True)
        if i < 2:
            s.arrow((x + 58, 230), (x + 288, 230), BLUE_D, bend=0.25, width=5, size=(19, 10))
            center(s, x + 171, 158, "절반", 31, BLUE_D, True)
    return s.image()


@figure("a15b-22", *SIZE)
def discount_powers():
    s = sheet("세 보상에 어떤 값을 곱할까요?")
    left(s, 70, 148, "할인율", 32, SLATE, True)
    box(s, (208, 106, 432, 190), BLUE_L)
    center(s, 320, 148, "γ = 0.5", 36, BLUE_D, True, True)
    for y, label in ((324, "보상"), (472, "곱하는 값")):
        left(s, 65, y, label, 30, SLATE, True)
    for i, weight in enumerate(("1", "γ", "γ²")):
        x = 340 + 259 * i
        center(s, x, 239, f"스텝 {i + 1}", 29, MUTED)
        box(s, (x - 100, 274, x + 100, 520), PANEL)
        center(s, x, 324, "1", 48, INK, True, True)
        center(s, x, 400, "×", 29, SLATE)
        center(s, x, 473, weight, 46, BLUE_D, True, True)
    return s.image()


@figure("a15b-23", *SIZE)
def discount_backward():
    s = sheet("마지막 보상부터 합을 갱신합니다")
    left(s, 66, 151, "rewards", 33, SLATE, True, True)
    for i, reward in enumerate((1, 0, 2)):
        x = 131 + i * 187
        box(s, (x - 68, 212, x + 68, 330), BLUE_D if i == 2 else PANEL)
        center(s, x, 271, str(reward), 52, WHITE if i == 2 else INK, True, True)
        if i:
            arrow(s, (x - 74, 270), (x - 111, 270), BLUE_D)
    center(s, 503, 373, "여기서 시작", 27, BLUE_D, True)
    box(s, (695, 179, 974, 364), BLUE_L)
    center(s, 835, 229, "처음 합", 30, SLATE, True)
    center(s, 835, 302, "g = 0", 47, BLUE_D, True, True)
    box(s, (72, 415, 974, 522), PANEL)
    center(s, 520, 468, "g = r + gamma * g", 45, INK, True, True)
    return s.image()


@figure("a15d-31", *SIZE)
def q_half_step():
    s = sheet("두 값 사이 거리의 절반만 갑니다")
    start, goal, y = 170, 870, 335
    middle = (start + goal) / 2
    s.path([(start, y), (goal, y)], RULE, 10)
    arrow(s, (start, y), (middle, y), BLUE_D, 9)
    s.path([(start, y - 31), (start, y - 67), (middle, y - 67), (middle, y - 31)], BLUE_D, 4)
    center(s, (start + middle) / 2, 207, "거리의 절반", 36, BLUE_D, True)
    for x, value, label in ((start, "0.25", "지금 값"), (goal, "2.25", "가고 싶은 값")):
        s.path([(x, y - 18), (x, y + 18)], SLATE, 5)
        center(s, x, 404, value, 49, INK, True, True)
        center(s, x, 474, label, 29, SLATE, True)
    return s.image()


@figure("a15d-32", *SIZE)
def q_formula_slots():
    s = sheet("두 값의 차이부터 구합니다")
    for i, label in enumerate(("Q = 0.25", "목표 = 2.25", "α = 0.25")):
        x = 191 + 329 * i
        box(s, (x - 137, 140, x + 137, 243), PANEL)
        center(s, x, 192, label, 36, INK, True, True)
    arrow(s, (520, 258), (520, 314), BLUE_D)
    center(s, 159, 383, "새 Q = Q +", 38, INK, True, True)
    box(s, (325, 328, 689, 437), BLUE_L, BLUE_D)
    center(s, 507, 383, "(목표 − Q)", 44, BLUE_D, True, True)
    center(s, 806, 383, "× α", 43, INK, True, True)
    center(s, 510, 496, "괄호 안을 먼저 계산합니다.", 31, BLUE_D, True)
    return s.image()


@figure("a15d-33", *SIZE)
def q_target_flow():
    s = sheet("코드를 실행하면 어느 변수가 바뀔까요?")
    box(s, (57, 135, 540, 507), PANEL)
    left(s, 84, 183, "코드에 주어진 값", 31, SLATE, True)
    for i, line in enumerate(("next_q = [1.0, 3.0]", "reward = 2.0", "gamma = alpha = 0.5", "q_now = 0.25")):
        left(s, 84, 253 + i * 65, line, 32, INK, True, True)
    arrow(s, (553, 322), (623, 322), BLUE_D)
    for y, label, value in ((212, "갱신 전", "q_now"), (433, "갱신 후", "q_now = ?")):
        box(s, (642, y - 74, 972, y + 74), BLUE_L if y == 433 else PANEL)
        center(s, 807, y - 29, label, 29, SLATE, True)
        center(s, 807, y + 29, value, 40, BLUE_D, True, True)
    arrow(s, (807, 297), (807, 349), BLUE_D)
    return s.image()


@figure("a15e-31", *SIZE)
def gather_circles():
    s = sheet("줄마다 칸 하나를 고릅니다")
    for x, label in ((420, "왼쪽 칸"), (740, "오른쪽 칸")):
        center(s, x, 145, label, 33, SLATE, True)
    for i, (values, pick) in enumerate(zip(((4, 1), (2, 5), (3, 7)), (0, 1, 1))):
        y = 234 + 118 * i
        box(s, (69, y - 52, 971, y + 52), PANEL)
        left(s, 99, y, ("첫째 줄", "둘째 줄", "셋째 줄")[i], 30, SLATE)
        for c, value in enumerate(values):
            x = 420 + 320 * c
            if c == pick:
                s.plate((x - 43, y - 43, x + 43, y + 43), WHITE, BLUE_D, 43, 5)
            center(s, x, y, str(value), 41, INK, True, True)
    return s.image()


@figure("a15e-32", *SIZE)
def gather_columns():
    s = sheet("고른 열 번호로 각 행에서 칸을 찾습니다")
    center(s, 193, 160, "고른 열 번호", 33, BLUE_D, True)
    for c in range(3):
        center(s, 425 + 210 * c, 160, f"열 {c}", 32, SLATE, True)
    rows = ((1.0, 0.5, 2.5), (0.2, 3.0, 0.4))
    for r, (values, col) in enumerate(zip(rows, (2, 0))):
        y = 276 + 167 * r
        box(s, (55, y - 66, 287, y + 66), BLUE_L)
        center(s, 171, y, str(col), 53, BLUE_D, True, True)
        for c, value in enumerate(values):
            x = 425 + 210 * c
            box(s, (x - 95, y - 66, x + 95, y + 66), PANEL)
            center(s, x, y, f"{value:.1f}", 45, INK, True, True)
    return s.image()


@figure("a15e-33", *SIZE)
def gather_squeeze():
    s = sheet("행동 번호가 gather의 인덱스로 들어갑니다")
    for x, label in ((180, "행동 번호"), (510, "열 축 추가"), (840, "Q값 꺼내기")):
        center(s, x, 171, label, 31, SLATE, True)
    for x in (180, 510, 840):
        box(s, (x - 143, 215, x + 143, 377), BLUE_L if x == 510 else PANEL)
    center(s, 180, 292, "a = [1, 0]", 35, INK, True, True)
    center(s, 510, 247, "unsqueeze(1)", 30, BLUE_D, True, True)
    for y, val in ((295, "[1]"), (339, "[0]")):
        center(s, 510, y, val, 30, BLUE_D, True, True)
    center(s, 840, 292, "gather", 38, INK, True, True)
    for x in (327, 657):
        arrow(s, (x, 291), (x + 35, 291), BLUE_D)
    box(s, (56, 408, 984, 516), PANEL)
    center(s, 520, 462, "picked = q.gather(1, a.unsqueeze(1))", 36, INK, True, True)
    return s.image()
