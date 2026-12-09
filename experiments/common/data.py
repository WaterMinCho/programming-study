"""공통 자료에서 한 구간을 읽어 과정을 거르고 모델 입력 배열로 바꿈."""
from learning_server.input_example import batch, hide_questions, load


def load_split(conditions, split):
    """구간 하나를 읽어 입력 배열(inputs), 정답(targets), 풀이 ID(event_ids), 가명(participants), 번호표(vocabulary)를 돌려줌.
    가명은 같은 사람 안 ROC-AUC 를 셀 때만 쓰고 출력하지 않음.
    과정을 거르면 그 과정의 행만 남기고, 한 행도 남지 않으면 전체로 바꾸지 않고 멈춤.
    학습 구간은 hide_rate 비율만큼 문제 번호를 <UNK> 로 가림. 검증·평가 구간은 가리지 않음.
    검증·평가 구간의 문제가 대부분 번호표에 없어서, 학습 때도 문제 번호 없이 맞히는 꼴을 배우게 하려는 것임."""
    if not 0 <= conditions.hide_rate <= 1:
        raise ValueError("--hide-rate 는 0 이상 1 이하로 지정해 주세요.")
    rows, vocabulary = load(str(conditions.dataset), conditions.track, split)
    if conditions.course != "all":
        rows = [row for row in rows if row.get("course") == conditions.course]
    if not rows:
        raise ValueError("%s 구간에 %s 과정의 행이 없습니다." % (split, conditions.course))
    if split == "train" and conditions.hide_rate > 0:
        rows = hide_questions(rows, vocabulary, rate=conditions.hide_rate, seed=conditions.seed)
    example = batch(rows, vocabulary, length=conditions.length)
    return {"inputs": example["inputs"], "targets": example["targets"], "event_ids": example["event_ids"],
            "participants": [row["participant"] for row in rows], "vocabulary": vocabulary}
