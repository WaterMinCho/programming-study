"""응용 13차시 SSD 점수 필터 함수 작성 실습임."""


def select_detections(boxes, labels, scores, cutoff):
    """같은 위치의 상자, 라벨, 점수를 묶어 기준을 넘은 검출만 순서대로 반환함."""
    raise NotImplementedError("select_detections 함수 본문을 작성하세요.")


def check_solution():
    boxes = [(2, 1, 4, 3), (7, 6, 8, 9), (3, 2, 5, 4), (1, 0, 6, 7)]
    labels = [2, 8, 5, 8]
    scores = [0.81, 0.72, 0.95, 0.81]
    cases = [
        ("같은 점수는 제외", boxes, labels, scores, 0.81,
         [((3, 2, 5, 4), 5, 0.95)]),
        ("같은 점수의 두 상자와 원래 순서", boxes, labels, scores, 0.75,
         [((2, 1, 4, 3), 2, 0.81), ((3, 2, 5, 4), 5, 0.95), ((1, 0, 6, 7), 8, 0.81)]),
        ("통과한 후보 없음", boxes, labels, scores, 0.99, []),
        ("입력부터 빈 검출", [], [], [], 0.4, []),
        ("기준값 0과 점수 1", boxes[:2], labels[:2], [0.0, 1.0], 0.0,
         [((7, 6, 8, 9), 8, 1.0)]),
    ]
    passed = 0
    for name, case_boxes, case_labels, case_scores, cutoff, expected in cases:
        result = select_detections(case_boxes.copy(), case_labels.copy(), case_scores.copy(), cutoff)
        if result == expected:
            print(f"[통과] {name}")
            passed += 1
        else:
            print(f"[다시 확인] {name}\n  기대한 결과 {expected!r}\n  내 결과     {result!r}")
    print(f"총 {len(cases)}개 중 {passed}개를 통과했습니다.")
    return passed == len(cases)


if __name__ == "__main__":
    try:
        correct = check_solution()
    except NotImplementedError as error:
        raise SystemExit(str(error))
    raise SystemExit(0 if correct else 1)
