import numpy as np
import torch
from experiments.michae18.constants import Trainconfig

# 혼동 행렬을 통해 오답 예측 분석하기
def analyze_wrong_predictions(
        probabilities,
        targets,
        threshold = Trainconfig.prediction_threshold
):
    # Tensor -> numpy 변경, 평탄화
    actual = targets.detach().cpu().numpy().reshape(-1)
    probabilities = np.asarray(probabilities).reshape(-1)

    # 개수 같은 지?
    assert len(actual) == len(probabilities)

    # 모델의 정오답 예측하기 (0.5 이상)
    predicted = (probabilities >= threshold).astype(int)

    # 실제 오답
    wrong_mask = actual == 0

    # 실제 오답이면서 모델도 오답(TN)
    tn_mask = wrong_mask & (predicted == 0)

    # 실제 오답이면서 모델은 정답 예측(FP)
    fp_mask = wrong_mask & (predicted == 1)

    # 건수 확인
    wrong_count = wrong_mask.sum()
    tn_count = tn_mask.sum()
    fp_count = fp_mask.sum()

    # 전체 데이터 중 모델이 오답으로 예측한 건수
    predicted_wrong_count = (predicted == 0).sum()

    print("\n=== Error Analysis ===")
    print("전체 데이터:", len(actual))
    print("모델이 오답으로 예측한 건수:", predicted_wrong_count)
    print("실제 오답:", wrong_count)
    print("모델도 오답으로 예측(TN):", tn_count)
    print("모델은 정답으로 예측(FP):", fp_count)

    # 전체 오답 중 오답 맞춘 것 비율 확인
    if wrong_count > 0 :
        Detection_Rate = tn_count / wrong_count
        print(f'실제 오답 탐지율: {Detection_Rate:.2f}')

    # tn + fp의 개수가 같은 지?
    assert tn_count + fp_count == wrong_count

    # FP에 해당하는 index 추출하기 
    # 예시 
    # fp_mask = [False, True, False, True, False]
    # 반환 값 : fp_indices = [1, 3]
    fp_indices = np.flatnonzero(fp_mask)

    return fp_indices


# 과거 문제와 현재 문제의 동일 개념 정답률 확인
def calculate_concept_accuracy(inputs, index):

    # 1. 실제 과거 풀이 횟수 확인 (padding 제외하기)
    length = inputs['lengths'][index].item()

    if length == 0:
        return None

    # 2. 과거 문제 개념 (padding 제외하기) (문제 플이 수 , 개념 수 )
    history_concept = inputs['concepts'][index, : length]
    print("history_concept:", history_concept.shape)
    
    # 3. 과거 문제 정오답 (padding 제외하기) 
    histoty_results = inputs['results'][index, : length]
    print("histoty_results:", histoty_results.shape)

    # 4. 현재 문제 개념 (padding 제외하기) (개념 수,)
    query_concepts = inputs['query_concepts'][index]
    print("query_concepts:", query_concepts.shape)


    # 5. 브로드캐스팅을 통해 과거와 현재 문제의 공통 개념 확인
    # 개념 축을 기준으로 확인하기
    matched_mask = (
        (history_concept > 0) & (query_concepts > 0)
    ).any(dim = -1)

    # 6. 동일 개념 풀이 횟수
    matched_count = matched_mask.sum().item()

    if matched_count == 0:
        return None

    # 7. 현재 문제와 개념이 겹치는 과거 문제들의 정오답 추출
    matched_results = histoty_results[matched_mask]

    # 8. 동일 개념 정답 횟수만 추출 (0,1)
    correct_count = matched_results.sum().item()

    # 9. 동일 개념의 과거 문제들 정답률(정답 / 동일 개념 문제 수)
    concept_accuracy = correct_count / matched_count

    return {
        'history_length': length,
        "matched_count": matched_count,
        "correct_count": correct_count,
        "concept_accuracy": concept_accuracy
    }

def analyze_fp_case(
        fp_indices,
        probabilities,
        inputs,
        event_ids,
        threshold = Trainconfig.prediction_threshold
):
    print("전달받은 FP indices:", fp_indices)
    print("전달받은 FP 개수:", len(fp_indices))
    
    if len(fp_indices) == 0:
        print('FP 사례가 없습니다')
        return None

    # 예측 확률이 높은 순으로 정렬하기
    sorted_indices = sorted(
        fp_indices,
        key=lambda index: probabilities[index],
        reverse=True
    )


    for index in sorted_indices:
        result = calculate_concept_accuracy(
            inputs,
            index
        )

        # 동일 개념 없으면 넘어감
        if result is None:
            continue

        # 모델의 예측
        model_probability = probabilities[index]
        # 동일 개념의 예측
        baseline_probability = result['concept_accuracy']

        # 두 방식의 정오답 판단
        model_prediction = int(
            model_probability >= threshold
        )

        baseline_prediction = int(
            baseline_probability >= threshold
        )

        # 동일한 판단인지 비교
        same_prediction = (
            model_prediction == baseline_prediction
        )


        print("\n=== FP Case Analysis ===")
        print("Index:", index)
        print("Event ID:", event_ids[index])
        print("실제 정오답: 0")
        print(f"LSTM 정답 확률: {model_probability:.2%}")
        print("과거 풀이 수:", result["history_length"])
        print("동일 개념 풀이 수:", result["matched_count"])
        print("동일 개념 정답 수:", result["correct_count"])
        print(f"과거 개념 정답률: {baseline_probability:.2%}")
        print("LSTM 예측:", model_prediction)
        print("Baseline 예측:", baseline_prediction)
        print("동일한 판단:", same_prediction)

        return {
            "event_id": event_ids[index],
            "index": index,
            "model_probability": float(model_probability),
            "baseline_probability": baseline_probability,
            "same_prediction": same_prediction,
            **result
        }

    print("비교 가능한 과거 개념 이력이 없습니다.")
    return None