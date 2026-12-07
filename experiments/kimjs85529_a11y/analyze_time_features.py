import torch

from experiments.common.conditions import Conditions
from experiments.common.data import load_split
from experiments.kimjs85529_a11y.model import (
    make_model_inputs,
)


def analyze_split(conditions, split, expected_count):

    # 공통 데이터 로딩
    data = load_split(conditions, split)
    raw = data["inputs"]

    # 실제 모델에서 사용하는 시간 특성 생성
    inputs = make_model_inputs(raw, "cpu")
    features = inputs["time_features"]

    # 시간 특성 검증
    assert features.ndim == 2
    assert features.shape[1] == 2
    assert len(features) == expected_count
    assert torch.isfinite(features).all().item()

    # 시간 특성 분리
    gap_log = features[:, 0]
    gap_known = features[:, 1]

    assert (
        (gap_known == 0) | (gap_known == 1)
    ).all().item()

    # 시간 확인 여부 집계
    total_count = len(features)

    known_mask = gap_known == 1.0
    unknown_mask = gap_known == 0.0

    known_count = int(
        known_mask.sum().item()
    )

    unknown_count = total_count - known_count

    known_ratio = known_count / total_count * 100

    print(f"\n===== {split.upper()} =====")

    print("전체 데이터 수:", total_count)
    print("시간 특성 Shape:", tuple(features.shape))
    print("시간 특성 dtype:", features.dtype)

    print("시간 확인 가능:", known_count)
    print("시간 미확인:", unknown_count)

    print(
        f"gap_known=1 비율: {known_ratio:.6f}%"
    )

    # ==================================================
    # 추가 검증: 시간 미확인 원인 구분
    # ==================================================

    # 공통 입력의 개념 및 시간 확인 여부
    query_concepts = torch.as_tensor(
        raw["query_concepts"],
        dtype=torch.float32,
    )

    query_gap_known = torch.as_tensor(
        raw["query_gap_known"],
        dtype=torch.bool,
    )

    # 공통 입력 형상 검증
    assert query_concepts.ndim == 2
    assert query_gap_known.ndim == 2
    assert query_concepts.shape == query_gap_known.shape
    assert query_concepts.shape[0] == total_count
    assert query_concepts.shape[1] >= 2

    # 등록 개념(인덱스 2 이상)의 시간 확인 여부
    raw_registered_known_mask = (
        query_gap_known[:, 2:]
    ).any(dim=1)

    # UNK(인덱스 1)의 시간 확인 여부
    raw_unk_known_mask = query_gap_known[:, 1]

    # PAD(인덱스 0)의 시간 확인 여부
    pad_known_mask = query_gap_known[:, 0]

    # 공통 입력의 시간 확인 여부와
    # 현재 문제에 포함된 개념을 함께 고려
    valid_known = (
        (query_concepts == 1)
        & query_gap_known
    )

    # 현재 문제의 등록 개념 중 시간이 확인된 행
    registered_known_mask = (
        valid_known[:, 2:]
    ).any(dim=1)

    # 현재 문제의 UNK 개념 시간이 확인된 행
    unk_known_mask = valid_known[:, 1]

    # 모델에서 시간이 미확인되었지만
    # UNK 개념의 시간은 확인된 행
    unk_only_mask = (
        unknown_mask
        & unk_known_mask
        & ~registered_known_mask
    )

    # 등록 개념과 UNK 개념 모두
    # 시간 정보가 확인되지 않는 행
    no_known_time_mask = (
        unknown_mask
        & ~unk_known_mask
        & ~registered_known_mask
    )

    # 각 항목 집계
    raw_registered_known_count = int(
        raw_registered_known_mask.sum().item()
    )

    raw_unk_known_count = int(
        raw_unk_known_mask.sum().item()
    )

    raw_unk_only_count = int(
        (
            raw_unk_known_mask
            & ~raw_registered_known_mask
        ).sum().item()
    )

    pad_known_count = int(
        pad_known_mask.sum().item()
    )

    registered_known_count = int(
        registered_known_mask.sum().item()
    )

    unk_known_count = int(
        unk_known_mask.sum().item()
    )

    unk_only_count = int(
        unk_only_mask.sum().item()
    )

    no_known_time_count = int(
        no_known_time_mask.sum().item()
    )

    # 공통 입력과 실제 모델 시간 특성의 일치 확인
    assert torch.equal(
        registered_known_mask,
        known_mask,
    ), "등록 개념의 시간 확인 결과와 모델 입력 불일치"

    # 시간 미확인 행이 두 경우로 정확히 분리되는지 확인
    assert (
        unk_only_count + no_known_time_count
        == unknown_count
    ), "시간 미확인 행 분류 결과 불일치"

    print("\n--- 공통 입력 시간 확인 ---")

    print(
        "등록 개념 칸에 True가 있는 행:",
        raw_registered_known_count,
    )

    print(
        "UNK 칸에 True가 있는 행:",
        raw_unk_known_count,
    )

    print(
        "UNK 칸에만 True가 있는 행(PAD 제외):",
        raw_unk_only_count,
    )

    print(
        "PAD 칸에 True가 있는 행:",
        pad_known_count,
    )

    print("\n--- 모델 시간 특성 기준 분류 ---")

    print(
        "등록 개념의 시간 확인:",
        registered_known_count,
    )

    print(
        "UNK 개념의 시간 확인(중복 포함):",
        unk_known_count,
    )

    print(
        "gap_known=0 전체:",
        unknown_count,
    )

    print(
        "  1. 관련 개념의 시간 정보 미확인:",
        no_known_time_count,
    )

    print(
        "  2. UNK 개념에만 시간이 있어 제외:",
        unk_only_count,
    )

    print(
        "시간 미확인 분류 합계:",
        no_known_time_count + unk_only_count,
    )

    print(
        "전체 행 분류 합계:",
        registered_known_count
        + no_known_time_count
        + unk_only_count,
    )

    # 시간 미확인 행 내부의 비율
    if unknown_count > 0:

        no_known_time_ratio = (
            no_known_time_count
            / unknown_count
            * 100
        )

        unk_only_ratio = (
            unk_only_count
            / unknown_count
            * 100
        )

        print(
            f"시간 미확인 중 시각 미확인 비율: "
            f"{no_known_time_ratio:.6f}%"
        )

        print(
            f"시간 미확인 중 UNK 제외 비율: "
            f"{unk_only_ratio:.6f}%"
        )

    print("시간 미확인 원인 분류 검증 PASS")

    # ==================================================
    # 기존 시간 특성 통계 분석
    # ==================================================

    # 시간이 확인된 데이터가 없는 경우
    if known_count == 0:

        print("gap_log 중앙값: 계산 불가")
        print("gap_log 최댓값: 계산 불가")

        return

    # 확인된 시간 특성만 선택
    known_gap_log = gap_log[known_mask]

    median_log = torch.quantile(
        known_gap_log,
        0.5,
    ).item()

    max_log = known_gap_log.max().item()

    print(
        f"\ngap_log 중앙값: {median_log:.9f}"
    )

    print(
        f"gap_log 최댓값: {max_log:.9f}"
    )

    # 로그 변환된 풀이 간격을 초 단위로 복원
    gap_seconds = torch.expm1(
        known_gap_log.to(torch.float64)
    ) * 86400.0

    median_seconds = torch.quantile(
        gap_seconds,
        0.5,
    ).item()

    max_seconds = gap_seconds.max().item()

    print(
        f"풀이 간격 중앙값: {median_seconds:.6f}초"
    )

    print(
        f"풀이 간격 최댓값: {max_seconds:.6f}초"
    )

    print(
        f"풀이 간격 중앙값(일): "
        f"{median_seconds / 86400.0:.6f}일"
    )

    print(
        f"풀이 간격 최댓값(일): "
        f"{max_seconds / 86400.0:.6f}일"
    )


def main():

    # 문제 번호 가리기를 적용하지 않은 원래 데이터 분석
    conditions = Conditions(
        seed=42,
        course="intro",
        hide_rate=0.0,
    )

    print("===== 풀이 간격 특성 분석 =====")

    print("데이터셋:", conditions.dataset)
    print("Track:", conditions.track)
    print("Course:", conditions.course)
    print("Seed:", conditions.seed)
    print("Hide Rate:", conditions.hide_rate)

    analyze_split(
        conditions,
        "train",
        expected_count=3647,
    )

    analyze_split(
        conditions,
        "validation",
        expected_count=646,
    )

    print("\n시간 특성 분석 완료")


if __name__ == "__main__":

    main()