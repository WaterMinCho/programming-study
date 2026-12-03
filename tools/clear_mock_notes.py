"""이미 제출한 모의고사의 오답만 이 PC의 노트에서 한 번 정리함."""
import json
import os
from collections import Counter, defaultdict
from pathlib import Path
import sys
import tempfile

import session
import study
from aiprep import bank, mixed_mock, note_archive, notes, review
from aiprep.service import home_dir


def candidates(log):
    by_exam = defaultdict(list)
    for course in bank.COURSES:
        scoped = (row for entry in log if (row := mixed_mock.course_entry(entry, course)) is not None)
        for cid, rows in review.card_events(scoped).items():
            mid = cid.partition("-")[0]
            if not bank.MOCK_ID.fullmatch(mid):
                continue
            note = notes.card_note(rows)
            if note["mock"] == mid and note["state"] in notes.STATES:
                by_exam[mid].append((course, cid, note["state"], note_archive.mark(rows)))
    return by_exam


def save_once(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        tmp = Path(stream.name)
    try:
        tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        if os.name == "nt":
            tmp.rename(path)  # Windows의 rename은 대상이 이미 있으면 실패함.
        else:
            os.link(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def main():
    user = session.saved_user()
    if not user:
        raise ValueError("이 폴더에서 사용 중인 스터디 ID를 찾지 못했습니다.")
    path = Path(home_dir()) / user / note_archive.FILENAME
    if path.exists():
        print("이 PC에서는 이미 정리했습니다. 이번에는 바꾼 내용이 없습니다.")
        return
    source = Path(study.SUBMISSIONS_DIR) / user / "ai" / "record.json"
    original = source.read_bytes()
    data = json.loads(original.decode("utf-8-sig"))
    if data.get("user") != user or not isinstance(data.get("log"), list):
        raise ValueError("앱의 스터디 ID와 AI 풀이 기록을 함께 확인해 주세요.")
    choices = candidates(data["log"])
    if not choices:
        print("이전에 제출한 모의고사에서 정리할 오답이 없습니다.")
        return
    titles = {spec["id"]: spec["title"] for spec in bank.read_index()["mocks"]}
    rounds = sorted(choices, key=lambda mid: int(mid[1:]))
    print(f"스터디 ID {user} · 오답 노트에서 비울 회차를 골라 주세요.")
    for pos, mid in enumerate(rounds, 1):
        count = Counter(row[2] for row in choices[mid])
        print(f"[{pos}] {titles.get(mid, mid)} ({mid})  틀린 문항 {count['wrong']}개, "
              f"미응답 {count['skipped']}개, 다시 맞힌 문항 {count['fixed']}개")
    answer = input("대괄호 번호를 입력해 주세요. 여러 개는 쉼표로, 모두 비우려면 '전체'를 입력하세요. Enter는 취소입니다.\n> ").strip()
    if not answer:
        return
    if answer == "전체":
        selected = rounds
    else:
        parts = [part.strip() for part in answer.split(",")]
        if not all(part.isascii() and part.isdecimal() for part in parts):
            raise ValueError("목록에 표시된 대괄호 번호를 입력해 주세요.")
        numbers = sorted(set(map(int, parts)))
        if numbers[0] < 1 or numbers[-1] > len(rounds):
            raise ValueError("목록에 표시된 대괄호 번호를 입력해 주세요.")
        selected = [rounds[n - 1] for n in numbers]
    snapshot = {"format": 1}
    for mid in selected:
        for course, cid, _, marker in choices[mid]:
            snapshot.setdefault(course, {})[cid] = marker
    print("선택한 회차:", ", ".join(titles.get(mid, mid) for mid in selected))
    if input("이 회차들을 비우려면 위에 표시된 본인 스터디 ID를 입력하세요. Enter는 취소입니다.\n> ").strip() != user:
        print("취소했습니다.")
        return
    if source.read_bytes() != original:
        raise ValueError("확인하는 동안 기록이 바뀌었습니다. 앱을 종료하고 다시 실행해 주세요.")
    save_once(path, snapshot)
    if json.loads(path.read_text(encoding="utf-8")) != snapshot:
        raise OSError("저장한 오답 정리 설정을 확인하지 못했습니다.")
    print("정리했습니다. 앱을 다시 열어 오답 노트를 확인해 주세요.")
    print("정리를 되돌리려면 앱을 닫고 아래 설정 파일 하나만 삭제하세요.\n", path)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, AttributeError, EOFError, session.SessionError, bank.AiBankError) as error:
        sys.exit(f"정리를 마치지 못했습니다. {error}")
