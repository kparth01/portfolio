"""Query embedding + FAISS top-k + similarity threshold, with current-role routing."""
from __future__ import annotations

import re
from dataclasses import dataclass

from ..providers.base import Embedder, embed_query
from .vectorstore import SearchHit, VectorStore

# "What is he currently working on?", "what's his current role", "where does he work now", "what's he doing these days"
_NOW = r"(current(ly)?|now|nowadays|these days|at (the )?moment|present(ly)?|right now|today|latest)"
_WORK = r"(work\w*|role|job|position|title|doing|do|employ\w*|company|employer|focus\w*|building|busy|up to)"
_CURRENT_INTENT = re.compile(rf"\b{_NOW}\b.*\b{_WORK}\b|\b{_WORK}\b.*\b{_NOW}\b", re.IGNORECASE)
_CURRENT_EXPANSION = " (his current role and present job: what he is currently working on now)"


# Recruiter questions whose answer sits in one Interview Notes chunk (v26): that chunk is always given to them,
# whatever the embedder scored, so a short question like "Years of experience?" never misses its fact.
NOTE_TOPICS = [
    (r"\byears?\s+of\s+experience\b|\bhow\s+many\s+years\b|\bhow\s+long\s+has\s+(he|parth)\b|\bseniority\b",
     "Years of experience"),
    (r"\btitle\b", "Current role and title"),
    (r"\bteam\s+size\b|\blargest\s+team\b|\bhow\s+(big|large|many)\b.{0,30}\bteams?\b|\bteams?\b.{0,20}\b(led|lead|managed)\b"
     r"|\bengineering\s+manager\b|\bmentor\w*|\bleadership\b|\blead\s+and\b", "Team size and leadership"),
    (r"\bsecurity\b|\bprivacy\b|\bpii\b|\bprompt[\s-]injection\b", "Security and data privacy"),
    (r"\bevaluat\w*|\bevals?\b|\bhallucinat\w*", "Evaluation"),
    (r"\bend[\s-]to[\s-]end\b|\bwalk\s+me\s+through\b|\bcase\s+study\b|\bsystem\s+(he|parth)\s+designed\b",
     "APAC system case study"),
    (r"\bmulti[\s-]?agent\b|\bmcp\b|\bagentic\b|\bwork\s*(chat)?bot\b", "Multi-agent and MCP experience"),
    (r"\b(aws|azure)\b.{0,30}\b(vs\.?|versus|or|and)\b.{0,10}\b(aws|azure)\b", "AWS and Azure experience"),
    (r"\bpoc\b|\bproof\s+of\s+concept\b|\bpilot\b|\bto\s+production\b", "POC to production"),
    (r"\bstakeholders?\b|\bclient\s+management\b", "Stakeholder and client management"),
    (r"\bfirst\s+\d+\s+days\b|\b90\s+days\b", "First 90 days"),
    (r"\bcost\b|\blatency\b|\bcascad\w*", "Cost and latency trade-offs"),
    (r"\brag\s+design\b|\bchunking\b|\bre-?rank\w*|\bembedding\s+model\b|\bvector\s+(store|database|db)\b|\bpgvector\b",
     "RAG design choices"),
    (r"\bwent\s+wrong\b|\blessons?\b|\bwhat\s+(he|parth)\s+learned\b", "Topics Parth covers in person"),
]


def _note_is(chunk: dict, topic: str) -> bool:
    """True when an Interview Notes chunk is the note named `topic` (its header ends or continues after the name)."""
    head = chunk.get("text", "").split("\n", 1)[0]
    return chunk.get("section") == "Interview Notes" and (head.endswith(f"| {topic}") or f"| {topic} |" in head)


# leadership questions start from the leadership note, before highlights or a role lookup (v26.4)
LEADERSHIP = re.compile(r"\b(lead|leads|leading|leader\w*|leadership|led|mentor\w*|manag\w*|teams?|people|coach\w*)\b",
                        re.IGNORECASE)
LEADERSHIP_NOTE = "Team size and leadership"


def note_topics(query: str) -> list[str]:
    return [name for pattern, name in NOTE_TOPICS if re.search(pattern, query, re.IGNORECASE)]


def is_current_role_question(query: str) -> bool:
    return bool(_CURRENT_INTENT.search(query))


@dataclass
class Retriever:
    store: VectorStore
    embedder: Embedder
    top_k: int = 5
    threshold: float = 0.30

    def retrieve(self, query: str) -> list[SearchHit]:
        current = is_current_role_question(query)
        vec = embed_query(self.embedder, query + _CURRENT_EXPANSION if current else query)
        hits = filter_by_threshold(self.store.search(vec, self.top_k), self.threshold)
        if current:
            # always give a "what is he doing now" question the current-role chunk(s), first, whatever the embedder scored
            have = {h.chunk.get("id") for h in hits}
            pinned = [SearchHit(c, max(self.threshold, 0.0)) for c in self.store.chunks
                      if (c.get("extra") or {}).get("current") and c.get("id") not in have]
            hits = (pinned + hits)[: max(self.top_k, len(pinned))]
        if topics := note_topics(query):
            have = {h.chunk.get("id") for h in hits}
            notes = [SearchHit(c, max(self.threshold, 0.0)) for c in self.store.chunks
                     if c.get("section") == "Interview Notes" and c.get("id") not in have
                     and any(_note_is(c, t) for t in topics)]
            hits = (notes + hits)[: max(self.top_k, len(notes))]
        return hits


def filter_by_threshold(hits: list[SearchHit], threshold: float) -> list[SearchHit]:
    return [h for h in hits if h.score >= threshold]
