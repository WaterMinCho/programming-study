#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""학습 세션 서비스. CLI 와 GUI 가 함께 씀.

화면에 아무것도 출력하지 않고 dict 로 돌려줌. 저장 형식이 CLI 와 같아서
(submissions/<ID>/profile.json, 회차 폴더의 quiz.py 와 <문항>.py) GUI 로 풀든 파일을 직접 고치든
같은 채점 결과와 다음 회차 구성을 사용함.

오류는 전부 SessionError 로 올림. 문구를 사용자에게 그대로 보여 줄 수 있음.
"""
import ast
import os
import re
import shutil
import stat
import subprocess
import threading
import time

import adaptive
import mdlite
import study
from learning_data import python as python_collection

UNSAFE_RE = re.compile("[\x00\ud800-\udfff]")  # 파일에 쓸 수 없는 글자(NUL, 짝 없는 서러게이트)
LABEL_RE = re.compile(r"\*\*(\d+)번\*\*")
ASSIGN_RE = re.compile(r"^([A-Za-z_]\w*)\s*=")


class SessionError(Exception):
    """사용자에게 그대로 보여 줄 수 있는 오류."""


# 사용자

def valid_user(name):
    return bool(name) and bool(study.USER_RE.fullmatch(name))


def user_folder(name):
    """대소문자만 다른 풀이 폴더가 이미 있으면 그 폴더 이름을 돌려줌. 없으면 받은 이름 그대로.
    git 은 경로의 대소문자를 구분해서, 폴더와 철자가 다른 ID 로는 제출이 올라가지 않음."""
    try:
        names = os.listdir(study.SUBMISSIONS_DIR)
    except OSError:
        return name
    if name in names:
        return name
    return next((n for n in sorted(names) if n.lower() == name.lower() and valid_user(n)), name)


def has_record(name):
    """그 ID 의 풀이 기록(profile.json)이 이 컴퓨터에 이미 있는지 봄."""
    return os.path.isfile(adaptive.profile_path(user_folder(name)))


def saved_user():
    """환경 변수와 ID 파일을 확인함. 설정과 로컬 기록이 모두 없을 때만 None을 돌려줌."""
    name = os.environ.get("STUDY_USER")
    if name:
        if not valid_user(name):
            raise _identity_error("STUDY_USER 설정의 ID 형식이 올바르지 않습니다.")
        return user_folder(name)
    try:
        name = study.read_text(study.USER_FILE).removeprefix("\ufeff").strip()
    except FileNotFoundError:
        if os.path.lexists(study.USER_FILE):
            raise _identity_error(".study_user 파일을 읽지 못했습니다.")
        _check_unidentified_records()
        return None
    except (OSError, UnicodeError):
        raise _identity_error(".study_user 파일을 읽지 못했습니다.") from None
    if not valid_user(name):
        raise _identity_error(".study_user 파일의 ID 형식이 올바르지 않습니다.")
    return user_folder(name)


def _identity_error(reason):
    return SessionError("풀이 ID를 확인하지 못했습니다. 풀이 파일은 그대로 있습니다.\n"
                        + reason + "\n원본을 복사해 보관한 뒤 gui/README.md의 ‘기존 풀이 기록 찾기’를 확인해 주세요.")


def _check_unidentified_records():
    """ID가 없을 때 풀이 파일을 origin/main과 대조함. Git 정규화 뒤 같은 공유 파일만 제외함."""
    deadline = time.monotonic() + 3
    records, total, visited = [], 0, 0
    def scan_error(error):
        raise error
    try:
        with os.scandir(study.SUBMISSIONS_DIR) as entries:
            for count, entry in enumerate(entries):
                if count >= 256 or time.monotonic() >= deadline:
                    raise OSError("record scan limit")
                if not valid_user(entry.name):
                    continue
                if entry.is_symlink():
                    raise OSError("record directory link")
                if not entry.is_dir():
                    continue
                for folder, dirs, files in os.walk(entry.path, onerror=scan_error):
                    visited += 1
                    if visited > 4096 or time.monotonic() >= deadline:
                        raise OSError("record scan limit")
                    if any(os.path.islink(os.path.join(folder, name)) for name in dirs):
                        raise OSError("record directory link")
                    for name in files:
                        if name.casefold() in (".ds_store", "thumbs.db", "desktop.ini"):
                            continue
                        path = os.path.join(folder, name)
                        info = os.lstat(path)
                        total += info.st_size
                        if (not stat.S_ISREG(info.st_mode) or info.st_size > 8 * 1024 * 1024
                                or total > 32 * 1024 * 1024 or len(records) >= 4096):
                            raise OSError("record file limit")
                        records.append(path)
    except FileNotFoundError:
        if os.path.lexists(study.SUBMISSIONS_DIR):
            raise _identity_error("ID 설정이 없고, 기록 폴더를 확인하지 못했습니다.") from None
        return
    except OSError:
        raise _identity_error("ID 설정이 없고, 로컬 기록 파일을 확인하지 못했습니다.") from None
    if not records:
        return
    try:
        root = os.path.abspath(study.ROOT)
        relative_dir = os.path.relpath(study.SUBMISSIONS_DIR, root).replace(os.sep, "/")
        if relative_dir == ".." or relative_dir.startswith("../") or not os.path.exists(os.path.join(root, ".git")):
            raise ValueError("repository unavailable")
        paths = [os.path.relpath(path, root).replace(os.sep, "/") for path in records]
        env = {key: value for key, value in os.environ.items() if not key.upper().startswith("GIT_")}
        env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0",
                   GIT_ALLOW_PROTOCOL="", GIT_CEILING_DIRECTORIES=os.path.dirname(root))
        def query(*args, data=None):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise ValueError("record scan timeout")
            result = subprocess.run(["git", "--literal-pathspecs", "-C", root, *args], input=data,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=remaining, env=env,
                                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if result.returncode:
                raise ValueError("local git unavailable")
            return result.stdout
        location = os.fsdecode(query("rev-parse", "--show-toplevel")).rstrip("\r\n")
        if os.path.normcase(os.path.realpath(location)) != os.path.normcase(os.path.realpath(root)):
            raise ValueError("repository root mismatch")
        tree = query("ls-tree", "-r", "-z", "--full-tree", "refs/remotes/origin/main", "--", relative_dir)
        if len(tree) > 4 * 1024 * 1024:
            raise ValueError("baseline size limit")
        baseline = {}
        for row in tree.split(b"\0"):
            if row:
                meta, path = row.split(b"\t", 1)
                mode, kind, oid = meta.split()
                if kind == b"blob" and mode in (b"100644", b"100755") and re.fullmatch(rb"[0-9a-f]{40}|[0-9a-f]{64}", oid):
                    baseline[os.fsdecode(path)] = oid
        if any(path not in baseline for path in paths):
            raise _identity_error(".study_user 설정이 없지만 로컬 기록 파일이 있습니다.")
        attributes = query("check-attr", "-z", "--stdin", "filter", data=b"\0".join(map(os.fsencode, paths)) + b"\0").split(b"\0")
        if len(attributes) != 3 * len(paths) + 1 or any(value not in (b"unspecified", b"unset") for value in attributes[2:-1:3]):
            raise ValueError("external record filter")
        # 외부 clean 필터를 실행하지 않고 Git의 줄바꿈·속성 변환만 적용함. 객체를 저장하는 -w는 쓰지 않음.
        quoted = [b'"' + os.fsencode(path).replace(b'\\', b'\\\\').replace(b'"', b'\\"')
                  .replace(b"\n", b"\\n").replace(b"\r", b"\\r").replace(b"\t", b"\\t") + b'"' for path in paths]
        hashes = query("hash-object", "--stdin-paths", data=b"\n".join(quoted) + b"\n").splitlines()
        if len(hashes) != len(paths):
            raise ValueError("record hash unavailable")
        changed = [(path, line) for path, line, oid in zip(paths, quoted, hashes) if oid != baseline[path]]
        if changed:
            # CRLF를 그대로 담은 공유 blob은 변환 전 바이트도 대조함.
            raw = query("hash-object", "--no-filters", "--stdin-paths",
                        data=b"\n".join(line for _, line in changed) + b"\n").splitlines()
            if len(raw) != len(changed):
                raise ValueError("record hash unavailable")
            if any(oid != baseline[path] for (path, _), oid in zip(changed, raw)):
                raise _identity_error(".study_user 설정이 없지만 로컬에서 바뀐 기록 파일이 있습니다.")
        if time.monotonic() >= deadline:
            raise ValueError("record scan timeout")
    except (OSError, ValueError, subprocess.SubprocessError):
        raise _identity_error("ID 설정이 없고, 기록 파일을 로컬 Git의 공유 기록과 대조하지 못했습니다.") from None


def save_user(name):
    name = (name or "").strip()
    if not valid_user(name):
        raise SessionError("ID 는 영문·숫자·-·_ 만 쓸 수 있습니다(깃허브 ID 권장).")
    name = user_folder(name)
    try:
        os.makedirs(os.path.join(study.SUBMISSIONS_DIR, name), exist_ok=True)
        study.write_text(study.USER_FILE, name + "\n")
    except OSError:
        raise SessionError("풀이 ID 설정을 저장하지 못했습니다. 폴더의 쓰기 권한을 확인해 주세요.") from None
    return name


# 도우미

def clean_text(text):
    return UNSAFE_RE.sub("", str(text)).replace("\r\n", "\n").replace("\r", "\n")


def choice_count(body):
    """객관식 본문의 보기 수: 마지막 번호 목록의 항목 수, 없으면 `**N번**` 문단의 수. 못 세면 0."""
    last, labeled = 0, 0
    for block in mdlite.parse(body):
        if block["t"] == "ol":
            last = len(block["items"])
        elif block["t"] == "para" and LABEL_RE.fullmatch(block["text"].strip()):
            labeled += 1
    return last or labeled


def split_choices(body):
    """객관식 본문을 (지문 블록, 보기별 블록)으로 나눔. 보기는 choice_count 와 같은 규칙으로 찾음:
    마지막 번호 목록의 항목, 없으면 `**N번**` 문단 뒤부터 다음 `**N번**` 문단 앞까지.
    지문이나 어느 보기가 비면 나누지 않고 ([], []) 를 돌려줌."""
    blocks = mdlite.parse(body)
    lists = [n for n, block in enumerate(blocks) if block["t"] == "ol"]
    marks = [n for n, block in enumerate(blocks) if block["t"] == "para" and LABEL_RE.fullmatch(block["text"].strip())]
    if lists:
        stem, options = blocks[:lists[-1]] + blocks[lists[-1] + 1:], blocks[lists[-1]]["items"]
    else:
        stem = blocks[:marks[0]] if marks else []
        options = [blocks[start + 1:end] for start, end in zip(marks, marks[1:] + [len(blocks)])]
    return (stem, options) if stem and options and all(options) else ([], [])


def literal(value):
    """quiz.py 에 적을 파이썬 리터럴. 여러 줄 문자열은 PR 에서 읽기 좋게 삼중 따옴표로 적음(되읽은 값이 같을 때만)."""
    if isinstance(value, str) and "\n" in value and '"""' not in value and "\\" not in value:
        # 따옴표만 놓은 줄은 저장 파일에서 보이지만 답안 값에는 포함되지 않음.
        text = '"""\\\n%s\\\n"""' % value
        try:
            if ast.literal_eval(text) == value:
                return text
        except (ValueError, SyntaxError):
            pass
    return repr(value)


