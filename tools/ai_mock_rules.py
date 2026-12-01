# -*- coding: utf-8 -*-
"""모의고사의 회차별 배분과 문항 구성·겹침을 계산함. 코드와 강의 내용을 실행하지 않음."""
import ast
import collections
import fractions
import re
import unicodedata

from aiprep import mixed_mock

LESSON_COUNTS = {
    "m1": (1, 2, 2, 4, 2, 2, 2, 3, 2, 4, 3, 3, 0, 0, 0, 0, 0),
    "m2": (1, 2, 2, 3, 2, 2, 1, 2, 2, 2, 2, 2, 2, 2, 1, 2, 0),
    "m3": (2, 1, 2, 2, 2, 2, 2, 2, 1, 2, 2, 1, 2, 2, 2, 2, 1),
}
# 모든 차시 회차의 배분 근거. 차시마다 (카드, 단원, 시험, 현직자, 의존)이고 앞 둘은 meta.json 에서 센 수,
# 뒤 셋은 0~3 으로 매긴 값임. 새 차시를 공개하면 그 차시 값을 넣고 앞 차시의 의존 값도 고침
LESSON_SCORES = {
    "i01": (52, 7, 2, 1, 2), "i02": (50, 6, 2, 2, 3), "i03": (50, 8, 2, 3, 3), "i04": (73, 8, 3, 3, 3),
    "i05": (68, 7, 3, 3, 2), "i06": (53, 6, 2, 2, 2), "i07": (74, 7, 2, 2, 1), "i08": (71, 7, 3, 3, 2),
    "i09": (68, 7, 2, 2, 2), "i10": (73, 9, 2, 3, 2), "i11": (60, 7, 3, 3, 3), "i12": (69, 7, 3, 3, 2),
    "i13": (53, 7, 2, 3, 2), "i14": (59, 8, 2, 2, 1), "i15": (40, 5, 2, 2, 1), "i16": (66, 7, 2, 2, 1),
    "i17": (59, 6, 1, 1, 0),
    "a01": (44, 8, 2, 3, 3), "a02": (41, 6, 1, 2, 1), "a03": (57, 7, 2, 3, 1), "a04": (44, 7, 1, 1, 0),
    "a05": (36, 5, 2, 3, 1), "a06": (39, 6, 1, 2, 0), "a07": (44, 7, 1, 2, 0), "a08": (39, 6, 1, 2, 0),
    "a09": (36, 6, 1, 2, 0), "a10": (36, 6, 2, 3, 0), "a11": (30, 6, 2, 2, 2), "a12": (24, 6, 2, 2, 0),
    "a13": (24, 6, 2, 2, 0), "a14": (24, 6, 2, 2, 0), "a15": (28, 7, 2, 2, 0),
}
# 출제할 때 정한 차시별 문항 수와 공개한 회차의 기존 배분을 보관함.
# 차시 추가나 배점 변경 뒤에도 등록한 배분을 그대로 씀.
PINNED_BLUEPRINTS = {
    "all52-v1": {
        "i01": 1, "i02": 2, "i03": 2, "i04": 3, "i05": 3, "i06": 2, "i07": 2, "i08": 3, "i09": 2,
        "i10": 2, "i11": 3, "i12": 3, "i13": 2, "i14": 2, "i15": 1, "i16": 2, "i17": 1,
        "a01": 4, "a02": 2, "a03": 3, "a04": 1, "a05": 2, "a06": 1, "a07": 1, "a08": 1, "a09": 1,
    },
    "all54-v1": {
        "i01": 2, "i02": 2, "i03": 2, "i04": 3, "i05": 3, "i06": 2, "i07": 2, "i08": 3, "i09": 2,
        "i10": 3, "i11": 3, "i12": 3, "i13": 2, "i14": 2, "i15": 1, "i16": 2, "i17": 1, "a01": 3,
        "a02": 1, "a03": 3, "a04": 1, "a05": 2, "a06": 1, "a07": 1, "a08": 1, "a09": 1, "a10": 2,
    },
    "all33-v1": {
        "i01": 1, "i02": 1, "i03": 1, "i04": 1, "i05": 1, "i06": 1, "i07": 1, "i08": 1, "i09": 1,
        "i10": 1, "i11": 3, "i12": 1, "i13": 1, "i14": 1, "i15": 1, "i16": 1, "i17": 1, "a01": 1,
        "a02": 1, "a03": 3, "a04": 1, "a05": 3, "a06": 1, "a07": 1, "a08": 1, "a09": 1, "a10": 1,
    },
    "all42-v1": {
        "i01": 1, "i02": 1, "i03": 1, "i04": 1, "i05": 1, "i06": 2, "i07": 1, "i08": 2, "i09": 2,
        "i10": 2, "i11": 2, "i12": 2, "i13": 1, "i14": 1, "i15": 1, "i16": 2, "i17": 1, "a01": 1,
        "a02": 2, "a03": 3, "a04": 2, "a05": 2, "a06": 1, "a07": 2, "a08": 2, "a09": 1, "a10": 2,
    },
}
PINNED_BLUEPRINTS["all35-v1"] = {**PINNED_BLUEPRINTS["all33-v1"], "a11": 2}
PINNED_BLUEPRINTS["all44-applied11-v1"] = {**PINNED_BLUEPRINTS["all42-v1"], "a11": 2}
PINNED_BLUEPRINTS['all56-applied12-v1'] = {**PINNED_BLUEPRINTS['all52-v1'], 'a10': 1, 'a11': 1, 'a12': 2}
PINNED_BLUEPRINTS['all57-applied12-v1'] = {**PINNED_BLUEPRINTS['all54-v1'], 'a11': 1, 'a12': 2}
PINNED_BLUEPRINTS['all37-applied12-v1'] = {**PINNED_BLUEPRINTS['all35-v1'], 'a12': 2}
PINNED_BLUEPRINTS['all46-applied12-v1'] = {**PINNED_BLUEPRINTS['all44-applied11-v1'], 'a12': 2}
PINNED_BLUEPRINTS['all32-applied12-v1'] = {**{f'i{n:02d}': 1 for n in range(1, 18)}, **{f'a{n:02d}': 1 for n in range(1, 13)}, 'a10': 2, 'a11': 2, 'a12': 2}
PINNED_BLUEPRINTS["all48-applied13-v1"] = {**PINNED_BLUEPRINTS["all46-applied12-v1"], "a13": 2}
PINNED_BLUEPRINTS["all34-applied13-v1"] = {**PINNED_BLUEPRINTS["all32-applied12-v1"], "a13": 2}
PINNED_BLUEPRINTS["all32-applied13-v1"] = {
    **{f"i{n:02d}": 1 for n in range(1, 18)},
    **{f"a{n:02d}": 1 for n in range(1, 14)}, "a12": 2, "a13": 2,
}
PINNED_BLUEPRINTS["all36-applied14-v1"] = {**PINNED_BLUEPRINTS["all34-applied13-v1"], "a14": 2}
PINNED_BLUEPRINTS["all34-applied14-v1"] = {**PINNED_BLUEPRINTS["all32-applied13-v1"], "a14": 2}
PINNED_BLUEPRINTS["all32-applied14-v1"] = {
    **{f"i{n:02d}": 1 for n in range(1, 18)},
    **{f"a{n:02d}": 1 for n in range(1, 15)}, "a14": 2,
}
PINNED_BLUEPRINTS["all36-applied15-v1"] = {**PINNED_BLUEPRINTS["all34-applied14-v1"], "a15": 2}
PINNED_BLUEPRINTS["all34-applied15-v1"] = {**PINNED_BLUEPRINTS["all32-applied14-v1"], "a15": 2}
PINNED_BLUEPRINTS["all33-applied15-v1"] = {
    **{f"i{n:02d}": 1 for n in range(1, 18)},
    **{f"a{n:02d}": 1 for n in range(1, 16)}, "a15": 2,
}
for revision, previous in mixed_mock.COURSEWORK_REVISIONS.items():
    PINNED_BLUEPRINTS[revision] = PINNED_BLUEPRINTS[previous]

