"""이 PC에서 정리한 모의고사 문항의 기존 풀이 구간을 기억함."""
import hashlib
import json
from pathlib import Path

from aiprep import bank

FILENAME = "cleared-mock-notes.json"


def load(home, course):
    try:
        data = json.loads((Path(home) / FILENAME).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError):
        return {}
    if isinstance(data, dict) and data.get("format") == 1:
        marks = data.get(course)
        if isinstance(marks, dict):
            return marks
    return {}


def mark(rows):
    # 나중에 정답으로 정정하더라도 같은 풀이로 알아볼 수 있는 값만 씀.
    keys = [(r["src"], r["at"], r["set"], r["again"]) for r in rows]
    return [len(rows), hashlib.sha256(json.dumps(keys).encode("utf-8")).hexdigest()]


def visible_events(events, marks):
    if not marks:
        return events
    visible = events.copy()
    for cid, saved in marks.items():
        rows = events.get(cid)
        if not rows or not bank.MOCK_ID.fullmatch(cid.partition("-")[0]):
            continue
        if not isinstance(saved, list) or len(saved) != 2 or type(saved[0]) is not int:
            continue
        n = saved[0]
        if 0 < n <= len(rows) and mark(rows[:n]) == saved:
            visible[cid] = rows[n:]
    return visible
