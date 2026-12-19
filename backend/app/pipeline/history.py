"""Per-chat memory, in memory only (v28.7).

Each chat (session id) keeps:
- the last `max_turns` turns (default 10 = 20 messages, user + bot): the context the router, the follow-up rewrite
  and the answer writer see;
- a short running summary of the turns that fell out of that window (the visitor's question and the first sentence
  of the answer), so older context isn't lost entirely; built without a model call, so it is cheap and adds no
  facts of its own;
- the visitor's questions in order (every message that wasn't blocked by the guardrails), for "what did I ask
  earlier?".

Nothing is shared between chats: a new session id (the chat's reset button) starts empty. Chats expire after
`ttl_seconds` of inactivity, and at most `max_sessions` are kept.
"""
from __future__ import annotations

import re
import threading
import time
from collections import OrderedDict, deque
from dataclasses import dataclass, field

_CITE = re.compile(r"\s*\[\d+(?:\s*,\s*\d+)*\]")
SUMMARY_CHARS = 1200  # the running summary keeps its newest part within this length
MAX_QUESTIONS = 100


def _first_sentence(text: str, limit: int = 140) -> str:
    text = _CITE.sub("", text).strip().split("\n", 1)[0]
    m = re.match(r"(.+?[.!?])(\s|$)", text)
    s = (m.group(1) if m else text).strip()
    return s if len(s) <= limit else s[: limit - 1].rstrip() + "…"


@dataclass
class _Chat:
    turns: deque
    seen: float = 0.0
    summary: list[str] = field(default_factory=list)
    questions: list[str] = field(default_factory=list)


class HistoryStore:
    def __init__(self, max_turns: int = 10, max_sessions: int = 1000, ttl_seconds: int = 3600):
        self.max_turns = max_turns
        self.max_sessions = max_sessions
        self.ttl = ttl_seconds
        self._data: OrderedDict[str, _Chat] = OrderedDict()
        self._lock = threading.Lock()

    # ---------------------------------------------------------------- internals
    def _live(self, session_id: str) -> _Chat | None:
        chat = self._data.get(session_id)
        if chat and time.time() - chat.seen > self.ttl:
            self._data.pop(session_id, None)
            return None
        return chat

    def _touch(self, session_id: str) -> _Chat:
        chat = self._live(session_id) or _Chat(deque(maxlen=self.max_turns))
        self._data.pop(session_id, None)
        chat.seen = time.time()
        self._data[session_id] = chat
        while len(self._data) > self.max_sessions:
            self._data.popitem(last=False)
        return chat

    # ---------------------------------------------------------------- API
    def get(self, session_id: str) -> list[dict]:
        """The last max_turns turns as messages, oldest first."""
        with self._lock:
            chat = self._live(session_id)
            return [m for turn in chat.turns for m in turn] if chat else []

    def summary(self, session_id: str) -> str:
        """Short summary of the turns older than the window ("" while everything still fits)."""
        with self._lock:
            chat = self._live(session_id)
            if not chat or not chat.summary:
                return ""
            text = " | ".join(chat.summary)
            if len(text) > SUMMARY_CHARS:
                text = "…" + text[-SUMMARY_CHARS:]
            return text

    def questions(self, session_id: str) -> list[str]:
        with self._lock:
            chat = self._live(session_id)
            return list(chat.questions) if chat else []

    def add_question(self, session_id: str, question: str) -> None:
        with self._lock:
            chat = self._touch(session_id)
            chat.questions = (chat.questions + [question.strip()])[-MAX_QUESTIONS:]

    def add_turn(self, session_id: str, user: str, assistant: str) -> None:
        with self._lock:
            chat = self._touch(session_id)
            if len(chat.turns) == chat.turns.maxlen:  # the oldest turn leaves the window: keep its gist
                old_user, old_bot = chat.turns[0]
                chat.summary.append(f"Visitor asked: {old_user['content'].strip()[:160]} -> "
                                    f"answer began: {_first_sentence(old_bot['content'])}")
                chat.summary = chat.summary[-50:]
            chat.turns.append(({"role": "user", "content": user}, {"role": "assistant", "content": assistant}))

    def clear(self, session_id: str) -> None:
        with self._lock:
            self._data.pop(session_id, None)