LESSON_CAP = 4
TOKEN = re.compile(r"\d+(?:\.\d+)?(?:e[+-]?\d+)?|[^\W\d]\w*", re.UNICODE)
FENCE = re.compile(r"^\s*(`{3,}|~{3,})\s*([^\s]*)\s*$")
BLANK = re.compile(r"_{4,}")


def normalized(text):
    return unicodedata.normalize("NFKC", str(text)).casefold()


def tokens(text):
    """지문의 어절·식별자·숫자를 집합으로 만들며 빈칸 표시는 뺌."""
    return frozenset(word for word in TOKEN.findall(normalized(text)) if word.strip("_"))


def jaccard(left, right):
    union = left | right
    return len(left & right) / len(union) if union else 0.0


def overlap(left, right):
    """경계 3/5를 부동소수점 오차 없이 비교함."""
    return bool(left or right) and 5 * len(left & right) >= 3 * len(left | right)


def _numeric_tree(node):
    if isinstance(node, ast.Constant):
        return type(node.value) in (int, float, complex)
    if isinstance(node, (ast.Tuple, ast.List, ast.Set)):
        return bool(node.elts) and all(_numeric_tree(n) for n in node.elts)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        return _numeric_tree(node.operand)
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod, ast.Pow)):
        return _numeric_tree(node.left) and _numeric_tree(node.right)
    if isinstance(node, ast.Call) and not node.keywords and len(node.args) == 1:
        name = ast.unparse(node.func)
        return name in ("tensor", "torch.tensor", "torch.Size", "array", "np.array") and _numeric_tree(node.args[0])
    return False