def clean_quiz_value(kind, value):
    """화면에서 온 값을 저장용으로 다듬음. 빈 값은 None."""
    if value is None:
        return None
    if kind == "choice":
        picked = sorted({int(v) for v in value}) if isinstance(value, (list, tuple, set)) else [int(value)]
        if not picked:
            return None
        return picked[0] if len(picked) == 1 else picked
    text = clean_text(value)
    if kind == "short":
        text = text.strip()
    return text if text.strip() else None


def answer_text(q):
    if q["type"] == "choice":
        return ", ".join("%d번" % n for n in q["answer"])
    if q["type"] == "output":
        return q["answer"].rstrip("\n")
    return " 또는 ".join(q["answer"])


def salvage_quiz(text, names):
    """깨진 quiz.py 에서 names 에 든 문항의 답 가운데 읽히는 것만 건짐.
    문항 이름으로 시작하는 줄부터 다음 문항 줄 앞까지를 한 덩어리로 묶고, 뒤쪽 줄을 하나씩 덜어 가며 읽음.
    여러 줄 답(삼중 따옴표)과 # 이 든 답도 이렇게 읽힘."""
    chunks, lines = [], None
    for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        m = ASSIGN_RE.match(line)
        if m and m.group(1) in names:
            lines = [line]
            chunks.append((m.group(1), lines))
        elif lines is not None:
            lines.append(line)
    answers = {}
    for name, lines in chunks:
        for end in range(len(lines), 0, -1):
            try:
                answers[name] = ast.literal_eval(ast.parse("\n".join(lines[:end])).body[0].value)
                break
            except (ValueError, SyntaxError):
                pass
    return answers


