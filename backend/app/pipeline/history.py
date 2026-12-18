"""Short per-session chat history (last N turns, in memory, bounded session count)."""
from __future__ import annotations

import threading
import time
from collections import OrderedDict, deque


class HistoryStore:
    def __init__(self, max_turns: int = 6, max_sessions: int = 1000, ttl_seconds: int = 3600):
        self.max_turns = max_turns
        self.max_sessions = max_sessions
        self.ttl = ttl_seconds
        self._data: OrderedDict[str, tuple[float, deque]] = OrderedDict()
        self._lock = threading.Lock()

    def get(self, session_id: str) -> list[dict]:
        with self._lock:
            item = self._data.get(session_id)
            if not item or time.time() - item[0] > self.ttl:
                self._data.pop(session_id, None)
                return []
            return [m for turn in item[1] for m in turn]

    def add_turn(self, session_id: str, user: str, assistant: str) -> None:
        with self._lock:
            _, turns = self._data.pop(session_id, (0.0, deque(maxlen=self.max_turns)))
            turns.append(({"role": "user", "content": user}, {"role": "assistant", "content": assistant}))
            self._data[session_id] = (time.time(), turns)
            while len(self._data) > self.max_sessions:
                self._data.popitem(last=False)

    def clear(self, session_id: str) -> None:
        with self._lock:
            self._data.pop(session_id, None)