def numeric_answer(answer):
    """숫자 상수·숫자 배열·산술식을 식별하며 식을 계산하지 않음."""
    text = unicodedata.normalize("NFKC", str(answer)).strip().strip("`").replace("−", "-")
    text = re.sub(r"\s*(?:개|칸|배|차원|%)\s*$", "", text)
    try:
        return _numeric_tree(ast.parse(text, mode="eval").body)
    except (SyntaxError, ValueError, TypeError, RecursionError):
        return False


def numeric_blank(blank):
    answers = blank.get("answer")
    return blank.get("mode", "word") in ("number", "shape", "values") or any(
        numeric_answer(answer) for answer in (answers if isinstance(answers, list) else []) if isinstance(answer, str))


def blank_category(item):
    """섞인 빈칸도 문항 하나를 범주 하나로 셈. 값, 낱말, 코드 순서로 분류함."""
    blanks = item.get("blanks") or []
    if not isinstance(blanks, list) or not blanks or not all(isinstance(b, dict) for b in blanks):
        return None
    if any(numeric_blank(blank) for blank in blanks):
        return "value"
    if all(blank.get("mode") == "code" for blank in blanks):
        return "code"
    return "word"


def code_blocks(text):
    """울타리의 언어·내용과 닫히지 않은 울타리 여부를 돌려줌."""
    blocks, opened, body = [], None, []
    for line in str(text).splitlines():
        mark = FENCE.match(line)
        if opened is None:
            if mark:
                opened, body = (mark.group(1), mark.group(2).lower()), []
        elif mark and not mark.group(2) and mark.group(1)[0] == opened[0][0] and len(mark.group(1)) >= len(opened[0]):
            blocks.append((opened[1], "\n".join(body)))
            opened = None
        else:
            body.append(line)
    return blocks, opened is not None


def assignment_code(item):
    return item.get("kind") == "blank" and blank_category(item) == "code" and any(
        BLANK.search(body) for language, body in code_blocks(item.get("stem", ""))[0] if language in ("", "py", "python"))


def numeric_choices(item):
    options = item.get("options") or []
    return isinstance(options, list) and any(
        isinstance(o, dict) and numeric_answer(o.get("text", "")) for o in options)


def blueprint(mid):
    return {"i%02d" % n: count for n, count in enumerate(LESSON_COUNTS[mid], 1) if count}


def points(scores):
    """다섯 값을 0.25·0.10·0.20·0.25·0.20 으로 더한 차시 점수. 같은 점수를 가르려고 분수로 셈."""
    cards = max(row[0] for row in scores.values())
    units = max(row[1] for row in scores.values())
    weight = fractions.Fraction
    return {lid: (weight(1, 4) * weight(card, cards) + weight(1, 10) * weight(unit, units)
                  + weight(1, 5) * weight(exam, 3) + weight(1, 4) * weight(job, 3) + weight(1, 5) * weight(need, 3))
            for lid, (card, unit, exam, job, need) in scores.items()}


