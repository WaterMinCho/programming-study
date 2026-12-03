"""응용 14차시의 패치 격자에서 시작 좌표를 구하는 실습임."""


def patch_starts(height, width, size):
    """정사각형 패치의 시작 (행, 열)을 왼쪽 위부터 줄마다 반환함.

    size는 양의 정수이고 높이와 너비는 0 이상인 size의 배수임.
    """
    raise NotImplementedError("patch_starts 함수 본문을 작성하세요.")


def check_solution():
    cases = [
        ("사진 전체가 패치 한 개", 4, 4, 4, [(0, 0)]),
        ("한 줄에 패치 세 개", 2, 6, 2, [(0, 0), (0, 2), (0, 4)]),
        ("세로로 긴 사진", 6, 4, 2,
         [(0, 0), (0, 2), (2, 0), (2, 2), (4, 0), (4, 2)]),
        ("한 픽셀씩 나누기", 2, 2, 1, [(0, 0), (0, 1), (1, 0), (1, 1)]),
        ("높이가 0인 입력", 0, 4, 2, []),
        ("너비가 0인 입력", 4, 0, 2, []),
    ]
    passed = 0
    for name, height, width, size, expected in cases:
        actual = patch_starts(height, width, size)
        if actual == expected:
            passed += 1
            print(f"[통과] {name}")
        else:
            print(f"[다시 확인] {name}\n  기대한 결과 {expected!r}\n  내 결과     {actual!r}")
    print(f"총 {len(cases)}개 중 {passed}개를 통과했습니다.")
    return passed == len(cases)


if __name__ == "__main__":
    try:
        correct = check_solution()
    except NotImplementedError as error:
        raise SystemExit(str(error))
    raise SystemExit(0 if correct else 1)
