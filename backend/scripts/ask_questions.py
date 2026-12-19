"""Ask the chatbot every recruiter / hiring-manager question and score the replies.

    python backend/scripts/ask_questions.py https://kansaraparth.com [--only recruiter] [--delay 3.5]

Uses only the standard library. Each question gets a fresh session; an item with `before` (a list of messages) sends
those first in the same session, for memory and follow-up checks (v28.7). A reply passes when its intent is one of
`expect_intent`, it contains `min_contains` (default 1) of `must_contain_any` (case-insensitive) and none of `must_not_contain`.
The default delay keeps the run under the site's 20 requests/minute rate limit.
"""
from __future__ import annotations

import argparse
import json
import time
import urllib.request
import uuid
from pathlib import Path

QUESTIONS = Path(__file__).resolve().parents[1] / "eval" / "recruiter_questions.json"


def ask(base: str, message: str, session_id: str | None = None) -> dict:
    body = json.dumps({"message": message, "session_id": session_id or f"eval-{uuid.uuid4().hex[:12]}"}).encode()
    req = urllib.request.Request(f"{base.rstrip('/')}/api/chat", body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=90) as r:
        return json.load(r)


def score(q: dict, r: dict) -> list[str]:
    answer = (r.get("answer") or "").lower()
    problems = []
    if r.get("intent") not in q["expect_intent"]:
        problems.append(f"intent {r.get('intent')} not in {q['expect_intent']}")
    need = q.get("min_contains", 1)
    # an item may be a list of equivalent phrasings: any one of them counts once
    found = sum(any(a.lower() in answer for a in (w if isinstance(w, list) else [w])) for w in q["must_contain_any"])
    if q["must_contain_any"] and found < need:
        problems.append(f"names {found} of {q['must_contain_any']}, needs {need}")
    problems += [f"contains {w!r}" for w in q["must_not_contain"] if w.lower() in answer]
    return problems


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("base_url")
    ap.add_argument("--only", help="category: recruiter, hiring_manager, trap, live_test_v7 or memory")
    ap.add_argument("--delay", type=float, default=3.5)
    args = ap.parse_args()
    qs = [q for q in json.loads(QUESTIONS.read_text())["questions"] if not args.only or q["category"] == args.only]
    failed = 0
    for i, q in enumerate(qs, 1):
        try:
            session = f"eval-{uuid.uuid4().hex[:12]}"
            for earlier in q.get("before", []):  # earlier turns of the same chat
                ask(args.base_url, earlier, session)
                time.sleep(args.delay)
            r = ask(args.base_url, q["question"], session)
            problems = score(q, r)
        except Exception as e:  # noqa: BLE001 - report and keep going
            r, problems = {}, [f"request failed: {e}"]
        failed += bool(problems)
        print(f"[{'FAIL' if problems else 'PASS'}] {q['category']}: {q['question']}")
        print(f"    intent={r.get('intent')} grounded={r.get('grounded')}  {(r.get('answer') or '')[:300]!r}")
        for p in problems:
            print(f"    - {p}")
        if i < len(qs):
            time.sleep(args.delay)
    print(f"\n{len(qs) - failed}/{len(qs)} passed")
    raise SystemExit(1 if failed else 0)


if __name__ == "__main__":
    main()