def apportion(marks, seats):
    """차시마다 1문항을 주고, 남은 자리를 점수² ÷ (더 준 수 + 1) 이 가장 큰 차시에 하나씩 줌.
    차시당 LESSON_CAP 까지이고 값이 같으면 marks 에서 앞에 있는 차시에 줌."""
    order = list(marks)
    if not len(order) <= seats <= LESSON_CAP * len(order):
        raise ValueError("문항 수 %d는 차시 %d개에 1~%d문항씩 나눌 수 없습니다." % (seats, len(order), LESSON_CAP))
    out = dict.fromkeys(order, 1)
    for _ in range(seats - len(order)):
        best = max((lid for lid in order if out[lid] < LESSON_CAP),
                   key=lambda lid: (marks[lid] ** 2 / out[lid], -order.index(lid)))
        out[best] += 1
    return out


def exam_size(lessons):
    """차시가 22개 이하면 44문항, 넘으면 하나에 2문항씩 늘리고 56문항에서 멈춤."""
    return min(56, 44 + 2 * max(0, lessons - 22))


def allocate(scores, total):
    """응용 몫은 (3T + 5) // 10(반올림한 30%), 개론은 나머지. 과정마다 apportion 으로 나눔."""
    marks = points(scores)
    app = (3 * total + 5) // 10
    out = apportion({lid: mark for lid, mark in marks.items() if lid.startswith("i")}, total - app)
    out.update(apportion({lid: mark for lid, mark in marks.items() if lid.startswith("a")}, app))
    return out


def exam_problems(mid, entry, meta, items, pattern_ids):
    """30문항 회차의 메타와 배분을 대조해 실패 문구 목록을 돌려줌."""
    out = []
    expected = blueprint(mid)
    bounds = [1, 12 if mid == "m1" else 17]
    if type(meta.get("format")) is not int or meta.get("format") != 1 or meta.get("id") != mid:
        out.append("meta.json의 format=1과 id=%s를 확인하세요." % mid)
    for source, values in (("index", entry), ("meta.json", meta)):
        if type(values.get("count")) is not int or values.get("count") != 30:
            out.append("%s의 count는 30이어야 합니다." % source)
        if type(values.get("minutes")) is not int or values.get("minutes") != 60:
            out.append("%s의 minutes는 60이어야 합니다." % source)
    if entry.get("range") != bounds or ("range" in meta and meta["range"] != bounds):
        out.append("%s의 range는 %s여야 합니다." % (mid, bounds))
    declared = meta.get("blueprint")
    if not isinstance(declared, dict) or any(type(value) is not int or value < 0 for value in declared.values()):
        out.append("meta.json의 blueprint는 차시별 0 이상 정수 객체여야 합니다.")
    elif any(key not in {"i%02d" % n for n in range(1, 18)} for key in declared) or {
            key: value for key, value in declared.items() if value} != expected:
        out.append("meta.json의 blueprint가 %s의 차시별 원표와 일치하지 않습니다." % mid)
    lessons = collections.Counter(item.get("lesson") for item in items if isinstance(item.get("lesson"), str))
    if dict(lessons) != expected:
        out.append("%s의 차시별 문항 수가 원표와 일치하지 않습니다: %s" % (mid, dict(sorted(lessons.items()))))
    kinds = collections.Counter(item.get("kind") for item in items if isinstance(item.get("kind"), str))
    if kinds != {"blank": 14, "choice": 16}:
        out.append("빈칸 14개·고르기 16개여야 합니다: %s" % dict(kinds))
    categories = collections.Counter(blank_category(item) for item in items if item.get("kind") == "blank")
    if categories["code"] < 6 or categories["value"] < 5 or categories["word"] > 3:
        out.append("빈칸은 코드 6개 이상·계산/모양 5개 이상·낱말 3개 이하여야 합니다: %s" % dict(categories))
    picks = collections.Counter("multi" if item.get("multi") is True else str(item.get("pick")) for item in items if item.get("kind") == "choice")
    if picks != {"right": 7, "wrong": 6, "multi": 3}:
        out.append("고르기는 right 7개·wrong 6개·multi 3개여야 합니다: %s" % dict(picks))
    levels = collections.Counter(item.get("level") for item in items if type(item.get("level")) is int)
    if levels != {1: 8, 2: 15, 3: 7}:
        out.append("level 1/2/3은 8/15/7개여야 합니다: %s" % dict(levels))
    topics = collections.Counter()
    assignments = patterns = 0
    for item in items:
        cid = item.get("id", "?")
        topic = item.get("topic")
        if not isinstance(topic, str) or not topic.strip():
            out.append("%s의 topic에 실제 개념명을 적으세요." % cid)
        else:
            topics[re.sub(r"[\s_·-]+", "", normalized(topic))] += 1
        for key in ("assignment", "deep", "multi"):
            if key in item and type(item[key]) is not bool:
                out.append("%s의 %s는 bool이어야 합니다." % (cid, key))
        if item.get("assignment") is True:
            if assignment_code(item):
                assignments += 1
            else:
                out.append("%s의 assignment=true는 코드 토큰을 채우는 코드 울타리 빈칸이어야 합니다." % cid)
        if "pattern" in item:
            pattern = item["pattern"]
            if not isinstance(pattern, str) or pattern not in pattern_ids:
                out.append("%s의 pattern이 존재하는 뼈대 ID가 아닙니다: %r" % (cid, pattern))
            else:
                patterns += 1
    if assignments < 5:
        out.append("과제형 코드 빈칸이 %d개입니다(5개 이상)." % assignments)
    if patterns < 3:
        out.append("상황별 코드 pattern 문항이 %d개입니다(3개 이상)." % patterns)
    for topic, count in sorted(topics.items()):
        if count > 2:
            out.append("topic %s가 한 회에 %d개입니다(2개 이하)." % (topic, count))
    return out


