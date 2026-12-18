"""Chat pipeline orchestrator: guard -> retrieve -> generate -> ground -> output guard."""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field

from ..providers.base import LLM, Embedder, ProviderError
from ..rag.retrieval import Retriever
from ..rag.vectorstore import SearchHit
from .generate import NOT_IN_PROFILE, format_context, generate_answer
from .grounding import check_grounding
from .history import HistoryStore
from .input_guard import CONTACT_REPLY, REFUSAL, check_input
from .output_guard import guard_output

log = logging.getLogger(__name__)

# Models sometimes paraphrase "not in the profile" (and even cite it); treat that as the safe reply.
_NOT_IN_PROFILE_PARAPHRASE = re.compile(
    r"\b(not (present|mentioned|included|available|listed|found|stated)|no (information|mention|details?)|"
    r"(doesn't|does not|don't|do not) (have|contain|mention|include))\b.{0,40}\b(profile|context|resume)\b"
    r"|\b(profile|context|resume)\b.{0,30}\b(doesn't|does not|do not|don't) (mention|include|contain|say)\b",
    re.IGNORECASE,
)


# Only short follow-ups that point back at the last topic ("tell me more", "what about that?") borrow the previous
# question for retrieval; a new question ("ok what is he currently working on") must not drag the old topic in.
_REFERENTIAL = re.compile(r"\b(it|that|this|those|these|there|them|more|else|same|which|why|how so|and)\b", re.IGNORECASE)


def is_referential_follow_up(message: str) -> bool:
    return len(message.split()) <= 8 and bool(_REFERENTIAL.search(message))


def is_not_in_profile(answer: str) -> bool:
    return bool(_NOT_IN_PROFILE_PARAPHRASE.search(answer))


GREETING_REPLY = (
    "Hi! I'm Parth Kansara's profile assistant. Ask me about his experience, skills, projects or career."
)
ERROR_REPLY = "Sorry, I couldn't answer that right now. Please try again in a moment."


@dataclass
class ChatResult:
    answer: str
    grounded: bool
    sources: list[dict] = field(default_factory=list)
    blocked: bool = False
    block_reason: str = ""


def _sources(hits: list[SearchHit]) -> list[dict]:
    return [
        {
            "id": h.chunk["id"],
            "section": h.chunk["section"],
            "role": h.chunk.get("role", ""),
            "company": h.chunk.get("company", ""),
            "period": h.chunk.get("period", ""),
            "score": round(h.score, 3),
        }
        for h in hits
    ]


class ChatPipeline:
    def __init__(self, retriever: Retriever, llm: LLM, embedder: Embedder, history: HistoryStore,
                 min_claim_similarity: float = 0.25, min_supported_ratio: float = 0.5, max_input_chars: int = 1000):
        self.retriever = retriever
        self.llm = llm
        self.embedder = embedder
        self.history = history
        self.min_claim_similarity = min_claim_similarity
        self.min_supported_ratio = min_supported_ratio
        self.max_input_chars = max_input_chars

    def run(self, message: str, session_id: str = "default") -> ChatResult:
        # 1. input guardrail (history never bypasses this)
        guard = check_input(message, self.max_input_chars)
        if not guard.allowed:
            return ChatResult(REFUSAL, grounded=False, blocked=True, block_reason=guard.category)
        if guard.category == "greeting":
            return ChatResult(GREETING_REPLY, grounded=True)
        if guard.category == "contact":
            return ChatResult(CONTACT_REPLY, grounded=False, blocked=True, block_reason="contact")

        history = self.history.get(session_id)
        try:
            # 2. retrieve; for short follow-ups also try with the previous user question
            hits = self.retriever.retrieve(message)
            if not hits and history and is_referential_follow_up(message):
                prev_user = next((m["content"] for m in reversed(history) if m["role"] == "user"), "")
                if prev_user:
                    hits = self.retriever.retrieve(f"{prev_user} {message}")
            if not hits:
                log.info("no chunk above threshold for: %r", message)
                self.history.add_turn(session_id, message, NOT_IN_PROFILE)
                return ChatResult(NOT_IN_PROFILE, grounded=False)

            # 3. generate
            draft = generate_answer(self.llm, message, hits, history)
            if is_not_in_profile(draft):
                self.history.add_turn(session_id, message, NOT_IN_PROFILE)
                return ChatResult(NOT_IN_PROFILE, grounded=False)

            # 4. grounding check
            grounded = check_grounding(draft, hits, self.llm, self.embedder,
                                       self.min_claim_similarity, self.min_supported_ratio)

            # 5. output guardrail
            out = guard_output(grounded.answer, format_context(hits))
        except ProviderError as e:
            log.error("provider error: %s", e)
            return ChatResult(ERROR_REPLY, grounded=False)

        is_grounded = grounded.grounded and out.text != NOT_IN_PROFILE
        self.history.add_turn(session_id, message, out.text)
        return ChatResult(out.text, grounded=is_grounded, sources=_sources(hits) if is_grounded else [])
