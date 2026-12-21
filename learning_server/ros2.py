"""ROS 2 채점 전송 형식. 보기·답안·점수 등 허용 목록 밖의 값은 저장하지 않음."""
import datetime
import re
import uuid

from learning_data import goals
from learning_data.collection import NOTICE
from learning_server.app import ApiError


def validate(row, consent):
    invalid = ApiError(400, "ROS 2 기록의 항목과 풀이 시각을 확인해 주세요.")
    if set(row) != {"format", "track", "participant", "sequence", "event_id", "at", "kind", "data",
                    "item_revision", "item"}:
        raise invalid
    data, item = row["data"], row["item"]
    if row["kind"] == "consent":
        if (item is not None or row["item_revision"] is not None or
                data != {"notice": NOTICE, "goal": goals.unselected(), "policy": consent["policy"],
                         "policy_hash": consent["policy_hash"]}):
            raise invalid
        return
    mode = data.get("mode")
    mock = mode == "mock"
    fields = {"mode", "position", "card", "result", "answered", "prediction_at", "elapsed_ms"}
    fields.update(("mock", "try") if mock else ("set", "again", "first_in_set"))
    if (set(data) != fields or mode not in ("mock", "weekly", "lesson", "review")
            or row["kind"] != ("mock_answer" if mock else "answer")
            or data["answered"] is not True or data["result"] not in ("pass", "stuck")
            or type(data["position"]) is not int or not 1 <= data["position"] <= 100000
            or type(data["elapsed_ms"]) is not int or not 0 <= data["elapsed_ms"] < 2**63):
        raise invalid
    card = data["card"]
    if (not isinstance(card, str) or not re.fullmatch(r"[a-z0-9-]{1,64}", card)
            or not isinstance(item, dict) or not isinstance(row["item_revision"], str)
            or not re.fullmatch(r"(?:(?:기초|입문) [1-9][0-9]?(?:차시|주차)|실습 [1-8]차시)", str(item.get("lesson")))
            or item != {"card": card, "lesson": item["lesson"], "tags": [item["lesson"]]}):
        raise invalid
    if mock:
        if data["mock"] != card.split("-")[0] or not re.fullmatch(r"m[1-9][0-9]*", data["mock"]):
            raise invalid
    elif (type(data["again"]) is not int or data["again"] != int(mode == "review")
          or data["first_in_set"] is not (mode != "review")):
        raise invalid
    try:
        run = data["try" if mock else "set"]
        start = datetime.datetime.fromisoformat(data["prediction_at"])
        if (str(uuid.UUID(run)) != run or start.tzinfo is None or start < datetime.datetime.fromisoformat(consent["at"])
                or start > datetime.datetime.fromisoformat(row["at"])):
            raise invalid
    except (AttributeError, TypeError, ValueError):
        raise invalid from None