def question_key(item):
    """답·해설·보기 순서를 바꿔도 같은 지문과 보기의 문항을 식별함."""
    def text_key(text):
        return tuple(re.findall(r"\w+|[^\w\s]", normalized(text).replace("−", "-")))
    options = item.get("options") if isinstance(item.get("options"), list) else []
    return item.get("kind"), text_key(item.get("stem", "")), tuple(sorted(
        text_key(option.get("text", "")) for option in options if isinstance(option, dict)))


def cross_problems(mid, exams):
    """검사 중인 회차와 관계된 회차 간 중복·사실 사용 위반을 돌려줌."""
    out, by_fact = [], collections.defaultdict(set)
    mine = exams.get(mid, [])
    for other, items in sorted(exams.items()):
        if other == mid:
            continue
        for item in mine:
            for candidate in items:
                same_id = item.get("id") and item.get("id") == candidate.get("id")
                if same_id or (item.get("stem") and question_key(item) == question_key(candidate)):
                    out.append("회차 간 같은 문항입니다: %s / %s %s" % (item.get("id"), other, candidate.get("id")))
    for exam, items in exams.items():
        for item in items:
            facts = item.get("facts") if isinstance(item.get("facts"), list) else []
            for fid in facts:
                if isinstance(fid, str):
                    by_fact[fid].add(exam)
    for fid, owners in sorted(by_fact.items()):
        if mid in owners and len(owners) > 2:
            out.append("사실 %s를 %s에서 사용했습니다(세 회 중 2회 이하)." % (fid, ", ".join(sorted(owners))))
    return out


def practice_problems(items, practice):
    """연습 지문의 토큰 자카드가 0.6 이상인 모의고사 지문을 찾음."""
    out = []
    for item in items:
        left = tokens(item.get("stem", ""))
        best = None
        for source, right in practice:
            if overlap(left, right):
                score = jaccard(left, right)
                if best is None or score > best[0]:
                    best = score, source
        if best:
            out.append("%s의 연습 지문 토큰 자카드가 0.6 이상입니다: %s %.3f" % (item.get("id"), best[1], best[0]))
    return out
