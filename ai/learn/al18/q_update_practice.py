"""응용 15차시의 Q-learning 규칙으로 Q 표의 한 칸을 고치는 실습임."""
import math


def update_q(table, state, action, reward, next_state, done, alpha, gamma):
    """table[state][action]을 TD 목표 쪽으로 alpha만큼 고치고 고친 값을 반환함.

    done이 True면 목표는 reward이고, 아니면 reward + gamma × max(table[next_state])임.
    """
    raise NotImplementedError("update_q 함수 본문을 작성하세요.")


def check_solution():
    cases = [
        ("에피소드가 이어지는 스텝", [[0.0, 0.0], [0.5, 1.0]], (0, 1, 0.0, 1, False, 0.5, 0.9), 0.45),
        ("에피소드가 끝난 스텝", [[0.2, 0.0], [3.0, 3.0]], (0, 0, 1.0, 1, True, 0.5, 0.9), 0.6),
        ("학습률이 1", [[0.0, 0.0], [2.0, 0.0]], (0, 0, 1.0, 1, False, 1.0, 0.5), 2.0),
        ("학습률이 0", [[0.3, 0.0], [5.0, 5.0]], (0, 0, 1.0, 1, False, 0.0, 0.9), 0.3),
        ("음수 보상", [[0.0], [0.0]], (0, 0, -1.0, 1, False, 0.1, 0.99), -0.1),
        ("같은 상태로 돌아오는 스텝", [[1.0, 3.0]], (0, 0, 0.0, 0, False, 0.5, 0.5), 1.25),
    ]
    passed = 0
    for name, table, args, expected in cases:
        before = [row[:] for row in table]
        actual = update_q(table, *args)
        state, action = args[0], args[1]
        others_kept = all(table[r][c] == before[r][c] for r in range(len(table))
                          for c in range(len(table[r])) if (r, c) != (state, action))
        if (isinstance(actual, (int, float)) and math.isclose(actual, expected, abs_tol=1e-9)
                and math.isclose(table[state][action], expected, abs_tol=1e-9) and others_kept):
            passed += 1
            print(f"[통과] {name}")
        else:
            print(f"[다시 확인] {name}\n  기대한 값 {expected!r}\n  내 반환값 {actual!r}, 고친 표 {table!r}")
    print(f"총 {len(cases)}개 중 {passed}개를 통과했습니다.")
    return passed == len(cases)


if __name__ == "__main__":
    try:
        correct = check_solution()
    except NotImplementedError as error:
        raise SystemExit(str(error))
    raise SystemExit(0 if correct else 1)
