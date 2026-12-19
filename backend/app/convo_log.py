"""Conversation log (v28.10): each real chat turn appended to a plain-text file on the server's own disk.

Losing it on a redeploy is fine, so no volume or database. No IP addresses are written. Guardrail-blocked
injection attempts are marked without their text. The file rotates at max_bytes to one backup (.1), so at most
about twice that is kept."""
from __future__ import annotations

import logging
import threading
from datetime import datetime, timezone
from pathlib import Path

log = logging.getLogger(__name__)


def _one_line(text: str) -> str:
    return " ".join((text or "").split())


class ConvoLog:
    def __init__(self, path: Path, max_bytes: int = 5_000_000):
        self.path = Path(path)
        self.max_bytes = max_bytes
        self._lock = threading.Lock()

    def add(self, session_id: str, message: str, answer: str, intent: str, blocked: bool = False) -> None:
        when = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        visitor = "[blocked by the guardrail; text not kept]" if blocked else _one_line(message)
        entry = (f"[{when}] session={session_id} intent={intent}\n"
                 f"Visitor: {visitor}\nBot: {_one_line(answer)}\n\n")
        try:
            with self._lock:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                if self.path.exists() and self.path.stat().st_size + len(entry) > self.max_bytes:
                    self.path.replace(self.path.with_name(self.path.name + ".1"))
                with self.path.open("a", encoding="utf-8") as f:
                    f.write(entry)
        except OSError as e:  # logging must never break a chat
            log.warning("conversation log write failed: %s", e)

    def read(self) -> str:
        """The older backup first, then the current file."""
        with self._lock:
            return "".join(p.read_text(encoding="utf-8") for p in
                           (self.path.with_name(self.path.name + ".1"), self.path) if p.exists())
