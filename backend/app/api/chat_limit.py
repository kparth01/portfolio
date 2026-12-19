"""Per-visitor chat limit (v26, Parth's rule): more than 30 chat requests in a rolling 10 minutes locks that
visitor out for 30 minutes. While locked, chat endpoints answer 429 with Retry-After before any retrieval or
LLM call. In memory, so it resets on a redeploy and is per instance (the site runs one instance).
"""
from __future__ import annotations

import ipaddress
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Callable

from fastapi import HTTPException, Request

MAX_REQUESTS = 30
WINDOW_S = 10 * 60
LOCKOUT_S = 30 * 60


@dataclass
class _Visitor:
    hits: deque = field(default_factory=deque)
    locked_until: float = 0.0


class ChatLimiter:
    def __init__(self, max_requests: int = MAX_REQUESTS, window_s: float = WINDOW_S, lockout_s: float = LOCKOUT_S,
                 clock: Callable[[], float] = time.time):
        self.max_requests, self.window_s, self.lockout_s, self.clock = max_requests, window_s, lockout_s, clock
        self._visitors: dict[str, _Visitor] = {}
        self._lock = threading.Lock()

    def check(self, key: str) -> float | None:
        """Count one request. Returns None if allowed, else the Unix time when chat reopens for this visitor."""
        now = self.clock()
        with self._lock:
            v = self._visitors.setdefault(key, _Visitor())
            if v.locked_until > now:
                return v.locked_until  # locked requests are not counted and never reach the pipeline
            while v.hits and v.hits[0] <= now - self.window_s:
                v.hits.popleft()
            if len(v.hits) >= self.max_requests:
                v.hits.clear()
                v.locked_until = now + self.lockout_s
                return v.locked_until
            v.hits.append(now)
            if len(self._visitors) > 10_000:
                self._prune(now)
            return None

    def _prune(self, now: float) -> None:
        for k in [k for k, v in self._visitors.items()
                  if v.locked_until <= now and (not v.hits or v.hits[-1] <= now - self.window_s)]:
            del self._visitors[k]


def _public(ip: str) -> bool:
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return not (a.is_private or a.is_loopback or a.is_link_local or a.is_reserved)


def client_ip(request: Request) -> str:
    """The visitor's IP behind Railway's proxy: X-Real-IP (set by Railway's edge), else the right-most public
    X-Forwarded-For entry (the one the proxy added, which a client cannot forge), else the socket peer."""
    real = request.headers.get("x-real-ip", "").strip()
    if real:
        return real
    for ip in reversed([p.strip() for p in request.headers.get("x-forwarded-for", "").split(",") if p.strip()]):
        if _public(ip):
            return ip
    return request.client.host if request.client else "unknown"


chat_limiter = ChatLimiter()


def enforce_chat_limit(request: Request) -> None:
    """FastAPI dependency for every endpoint that runs the chat pipeline."""
    reopens = chat_limiter.check(client_ip(request))
    if reopens is not None:
        retry = max(1, int(reopens - chat_limiter.clock() + 0.999))
        raise HTTPException(429, detail={"message": "Chat limit reached. Chat reopens soon.", "retry_after": retry,
                                         "reopens_at": int(reopens)},
                            headers={"Retry-After": str(retry)})
