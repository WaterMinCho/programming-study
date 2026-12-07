# -*- coding: utf-8 -*-
"""개발 PR 제목과 담당 이슈 연결 줄을 신뢰한 기본 브랜치의 규칙으로 확인함."""
import os
import re
import sys
import json
import subprocess

REPO = "WaterMinCho/programming-study"
PATTERN = r"(?:feat|fix|docs|refactor|test|chore|style|perf|build|ci)(?:\([A-Za-z0-9_./-]+\))?: \S[^\r\n]*"
ISSUE_LINE = (r"(?im)^[ \t>*-]*(?:Refs|Closes)[ \t]*:?[ \t]*"
              r"(?:https://github\.com/" + re.escape(REPO) + r"/issues/|(?:" + re.escape(REPO) + r")?#)([1-9][0-9]*)\b")
TITLE_HELP = "종류(범위): 변경 내용 형식으로 수정해 주세요."
ISSUE_HELP = "모델 폴더를 바꾼 PR은 본문에 Refs %s#이슈번호 줄이 필요합니다." % REPO
OWNER = REPO.split("/")[0]
COMMON = "experiments/common/"
COMMON_HELP = "experiments/common 은 운영자만 고칩니다. 바꿀 내용은 본인 폴더에 두고 운영자에게 알려 주세요."


def valid(title):
    return isinstance(title, str) and len(title) <= 120 and re.fullmatch(PATTERN, title) is not None


def issue_numbers(body):
    """PR 본문에서 줄 맨 앞의 Refs·Closes 뒤에 적은 이 저장소 이슈 번호를 찾음."""
    return [int(number) for number in re.findall(ISSUE_LINE, body or "")]


def needs_issue(files):
    """모델 폴더(experiments/)의 파일을 바꾼 PR만 담당 이슈 연결을 확인함."""
    return any(path.startswith("experiments/") for path in files)


def touches_common(author, files):
    """세 모델이 같이 쓰는 공통 코드는 저장소 소유자의 PR 에서만 바꿈. 작성자를 모르면 막지 않음."""
    return bool(author) and author.lower() != OWNER.lower() and any(path.startswith(COMMON) for path in files)


def api(path, *args):
    return subprocess.run(["gh", "api", "repos/%s/%s" % (REPO, path), *args],
                          capture_output=True, text=True, timeout=30)


def changed_files(number):
    done = api("pulls/%s/files" % number, "--paginate", "--jq", ".[].filename")
    return done.stdout.split("\n") if done.returncode == 0 else None


def is_issue(number):
    """이슈면 True, PR 번호이거나 없는 번호면 False, 조회하지 못하면 None 을 돌려줌."""
    done = api("issues/%d" % number)
    if done.returncode == 0:
        return "pull_request" not in json.loads(done.stdout)
    return False if "HTTP 404" in done.stderr or "HTTP 410" in done.stderr else None


def body_problem(number, body, author=""):
    """바뀐 파일을 보고 막을 까닭을 돌려줌. 막을 것이 없거나 파일 목록을 조회하지 못하면 None 임."""
    if not re.fullmatch(r"[1-9][0-9]*", number or ""):
        return None
    files = changed_files(number)
    if files is None:
        return None
    if touches_common(author, files):
        return COMMON_HELP
    if needs_issue(files) and not any(is_issue(found) is not False for found in issue_numbers(body)):
        return ISSUE_HELP
    return None


def linked(number, body):
    """모델 폴더를 바꾸지 않았거나 본문이 실제 이슈를 가리키면 통과임. 조회 실패로는 막지 않음."""
    return body_problem(number, body) != ISSUE_HELP


def main():
    title = os.environ.get("PR_TITLE", "")
    problem = None if valid(title) else TITLE_HELP
    if problem is None:
        problem = body_problem(os.environ.get("PR_NUMBER", ""), os.environ.get("PR_BODY", ""),
                               os.environ.get("PR_AUTHOR", ""))
    if "--publish-status" in sys.argv:
        sha = os.environ.get("PR_HEAD_SHA", "")
        if not re.fullmatch(r"[0-9a-f]{40}", sha):
            return 1
        payload = {"state": "failure" if problem else "success", "context": "PR 제목",
                   "description": problem or "제목 형식과 담당 이슈 연결 통과"}
        subprocess.run(["gh", "api", "repos/%s/statuses/%s" % (REPO, sha), "--method", "POST", "--input", "-"],
                       input=json.dumps(payload), text=True, capture_output=True, check=True, timeout=20)
    if problem is None:
        print("PR 제목 형식과 담당 이슈 연결을 확인했습니다.")
        return 0
    if problem == TITLE_HELP:
        print("PR 제목은 docs(model): 공통 입력 확인처럼 종류(범위): 변경 내용으로 적어 주세요.", file=sys.stderr)
    elif problem == COMMON_HELP:
        print(COMMON_HELP, file=sys.stderr)
    else:
        print("PR 본문에 Refs %s#119처럼 담당 이슈를 가리키는 줄을 넣어 주세요." % REPO, file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
