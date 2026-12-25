"""ROS 2의 동의 이후 채점만 기록함. 오답과 점수를 보관하는 QSettings는 읽지 않음."""
import datetime
import json
from pathlib import Path
import time
import uuid

from learning_data.collection import Collection, CollectionError, digest, packed, stamp
from learning_data.privacy import current_policy, validate_receipt


def valid_consent(state):
    try:
        return (current_policy(state) and state.get("accepted") is True and not state.get("withdraw_pending")
                and current_policy(validate_receipt(state.get("receipt"))))
    except (ValueError, TypeError, AttributeError):
        return False


class Ros2Collection(Collection):
    def __init__(self, python_store):
        super().__init__(Path(python_store.path).parent / "ros2", python_store.repository, track="ros2")

    def _active(self, meta):
        if meta.get("enabled") != "1" or not meta.get("privacy_state_path"):
            return False
        try:
            path = Path(self.path).parents[1] / "learning-privacy.json"
            if Path(meta["privacy_state_path"]) != path:
                return False
            state = json.loads(path.read_text(encoding="utf-8"))
            return valid_consent(state) and state["receipt"]["at"] == meta.get("ros2_since")
        except (OSError, ValueError):
            return False

    def begin(self, consent):
        """이미 동의한 기기에는 첫 ROS 2 문제를 열 때 빈 저장소를 추가함."""
        with consent.lock:
            if not Path(self.path).exists() and not Path(self.stop_path).exists():
                state = consent.settings()
                if valid_consent(state) and "ros2" not in state.get("start", {}):
                    self.set_enabled(True, privacy_state=consent.path)
            return self.observation_context()

    def record(self, run, mode, entries):
        """한 번 제출한 문제들은 같은 동의 차수에서 한 트랜잭션으로 저장함."""
        if not entries or any(not ctx for _, _, _, ctx in entries) or Path(self.stop_path).exists():
            return
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            meta = dict(conn.execute("SELECT key, value FROM meta"))
            if not self._active(meta) or any(ctx["epoch"] != meta.get("epoch") for _, _, _, ctx in entries):
                return
            at = stamp()
            instant = datetime.datetime.fromisoformat
            if any(not instant(meta["ros2_since"]) <= instant(ctx["observed_at"]) <= instant(at)
                   for _, _, _, ctx in entries):
                raise CollectionError("동의와 풀이 시각을 확인해 주세요.")
            for position, q, correct, ctx in entries:
                section = " ".join(q.source.split()[:2])
                item = {"card": q.key, "lesson": section, "tags": [section]}
                # 출제 난이도는 기존 문항 버전 계산에 넣지 않음. 직접 입력 문항은 유형까지 포함함.
                revision = digest(q[:6] if q.choices else q[:7])
                data = {"mode": mode, "position": position, "card": q.key, "result": "pass" if correct else "stuck",
                        "answered": True, "prediction_at": ctx["observed_at"], "elapsed_ms": ctx["elapsed_ms"]}
                if mode == "mock":
                    data.update(mock=q.key.split("-")[0], **{"try": run})
                else:
                    data.update(set=run, again=int(mode == "review"), first_in_set=mode != "review")
                event_id = str(uuid.uuid5(uuid.UUID(run), str(position)))
                conn.execute("INSERT OR IGNORE INTO items VALUES (?, ?)", (revision, packed(item)))
                conn.execute("INSERT OR IGNORE INTO events(event_id, at, kind, payload, item_revision) VALUES (?, ?, ?, ?, ?)",
                             (event_id, at, "mock_answer" if mode == "mock" else "answer", packed(data), revision))


class Attempt:
    """화면에 머문 시간을 합산함. 시험에서 앞 문제로 돌아가도 첫 시각은 유지함."""
    def __init__(self, mode):
        self.mode = mode
        self.run = str(uuid.uuid4())
        self.contexts = {}
        self.started = None

    def show(self, consent, index):
        if index not in self.contexts:
            store = consent.collections["ros2"]
            try:
                ctx = store.begin(consent)
            except Exception:  # 연구 기록 오류로 채점이나 해설 열람이 막히지 않게 함.
                ctx = None
                store.error = "ROS 2 연구 기록을 시작하지 못했습니다."
            self.contexts[index] = dict(ctx, elapsed_ms=0) if ctx else None
        self.resume()

    def resume(self):
        if self.started is None:
            self.started = time.monotonic()

    def leave(self, index):
        ctx = self.contexts.get(index)
        if ctx and self.started is not None:
            ctx["elapsed_ms"] += int((time.monotonic() - self.started) * 1000)
        self.started = None

    def save(self, consent, questions, answers, index):
        store = consent.collections["ros2"]
        # record 는 모든 문제를 답한 것으로 적음. 비운 문제를 넣으면 서버에 답하고 틀린 문제로 남아서 뺌.
        indices = [i for i, answer in enumerate(answers) if answer is not None] if self.mode == "mock" else (index,)
        entries = [(i+1, questions[i], questions[i].matches(answers[i]), self.contexts.get(i)) for i in indices]
        try:
            store.record(self.run, self.mode, entries)
            if entries and all(ctx for _, _, _, ctx in entries):
                store.error = ""
        except Exception:  # 연구 기록 오류로 채점이나 해설 열람이 막히지 않게 함.
            store.missed += len(entries)
            store.error = "ROS 2 연구 기록을 저장하지 못했습니다. 오답과 점수는 따로 저장합니다."
