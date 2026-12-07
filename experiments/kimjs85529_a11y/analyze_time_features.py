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
        f"gap_log 중앙값: {median_log:.9f}"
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