# 세션

class Session:
    def __init__(self, user, home=None):
        if not valid_user(user):
            raise SessionError("ID 가 올바르지 않습니다: %r" % (user,))
        self.user = user
        self.collection = python_collection.PythonCollection(os.path.join(home or python_collection.home_dir(), user), study.ROOT)
        try:
            self.collection.initialize_distribution()
        except python_collection.CollectionError as error:
            self.collection.error = str(error)
        self._lock = threading.RLock()  # 화면 스레드와 채점 워커가 프로필을 동시에 건드리지 않게 함
        adaptive.clear_cache()  # 문제 받기 뒤에 새로 만든 세션은 은행을 다시 읽음
        self.cat = adaptive.catalog()
        self.prof = None
        self._reload()

    def _reload(self):
        """다른 창이나 터미널에서 바뀐 기록을 덮어쓰지 않게 프로필을 디스크에서 다시 읽음."""
        try:
            prof = adaptive.load_profile(self.user)
            prof["rounds"], prof["attempts"], prof["seed"]  # 필수 항목 확인
        except (ValueError, KeyError, TypeError, OSError) as error:
            raise SessionError("풀이 기록(profile.json)을 읽을 수 없습니다: %s" % error)
        self.prof = prof

    # 회차 찾기·만들기

    def folder(self, rid):
        return os.path.join(study.SUBMISSIONS_DIR, self.user, rid)

    def latest(self):
        return self.prof["rounds"][-1] if self.prof["rounds"] else None

    def _round(self, rid=None):
        rnd = self.latest() if rid is None else adaptive.find_round(self.prof, rid)
        if not rnd:
            raise SessionError("회차 %s 를 찾을 수 없습니다." % (rid or ""))
        return rnd

    def _start(self, rnd):
        self.prof["rounds"].append(rnd)
        adaptive.write_round(self.user, rnd, self.cat)
        adaptive.save_profile(self.prof)
        return rnd

    def ensure_round(self):
        """풀 회차가 없으면 만듦(처음이면 진단). (회차 | None, 새로 만들었는지) 반환.
        전 단원을 심화까지 끝내 더 낼 문항이 없으면 회차 자리에 None 을 돌려줌."""
        with self._lock:
            self._reload()
            rnd = self.latest()
            if rnd is None:
                return self._start(adaptive.build_diagnostic(self.prof, self.cat)), True
            if not rnd.get("completed_at"):
                try:  # 배점을 바꾸기 전에 만든 회차의 문제지(README.md)도 지금 배점으로 다시 씀. 답안지와 코드 파일은 덮어쓰지 않음
                    adaptive.write_round(self.user, rnd, self.cat)
                except OSError:  # 화면은 문제지를 읽지 않아서 못 고쳐도 이어 풀 수 있음
                    pass
                return rnd, False
            nxt = adaptive.build_round(self.prof, self.cat)
            if nxt is None:
                return None, False
            return self._start(nxt), True

    # 화면에 줄 모양

    def _keys(self, rnd):
        return [k for k in rnd["items"] if k in self.cat]  # 은행에서 사라진 문항은 건너뜀

    def quiz_problem(self, rid):
        """답안지(quiz.py)를 읽을 수 없으면 그 이유, 괜찮으면 None."""
        path = os.path.join(self.folder(rid), "quiz.py")
        if not os.path.isfile(path):
            return None
        try:
            return study.parse_quiz_answers(path)[1]
        except (OSError, ValueError) as error:  # 인코딩이 깨진 파일 등
            return "quiz.py 를 읽을 수 없습니다: %s" % error

    def _quiz_answers(self, rid):
        """답안지의 답. 읽을 수 없으면 오류를 올림. 빈 답으로 치면 저장할 때 나머지 답이 지워짐."""
        problem = self.quiz_problem(rid)
        if problem:
            raise SessionError("답안지를 읽을 수 없습니다. %s 답안지 복구를 먼저 해 주세요." % problem)
        path = os.path.join(self.folder(rid), "quiz.py")
        if not os.path.isfile(path):
            return {}
        answers, _ = study.parse_quiz_answers(path)
        return {k: (None if v is study.UNPARSED else v) for k, v in answers.items()}

    def repair_quiz(self, rid):
        """깨진 답안지를 quiz.py.bak 으로 보관하고, 건진 답만 남겨 새로 씀. 건진 답의 수를 돌려줌."""
        rnd = self._round(rid)
        path = os.path.join(self.folder(rnd["id"]), "quiz.py")
        names = {adaptive.fname_of(k): self.cat[k] for k in self._keys(rnd) if self.cat[k]["kind"] == "quiz"}
        saved = {}
        if os.path.isfile(path):
            shutil.copyfile(path, path + ".bak")
            with open(path, encoding="utf-8", errors="replace") as f:
                saved = salvage_quiz(f.read(), names)
        answers = {}
        for name, value in saved.items():
            if name in names:
                try:
                    answers[name] = clean_quiz_value(names[name]["type"], value)
                except (TypeError, ValueError):
                    pass
        with self._lock:
            self._write_quiz(rnd, answers)
        return sum(1 for v in answers.values() if v is not None)

    def _code_path(self, rid, name):
        return os.path.join(self.folder(rid), name + ".py")

    def _item_view(self, rnd, key, number, quiz_answers, points):
        """points 는 그 회차의 배점(adaptive.round_points)임."""
        it = self.cat[key]
        name = adaptive.fname_of(key)
        view = {
            "id": name, "key": key, "no": number, "unit": it["unit"], "unit_title": it["unit_title"],
            "kind": it["kind"], "type": it["type"], "level": it["level"], "points": points[key],
            "result": (rnd.get("results") or {}).get(key),  # None | ok | wrong | skipped. 채점한 뒤에만 값이 있음
            "retest": key in (rnd.get("retest") or []),
            "ref": (it["q"] if it["kind"] == "quiz" else it["spec"]).get("ref", []),  # 참고 자료(강의·과제 쪽수 등). 은행에 없으면 빈 목록임
        }
        if it["kind"] == "quiz":
            body, _ = adaptive.round_quiz(rnd, it["set"], it["q"])
            value = quiz_answers.get(name)
            if it["type"] != "choice" and value is not None and not isinstance(value, str):
                value = clean_text(value)  # 터미널 방식으로 따옴표 없이 적은 숫자 답(Q14 = 3)은 글자로 바꿔 보여 줌
            if isinstance(value, str):
                value = value.strip("\n")  # 삼중 따옴표로 적힌 답의 앞뒤 줄바꿈
            view.update(type_label=study.QTYPE_LABEL[it["type"]], title=study.QTYPE_LABEL[it["type"]],
                        body_md=body, answer=value, answered=value not in (None, "", []))
            if it["type"] == "choice":
                view["choices"] = choice_count(body)  # 0 이면 화면은 번호 입력칸을 보여 줌
                view["stem"], view["options"] = split_choices(body)  # 나누지 못하면 둘 다 비고, 화면은 본문 전체와 번호만 든 카드를 보여 줌
                view["multi"] = len(it["q"]["answer"]) > 1  # 복수 정답 문항은 본문에도 '모두 고르세요'가 있음(은행 검증)
        else:
            spec = it["spec"]
            starter = study.read_text(os.path.join(spec["dir"], "starter.py"))
            path = self._code_path(rnd["id"], name)
            source = study.read_text(path) if os.path.isfile(path) else starter
            view.update(type_label=study.TYPE_LABEL[it["type"]], title=spec["title"],
                        body_md=adaptive.problem_body(spec), starter=starter, answer=source,
                        answered=study.norm_out(source) != study.norm_out(starter),
                        examples=self._examples(spec))
        return view

    def _score(self, rnd, first=False):
        """회차 점수 "득점/100". 예전 회차는 옛 배점으로 저장돼 있어서 저장된 값 대신 지금 배점으로 다시 셈.
        first=True 면 그 회차의 첫 시도 기록으로, 아니면 문항별 마지막 결과(rnd["results"])로 셈."""
        points = adaptive.round_points(rnd["items"], self.cat)
        if first:
            ok = {a["item"] for a in self.prof["attempts"] if a["round"] == rnd["id"] and a["try"] == 1 and a["ok"]}
        else:
            ok = {key for key, state in (rnd.get("results") or {}).items() if state == "ok"}
        return "%d/%d" % (sum(p for key, p in points.items() if key in ok), sum(points.values()))

    def _round_summary(self, rnd):
        return {
            "id": rnd["id"], "title": adaptive.round_title(rnd), "kind": rnd["kind"],
            "size": len(self._keys(rnd)), "score": self._score(rnd) if rnd.get("score") else None,
            "first_score": self._score(rnd, first=True) if rnd.get("first_score") else None,
            "completed": bool(rnd.get("completed_at")), "avg_level": rnd.get("avg_level"),
            "size_reason": rnd.get("size_reason", ""), "unanswered": rnd.get("unanswered"),
            "graded": bool(rnd.get("results")),
        }

    def open_round(self, rid=None):
        """회차를 화면용 dict 로 돌려줌. items 는 문제지 순서. 답안지가 깨졌으면 SessionError."""
        rnd = self._round(rid)
        answers = self._quiz_answers(rnd["id"])
        view = self._round_summary(rnd)
        view["folder"] = self.folder(rnd["id"])
        points = adaptive.round_points(rnd["items"], self.cat)
        view["items"] = [self._item_view(rnd, k, i, answers, points) for i, k in enumerate(self._keys(rnd), 1)]
        return view

    def rounds(self):
        return [self._round_summary(r) for r in self.prof["rounds"]]

    # 답 저장 (자동 저장)

    def _find(self, rid, item_id):
        rnd = self._round(rid)
        for key in self._keys(rnd):
            if adaptive.fname_of(key) == item_id:
                return rnd, key, self.cat[key]
        raise SessionError("문항 %s 를 찾을 수 없습니다." % item_id)

    def set_answer(self, rid, item_id, value):
        """답을 파일에 바로 저장함. 채점·기록은 하지 않음."""
        rnd, key, it = self._find(rid, item_id)
        with self._lock:
            if it["kind"] == "code":
                text = clean_text(value or "")
                if text and not text.endswith("\n"):
                    text += "\n"
                path = self._code_path(rnd["id"], item_id)
                previous = study.read_text(path) if os.path.isfile(path) else None
                study.write_text(path, text)
                if previous != text:
                    self.collection.observe(rnd, it, text)
                return
            answers = self._quiz_answers(rnd["id"])
            previous = answers.get(item_id)
            try:
                answers[item_id] = clean_quiz_value(it["type"], value)
            except (TypeError, ValueError):
                raise SessionError("답 형식이 올바르지 않습니다: %r" % (value,))
            self._write_quiz(rnd, answers)
            if previous != answers[item_id]:
                self.collection.observe(rnd, it, answers[item_id])

    def _write_quiz(self, rnd, answers):
        lines = ["# %s 퀴즈 답안지입니다. 문제는 같은 폴더의 README.md 에 있습니다." % adaptive.round_title(rnd),
                 "# 객관식: 번호(복수 정답은 [1, 3]) / 출력 예측·단답: 문자열(여러 줄은 \"\"\" 사용) / 안 푼 문제는 None", ""]
        points = adaptive.round_points(rnd["items"], self.cat)
        for key in self._keys(rnd):
            it = self.cat[key]
            if it["kind"] != "quiz":
                continue
            name = adaptive.fname_of(key)
            lines.append("%s = %s  # %s · %s · %d점" % (
                name, literal(answers.get(name)), it["unit_title"], study.QTYPE_LABEL[it["type"]], points[key]))
        study.write_text(os.path.join(self.folder(rnd["id"]), "quiz.py"), "\n".join(lines) + "\n")

    def reset_item(self, rid, item_id):
        """코드 문제를 시작 코드로 되돌림."""
        rnd, key, it = self._find(rid, item_id)
        if it["kind"] != "code":
            raise SessionError("코드 문제만 되돌릴 수 있습니다.")
        starter = study.read_text(os.path.join(it["spec"]["dir"], "starter.py"))
        with self._lock:
            path = self._code_path(rnd["id"], item_id)
            previous = study.read_text(path) if os.path.isfile(path) else None
            study.write_text(self._code_path(rnd["id"], item_id), starter)
            if previous != starter:
                self.collection.observe(rnd, it, starter)
        return starter

    # 코드 실행 (예시만, 기록 없음)

    @staticmethod
    def _examples(spec):
        """'코드 실행'이 돌릴 테스트 수 = 문제 본문에 예시로 보이는 앞쪽 테스트(problem.json 의 examples)."""
        return max(1, min(int(spec.get("examples", 1)), len(spec["cases"])))

    def try_run(self, rid, item_id):
        """저장된 코드를 예시 테스트로만 돌려 봄(시험의 '실행하기'). 숙달 판정에는 반영하지 않음."""
        rnd, key, it = self._find(rid, item_id)
        if it["kind"] != "code":
            raise SessionError("코드 문제만 실행할 수 있습니다.")
        spec = it["spec"]
        path = self._code_path(rnd["id"], item_id)
        if not os.path.isfile(path):
            self.reset_item(rid, item_id)
        if spec["type"] == "fill":
            problem = study.check_fill(study.read_text(os.path.join(spec["dir"], "starter.py")), study.read_text(path))
            if problem:
                return {"message": problem, "cases": [], "ran": 0, "examples": self._examples(spec)}
        run = study.run_cases(spec, path, limit=self._examples(spec))
        message = run["fatal"] or ""
        if not message and run["timed_out"]:
            message = "시간 초과: %s초 안에 끝나지 않았습니다. 무한 루프가 없는지 확인하세요." % run["timeout"]
        if not message and run["out_of_memory"]:
            message = "메모리 초과: 메모리를 %dMB 넘게 썼습니다. 반복이 끝나지 않아 값이 계속 쌓이는 곳이 없는지 확인하세요." % study.MEMORY_LIMIT_MB
        cases = [{"ok": c["ok"], "input": c.get("input", ""), "want": c.get("want", ""), "got": c.get("got", ""),
                  "printed": c.get("printed", "")} for c in run["cases"]]
        return {"message": message, "cases": cases, "ran": len(cases), "examples": self._examples(spec)}

    # 채점 · 기록 · 다음 회차

    def pending(self, rid=None):
        """제출 확인 대화상자용: 아직 안 푼 문항 번호와 전체 문항 수."""
        view = self.open_round(rid)
        return {"total": len(view["items"]), "blank": [it["no"] for it in view["items"] if not it["answered"]]}

    def grade(self, rid=None, finalize=False):
        """회차를 채점하고 첫 시도를 기록함. 다 풀었으면 회차를 끝내고 다음 회차를 만듦.
        finalize=True 면 시험처럼 미응답을 오답으로 확정함(화면의 '회차 제출').
        아무것도 풀지 않았으면 기록하지 않고 untouched=True 로 돌려줌.
        답안지가 깨져 있으면 아무것도 기록하지 않고 SessionError."""
        with self._lock:
            self._reload()
        rnd = self._round(rid)
        self._quiz_answers(rnd["id"])  # 깨진 답안지를 '전부 오답'으로 기록하지 않음
        snapshot = self.collection.before_grade(self, rnd)
        items = adaptive.grade_round(self.user, rnd, self.cat)  # 코드 실행은 오래 걸려서 잠금 밖에서 함
        untouched = all(it["state"] == "blank" for it in items) and not rnd.get("results")
        if untouched and not finalize:
            return self._result(rnd, items, untouched=True)
        with self._lock:
            try:
                attempts = len(self.prof["attempts"])
                adaptive.record(self.prof, rnd, items, finalize=finalize)
                completed_now, next_id = False, None
                if not rnd.get("completed_at") and rnd["unanswered"] == 0:
                    rnd["completed_at"] = adaptive.now()
                    rnd["first_score"] = self._score(rnd, first=True)  # 다음 회차 크기는 이 점수로 정함. 화면의 첫 제출 점수와 같은 값이고, 나중에 고쳐서 다시 채점해도 바꾸지 않음
                    completed_now = True
                    if rnd is self.latest():
                        nxt = adaptive.build_round(self.prof, self.cat)
                        if nxt:
                            self.prof["rounds"].append(nxt)
                            adaptive.write_round(self.user, nxt, self.cat)
                            next_id = nxt["id"]
                adaptive.save_profile(self.prof)
            except OSError as error:
                self._reload()  # 저장하지 못한 채점 결과를 메모리에 두면 해설이 열리고, 그 뒤의 다시 채점이 첫 제출로 기록됨
                raise SessionError("채점 결과를 저장하지 못했습니다. 기록은 바뀌지 않았으니 잠시 뒤 다시 눌러 주세요.\n%s" % error)
            self.collection.after_grade(self, rnd, items, snapshot)
            if any(not attempt.get("skipped") for attempt in self.prof["attempts"][attempts:]):
                self.collection.mark_graded()
        return self._result(rnd, items, completed_now=completed_now, next_round=next_id)

    def _result(self, rnd, items, untouched=False, completed_now=False, next_round=None):
        earned, total, ratio = study.totals(items)
        states = adaptive.all_states(self.prof, self.cat)
        return {
            "round": self._round_summary(rnd), "items": items, "earned": earned, "total": total, "ratio": ratio,
            "unanswered": sum(1 for it in items if it["state"] == "blank"),
            "untouched": untouched, "completed": bool(rnd.get("completed_at")), "completed_now": completed_now,
            "next_round": next_round, "verdicts": adaptive.round_verdicts(rnd, states, self.cat),
            "readiness": adaptive.readiness(states),
        }

    # 해설

    def explain(self, rid, item_id):
        """정답·해설. 같은 단원의 남은 문항을 해설 없이 첫 시도로 풀도록 회차를 제출한 뒤에만 돌려줌.
        explain 은 퀴즈면 한 문단의 글(인라인 코드만), 코드 문제면 마크다운 문서임(markdown=True)."""
        rnd, key, it = self._find(rid, item_id)
        if not rnd.get("completed_at"):
            raise SessionError("회차를 제출한 뒤에 해설을 볼 수 있습니다.")
        if it["kind"] == "quiz":
            _, q = adaptive.round_quiz(rnd, it["set"], it["q"])
            return {"kind": "quiz", "answer": answer_text(q), "explain": q.get("explain", ""), "markdown": False, "solution": ""}
        secrets, pid = it["set"]["secrets"], it["spec"]["id"]
        return {"kind": "code", "answer": "", "explain": secrets.get(pid + "/explain.md", "").strip(), "markdown": True,
                "solution": secrets.get(pid + "/solution.py", "").rstrip("\n")}

    # 오답 노트

    def wrong_notes(self):
        """첫 시도에 틀린(미응답 포함) 적이 있는 문항을 단원별로 묶음. 단원은 차시 순, 단원 안에서는 최근에 틀린 것이 위.
        round·at·skipped 는 마지막으로 틀린 첫 시도의 값이고 completed 는 그 회차를 끝냈는가임.
        그 뒤에 다른 회차의 첫 시도나 그 회차의 다시 채점에서 맞혔으면 fixed 임. 앞 회차를 다시 채점해 맞힌 것은 넣지 않음.
        은행에서 빠진 문항은 건너뜀."""
        order = {rnd["id"]: n for n, rnd in enumerate(self.prof["rounds"])}
        notes, place, points = {}, {}, {}  # points 는 회차별 배점
        for n, a in enumerate(self.prof["attempts"]):  # 기록은 채점한 순서로 쌓임
            key = a["item"]
            if key not in self.cat:
                continue
            if a["try"] == 1 and not a["ok"]:
                it, rnd = self.cat[key], self.prof["rounds"][order[a["round"]]]
                labels = study.QTYPE_LABEL if it["kind"] == "quiz" else study.TYPE_LABEL
                if rnd["id"] not in points:
                    points[rnd["id"]] = adaptive.round_points(rnd["items"], self.cat)
                notes[key] = {
                    "key": key, "id": adaptive.fname_of(key), "type_label": labels[it["type"]], "level": it["level"], "points": points[rnd["id"]][key],
                    "round": a["round"], "round_title": adaptive.round_title(rnd), "completed": bool(rnd.get("completed_at")), "at": a["at"],
                    "skipped": bool(a.get("skipped")), "wrong_count": notes[key]["wrong_count"] + 1 if key in notes else 1, "fixed": False,
                }
                place[key] = (a["at"], order[a["round"]], -n)  # 시각이 같으면 뒤 회차가 먼저, 같이 채점한 문항은 문제지 순서
            elif a["ok"] and key in notes and (a["try"] == 1 or a["round"] == notes[key]["round"]):
                notes[key]["fixed"] = True
        units = {}
        for note in sorted(notes.values(), key=lambda note: place[note["key"]], reverse=True):
            units.setdefault(self.cat[note["key"]]["unit"], []).append(note)
        return [{"unit": unit, "title": adaptive.cat_unit_title(self.cat, unit), "items": items}
                for unit, items in sorted(units.items(), key=lambda pair: study.natural_key(pair[0]))]

    def wrong_item(self, rid, item_id):
        """오답 노트에서 고른 문항을 open_round 의 문항 모양으로 돌려줌. 내 답은 그 회차에 적은 답임. 답안지가 깨졌으면 SessionError."""
        rnd, key, _ = self._find(rid, item_id)
        return self._item_view(rnd, key, self._keys(rnd).index(key) + 1, self._quiz_answers(rnd["id"]),
                               adaptive.round_points(rnd["items"], self.cat))

    # 현황

    def _unit_views(self, states):
        """단원 상태(adaptive.unit_state)를 단원 띠에 쓰는 모양으로 바꿈."""
        priority = adaptive.unit_priority()
        return [{
            "unit": st["unit"], "title": adaptive.cat_unit_title(self.cat, st["unit"]), "level": st["level"],
            "label": adaptive.state_label(st), "accuracy": st["accuracy"], "attempted": st["attempted"],
            "mastered": st["mastered"], "done": st["done"], "tested": st["tested"], "retry": st["retry"],
            "score": adaptive.unit_score(st), "priority": priority.get(st["unit"], 1.0),
        } for st in states]

    def overview(self):
        states = adaptive.all_states(self.prof, self.cat)
        units = self._unit_views(states)
        latest = self.latest()
        hint = None
        if self.prof["rounds"] and not all(st["mastered"] for st in states):
            size, reason = adaptive.round_size(self.prof, states)
            focus = [st["unit"] for st in adaptive.rank_units(states) if not st["mastered"]][:adaptive.FOCUS_UNITS]
            hint = {"size": size, "reason": reason, "focus": focus}
        return {
            "user": self.user, "readiness": adaptive.readiness(states),
            "mastered": sum(1 for st in states if st["mastered"]), "total_units": len(states),
            "all_mastered": bool(states) and all(st["mastered"] for st in states),
            "units": units, "weak_tags": adaptive.weak_tags(self.prof, self.cat),
            "rounds": self.rounds(), "attempts": len(adaptive.first_attempts(self.prof)),
            "current": self._round_summary(latest) if latest and not latest.get("completed_at") else None,
            "next_hint": hint,
        }

    def team(self):
        """팀 현황: 풀이 기록(profile.json)이 있는 사람마다 요약 하나, 준비도가 높은 순. 읽을 수 없는 기록은 건너뜀.
        내 것은 이 컴퓨터의 기록이고, 다른 사람 것은 문제 받기 때 받은 main 의 기록임."""
        rows = []
        for user in adaptive.users_with_profile():
            try:
                row = adaptive.user_summary(user, self.cat)
                row["last"] = str(row["last"])[:10] if row["last"] else ""
            except (ValueError, KeyError, TypeError, OSError):
                continue
            row["me"] = user == self.user
            row["units"] = self._unit_views(row.pop("states").values())
            rows.append(row)
        rows.sort(key=lambda row: (-row["readiness"], -row["mastered"], row["user"]))
        return rows
