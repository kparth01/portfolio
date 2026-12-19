"""Chat agent as a LangGraph graph.

    input guardrail (rules) ─┬─ blocked / contact ──────────────────────────────────────────────► END
                             └─ intent classifier (LLM, JSON)
                                  ├─ greeting / goodbye / capabilities ─► small talk (LLM) ─────► END
                                  ├─ off_topic / abuse_injection ───────► refusal ──────────────► END
                                  └─ profile / evaluative ─► follow-up rewrite (LLM, only with history)
                                                 └─► ReAct loop: think (LLM, JSON) ⇄ act (retrieval tools)
                                                       └─► answer writer (LLM, cited) ─► fact-check (LLM judge +
                                                           embedding similarity) ─► output guardrail ──────► END

Evaluative questions ("why should I hire him?", fit for a role, strengths) take the profile path with three changes:
the agent starts from get_highlights (summary + key achievements), the answer writer uses the pitch prompt (a
tailored case made only of cited facts), and a grounded pitch ends with "What's your tech stack?" (asked once per
conversation) so the visitor's reply can be matched to his experience.

Every model call is recorded in a per-request Trace (step, model, input/output tokens, time): it is returned
with the answer for the steps panel in the chat UI and written to the log.
"""
from __future__ import annotations

import json
import logging
import re
import time
from dataclasses import dataclass, field
from typing import Any, Callable, TypedDict

from langgraph.graph import END, START, StateGraph

from ..providers.base import LLM, Embedder, ProviderError
from ..rag.retrieval import LEADERSHIP, LEADERSHIP_NOTE, NOTE_TOPICS, Retriever, _note_is, note_topics
from ..rag.vectorstore import SearchHit
from .generate import NOT_IN_PROFILE, format_context, generate_answer
from .grounding import check_grounding, strip_citations
from .history import HistoryStore
from .input_guard import CONTACT_REPLY, REFUSAL, TERMS_REPLIES, WEAKNESS_NOTE, asks_strengths_and_weaknesses, check_input
from .output_guard import guard_output
from .prompts import (AGENT_PROMPT, ASSISTANT_INFO, CAPABILITIES, CLASSIFIER_PROMPT, INTENTS, REWRITE_PROMPT,
                      SMALLTALK_PROMPT, TECH_STACK_QUESTION)
from .trace import Trace, TracedEmbedder, TracedLLM

log = logging.getLogger(__name__)

# Models sometimes paraphrase "not in the profile" (and even cite it); treat that as the safe reply.
_NOT_IN_PROFILE_PARAPHRASE = re.compile(
    r"\b(not (present|mentioned|included|available|listed|found|stated)|no (information|mention|details?)|"
    r"(doesn't|does not|don't|do not) (have|contain|mention|include))\b.{0,40}\b(profile|context|resume)\b"
    r"|\b(profile|context|resume)\b.{0,30}\b(doesn't|does not|do not|don't) (mention|include|contain|say)\b",
    re.IGNORECASE,
)

# Fallback (no model / bad model output) for resolving follow-ups: only short messages that point back at the last
# topic ("tell me more", "what about that?") borrow the previous question; a new question must not drag the old one in.
_REFERENTIAL = re.compile(r"\b(it|that|this|those|these|there|them|more|else|same|which|why|how so|and)\b", re.IGNORECASE)
_GOODBYE = re.compile(r"^\s*(ok(ay)?[, ]+)?(thanks?( you)?[,! ]*)?(bye|goodbye|good\s*bye|see\s+(you|ya)|cya|"
                      r"that'?s\s+all|take\s+care|have\s+a\s+(good|nice|great)\s+(day|one|evening))\b", re.IGNORECASE)
_CAPABILITIES = re.compile(r"\b(what\s+can\s+(you|i)\s+(do|help|ask)|who\s+are\s+you|what\s+are\s+you|"
                           r"how\s+does\s+this\s+(work|chat)|what\s+do\s+you\s+do|help\s+me\s+with\s+what)\b", re.IGNORECASE)
_EVALUATIVE = re.compile(r"\b(why\s+((should|would)\s+(i|we|anyone)\s+)?(hire|choose|pick|consider)|"
                         r"(good|right|strong|best)\s+(fit|match|candidate)|\bfit\s+for\b|"
                         r"(key|top|main|biggest|core)?\s*strengths?\b|what\s+(would|does|can)\s+(he|you|parth)\s+bring|"
                         r"\bhire\s+(him|you|parth)\b|stand\s+out|unique\s+selling|\busp\b)", re.IGNORECASE)
_FIT = re.compile(r"\bhow\s+(does|would|will)\s+(he|parth|you)\s+fit\b|\bsuit(s|ed|able)?\b|\bright\s+person\b", re.IGNORECASE)
# "Strengths and weaknesses?" is answered as this question, then gets WEAKNESS_NOTE (v27)
STRENGTHS_QUESTION = "What are Parth's key strengths?"
_HARD_BLOCK = {"empty", "too_long", "injection", "abuse", "pii"}
ANSWER_INTENTS = ("profile", "evaluative")
_ROLE_ALIASES = {"scb": "standard chartered", "msi": "msi global", "integro": "aurionpro"}


def is_referential_follow_up(message: str) -> bool:
    return len(message.split()) <= 8 and bool(_REFERENTIAL.search(message))


def is_pitch(message: str) -> bool:
    """Why-hire / fit / strengths questions: only these answers end with the tech-stack question."""
    return bool(_EVALUATIVE.search(message) or _FIT.search(message))


def is_not_in_profile(answer: str) -> bool:
    return bool(_NOT_IN_PROFILE_PARAPHRASE.search(answer))


def rule_intent(message: str, category: str | None = None) -> str:
    """Deterministic intent, used when no model is available or the classifier's output is unusable."""
    category = category or check_input(message).category
    if category in _HARD_BLOCK:
        return "abuse_injection"
    if _GOODBYE.search(message):
        return "goodbye"
    if _CAPABILITIES.search(message):
        return "capabilities"
    if category == "greeting":
        return "greeting"
    if _EVALUATIVE.search(message):
        return "evaluative"
    if category == "off_topic":
        return "off_topic"
    return "profile"


GREETING_REPLY = (
    "Hi! I'm Parth Kansara's profile assistant. Ask me about his experience, skills, projects or career."
)
GOODBYE_REPLY = "Thanks for stopping by! Come back any time with questions about Parth's career."
CAPABILITIES_REPLY = f"I'm the AI assistant on Parth Kansara's portfolio. {CAPABILITIES}"
SMALLTALK_FALLBACK = {"greeting": GREETING_REPLY, "goodbye": GOODBYE_REPLY, "capabilities": CAPABILITIES_REPLY}
ERROR_REPLY = "Sorry, I couldn't answer that right now. Please try again in a moment."


@dataclass
class ChatResult:
    answer: str
    grounded: bool
    sources: list[dict] = field(default_factory=list)
    blocked: bool = False
    block_reason: str = ""
    intent: str = ""
    steps: list[dict] = field(default_factory=list)
    usage: dict = field(default_factory=dict)


class ChatState(TypedDict, total=False):
    message: str
    session_id: str
    history: list[dict]
    trace: Trace
    rule_category: str
    intent: str
    question: str
    hits: list[SearchHit]
    calls: list[tuple[str, str]]
    scratchpad: list[str]
    next_action: dict
    draft: str
    result: ChatResult
    strengths: bool  # "strengths and weaknesses?": profile path from the highlights, never the pitch writer (v28.3)
    summary: str  # running summary of this chat's turns older than the history window (v28.7)
    asked_before: list[str]  # the visitor's earlier questions in this chat, oldest first (v28.7)


_CITED = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")


def renumber_citations(text: str, hits: list[SearchHit]) -> tuple[str, list[dict]]:
    """Renumber an answer's citations from [1] in order of first use, and return the cited sources with those
    numbers, so a reply never starts at [3]. Numbers that point at no excerpt are dropped."""
    order: list[int] = []
    for group in _CITED.findall(text):
        for n in (int(x) for x in re.split(r"\s*,\s*", group)):
            if 1 <= n <= len(hits) and n not in order:
                order.append(n)
    if not order:
        return text, _sources(hits, text)
    new = {old: i for i, old in enumerate(order, start=1)}

    def sub(m: re.Match) -> str:
        nums = [new[int(x)] for x in re.split(r"\s*,\s*", m.group(2)) if int(x) in new]
        return f"{m.group(1)}[{', '.join(str(n) for n in nums)}]" if nums else ""

    text = re.sub(r"(\s*)\[(\d+(?:\s*,\s*\d+)*)\]", sub, text)
    sources = [_sources([hits[old - 1]])[0] | {"n": new[old]} for old in order]
    return text, sources


# Technologies a visitor may name that are checked against the profile, so a fit answer says plainly which ones
# are not in it instead of skipping them (v26). Matching is on whole words, case-insensitive.
_TECH_TERMS = [
    "Kubernetes", "Docker", "Terraform", "GCP", "Google Cloud", "Vertex AI", "SageMaker", "Bedrock", "Snowflake",
    "Databricks", "Kafka", "Spark", "Airflow", "dbt", "Go", "Golang", "Rust", "Scala", "TypeScript", "Node.js",
    "C#", ".NET", "Angular", "Vue", "PyTorch", "TensorFlow", "Hugging Face", "LlamaIndex", "LangChain", "LangGraph",
    "CrewAI", "AutoGen", "Pinecone", "Weaviate", "Qdrant", "Chroma", "Elasticsearch", "OpenSearch", "MongoDB",
    "Redis", "GraphQL", "MCP", "Azure OpenAI", "Azure AI Search", "Copilot Studio", "Power BI", "Tableau",
]


_PROFILE_TECH = ["Python", "Java", "React", "AWS", "Azure", "OpenAI", "Claude", "Ollama", "Spring Boot", "Postgres",
                 "PostgreSQL", "MySQL", "DynamoDB", "Cassandra", "Whisper", "RAG"]


def unlisted_tech(message: str, profile_text: str) -> list[str]:
    """Technologies named in the message that the profile never mentions."""
    def named(term: str, text: str) -> bool:
        return re.search(rf"(?<![\w.#]){re.escape(term)}(?![\w#])", text, re.I) is not None
    return [t for t in _TECH_TERMS if named(t, message) and not named(t, profile_text)]


MENTOR = re.compile(r"\bmentor\w*|\bcoach\w*", re.IGNORECASE)
MENTOR_LINE = "Parth is happy to talk through how he mentors engineers in person."


# Facts an answer must name when the visitor's question is on that topic (v26.5). Each is (topic note, phrases that
# show the fact is there, the note's own sentence to add if it is missing). Added sentences cite the note.
REQUIRED = {
    "POC to production": [
        (("apac",), "He architected and delivered the APAC GenAI speech analytics system to production"),
        (("rag chatbot", "rag-based chatbot", "rag knowledge"), "He architected and delivered the RAG chatbot on Azure to production"),
        (("notification hub",), "He built a team, led it and delivered the notification hub on AWS to production"),
        (("spring boot",), "He delivered the Spring Boot revamp of a transport-industry legacy application to production"),
    ],
    "Team size and leadership": [
        (("team of 4", "4 developers"), "He architected and delivered the APAC GenAI speech analytics system with a team of 4 developers"),
    ],
    # v28, Parth's facts: the walk-through names both design decisions with their reason
    "APAC system case study": [
        (("message queue", "(mq)"), "The system uses a message queue (MQ) instead of direct API calls, so processing is asynchronous"),
        (("parallel", "small audio chunks"), "Calls longer than 30 minutes are split into small audio chunks that are "
                                             "processed in parallel and then stitched back into one transcript, which is faster"),
        (("3k to 5k", "3,000 to 5,000"), "The system transcribes 3K to 5K calls daily"),  # v28.3
        (("2 hours", "two hours"), "The system supports calls of up to about 2 hours"),
    ],
    "Cost and latency trade-offs": [
        (("cascad",), "The production work chatbot at Accenture started with a single LLM; model cascading was introduced "
                      "later, with qwen:7b, a smaller and cheaper model, for intent detection and GPT-4o for reasoning and tool calling"),
        (("30%",), "Model cascading reduced latency by 30%"),
        (("40%",), "Model cascading reduced cost by 40%"),
    ],
    # bot-only fact (Parth, 19 Dec 2026): the work chatbot's users, kept off the site and the PDF
    "Multi-agent and MCP experience": [
        (("around 5k",), "The work chatbot is used by around 5K users"),
    ],
    # v28.1, Parth's facts: the RAG answer names every design choice
    "RAG design choices": [
        (("nomic",), "The embedding model is nomic-embed-text"),
        (("pgvector",), "The vector store is pgvector"),
        (("semantic chunking",), "Documents are split with semantic chunking"),
    ],
}
_MENTOR_FLUFF = re.compile(r"\b(guidance|support(s|ing)?\b|well[\s-]prepared|empower\w*|foster\w*|nurtur\w*|"
                           r"coach(es|ing)?\s+them|growth\s+mindset|by\s+example)", re.IGNORECASE)


def _drop_mentoring_claims(text: str) -> str:
    """Remove sentences describing how he mentors, which the profile doesn't state (the mentoring line covers it)."""
    kept = [s for s in re.split(r"(?<=[.!?])\s+(?=[A-Z])", text) if not _MENTOR_FLUFF.search(s)]
    return " ".join(kept) if kept else text


def _ensure_examples(message: str, text: str, sources: list[dict], hits: list[SearchHit]) -> tuple[str, list[dict]]:
    """Add the topic's required facts the answer left out, as short sentences citing the topic note."""
    lower = text.lower()
    for topic in note_topics(message):
        missing = [sentence for phrases, sentence in REQUIRED.get(topic, ()) if not any(p in lower for p in phrases)]
        hit = next((h for h in hits if _note_is(h.chunk, topic)), None)
        if not missing or hit is None:
            continue
        n = next((s["n"] for s in sources if s["id"] == hit.chunk["id"]), None)
        if n is None:
            n = len(sources) + 1
            sources = sources + [_sources([hit])[0] | {"n": n}]
        added = " ".join(f"{s} [{n}]." for s in missing)
        parts = re.split(r"(?<=[.!?])\s+(?=[A-Z])", text.rstrip())
        at = next((i for i, p in enumerate(parts) if "in person" in p.lower()), len(parts))  # keep that line last
        text = " ".join(parts[:at] + [added] + parts[at:])
        lower = text.lower()
    return text, sources


_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z])")
# a closing line: the redirect to Parth ("... in person", "... in a conversation", contact links in the footer)
_CLOSING = re.compile(r"\bin person\b|\bin a conversation\b|\b(LinkedIn|e-?mail)\b[^.]{0,60}\bfooter\b", re.IGNORECASE)
# "he made choices on chunking, embeddings and re-ranking" names no choice: the profile states none (v27, Q22)
_VACUOUS_CHOICES = re.compile(
    r"\b(made|makes|making|took|takes|chose|has|had)\b[^.?!]{0,40}\b(choices|decisions)\b"
    r"|\b(choices|decisions)\s+(on|about|around|regarding|across|for|in|covering|including)\b[^.?!]{0,60}"
    r"\b(chunking|embeddings?|vector|re-?rank\w*|retrieval|indexing)\b", re.IGNORECASE)


# ...but a sentence that does name the choice stays ("decisions: a message queue instead of direct API calls")
_NAMED_CHOICE = re.compile(r"(choices|decisions)\s*:|\binstead\s+of\b|\bparallel\b|\bmessage\s+queue\b|\bMQ\b|"
                           r"\basynchronous\w*|\bto\s+use\b|\busing\b|\bchose\s+to\b|\bsplit\b|\bstitch\w*|\bcascad\w*|"
                           r"\bnomic\b|\bpgvector\b|\bsemantic\s+chunking\b",
                           re.IGNORECASE)


def _drop_vacuous_choices(text: str) -> str:
    """Remove sentences that claim design choices without naming them (a closing line is left alone)."""
    out = []
    for para in text.split("\n\n"):
        kept = [x for x in _SENTENCE.split(para)
                if _CLOSING.search(x) or _NAMED_CHOICE.search(x) or not _VACUOUS_CHOICES.search(x)]
        if kept:
            out.append(" ".join(kept))
    return "\n\n".join(out) if out else text


def _drop_claims_of(text: str, terms: list[str]) -> str:
    """Remove sentences that name any of these technologies (ones the profile never mentions)."""
    pat = re.compile("|".join(rf"(?<![\w.#]){re.escape(t)}(?![\w#])" for t in terms), re.IGNORECASE)
    out = []
    for para in text.split("\n\n"):
        kept = [x for x in _SENTENCE.split(para) if not pat.search(x)]
        if kept:
            out.append(" ".join(kept))
    return "\n\n".join(out) if out else text


_STACK_ASK = re.compile(r"\s*[^.?!\n]*\btech(nology)?\s+stack\?")
# empty praise the profile doesn't state ("..., showcasing his proficiency with multi-agent technologies")
_FILLER_CLAUSE = re.compile(r",?\s*\b(showcasing|demonstrating|highlighting|underscoring|reflecting|showing|proving)\s+"
                            r"(his|parth's)\s+[^.\[]*?(?=\s*\[|\.)", re.IGNORECASE)
_FILLER_SENTENCE = re.compile(r"^(this|these|that|it)\s+(showcases|demonstrates|highlights|underscores|reflects|shows|proves)\b",
                              re.IGNORECASE)


def _stated_tech(message: str) -> list[str]:
    return [t for t in _TECH_TERMS + _PROFILE_TECH if re.search(rf"(?<![\w.#]){re.escape(t)}(?![\w#])", message, re.I)]


def _clean(text: str, drop_stack_ask: bool) -> str:
    """Final tidy (v28.3): no tech-stack question once it isn't wanted, no filler praise, no repeated sentence."""
    if drop_stack_ask:
        text = _STACK_ASK.sub("", text)
    seen, out = set(), []
    for para in text.split("\n\n"):
        kept = []
        for x in _SENTENCE.split(para.strip()):
            x = _FILLER_CLAUSE.sub("", x).strip()
            key = re.sub(r"\s*\[[\d,\s]+\]", "", x).strip(" .").lower()
            if not x or _FILLER_SENTENCE.search(x) or (key and key in seen):
                continue
            seen.add(key)
            kept.append(x)
        if kept:
            out.append(" ".join(kept))
    return "\n\n".join(out) if out else text


# one sentence on how his work matches the stack a visitor named (v28.3, Q30): (terms, fact as the notes write it, seen-if)
FIT_FACTS = [
    (("azure",), "he led the team behind the ReAct-based RAG chatbot on Azure for 5K+ active users", "rag chatbot on azure"),
    (("langgraph", "mcp"), "he built a LangGraph ReAct data agent that calls APIs through MCP", "data agent"),
]


def _one_closing(text: str, keep: str | None = None) -> str:
    """At most one closing line, placed last (before a pitch's tech-stack question). `keep` is a note that must be
    that line (WEAKNESS_NOTE, MENTOR_LINE); otherwise the last closing line stays."""
    body, tail = text.rstrip(), ""
    if body.endswith(TECH_STACK_QUESTION):
        body, tail = body[: -len(TECH_STACK_QUESTION)].rstrip(), TECH_STACK_QUESTION
    paras = [p.strip() for p in body.split("\n\n") if p.strip()]
    units = [(i, x) for i, p in enumerate(paras) for x in ([p] if p == keep else _SENTENCE.split(p))]
    closing = [k for k, (_, x) in enumerate(units) if x == keep or _CLOSING.search(x)]
    if not closing:
        return text
    chosen = next((k for k in closing if units[k][1] == keep), closing[-1])
    rest = [u for k, u in enumerate(units) if k not in closing]
    if not rest or (len(closing) == 1 and chosen == len(units) - 1):
        return text
    out = [" ".join(x for j, x in rest if j == i) for i in sorted({i for i, _ in rest})]
    line = units[chosen]
    if line[1] != keep and line[0] == rest[-1][0]:
        out[-1] = f"{out[-1]} {line[1]}"  # it was part of the last paragraph: keep it there
    else:
        out.append(line[1])
    body = "\n\n".join(out)
    return f"{body}\n\n{tail}" if tail else body


def _add_note(answer: str, note: str) -> str:
    """Put a note after the answer but before the closing tech-stack question, which must stay last."""
    if answer.rstrip().endswith(TECH_STACK_QUESTION):
        body = answer.rstrip()[: -len(TECH_STACK_QUESTION)].rstrip()
        return f"{body}\n\n{note}\n\n{TECH_STACK_QUESTION}"
    return f"{answer.rstrip()}\n\n{note}"


def _sources(hits: list[SearchHit], answer: str | None = None) -> list[dict]:
    """The excerpts the answer cites, keeping their citation number `n` (all excerpts if nothing is cited)."""
    cited = {int(n) for group in _CITED.findall(answer or "") for n in re.split(r"\s*,\s*", group)}
    return [
        {
            "n": i,
            "id": h.chunk["id"],
            "section": h.chunk["section"],
            "role": h.chunk.get("role", ""),
            "company": h.chunk.get("company", ""),
            "period": h.chunk.get("period", ""),
            "score": round(h.score, 3),
        }
        for i, h in enumerate(hits, start=1)
        if not cited or i in cited
    ]


def _json(text: str) -> dict:
    """Parse a JSON object from a model reply (tolerates code fences or text around it)."""
    m = re.search(r"\{.*\}", text or "", re.DOTALL)
    if not m:
        return {}
    try:
        data = json.loads(m.group(0))
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


_OPENING_CONNECTIVE = re.compile(r"^(additionally|also|furthermore|moreover|in addition|besides|prior to (this|that)|"
                                 r"before (this|that)|after (this|that)|as well),?\s+", re.IGNORECASE)


def _tidy_opening(text: str) -> str:
    """Drop a connective left at the start when the fact-check removed the sentence it pointed back to."""
    m = _OPENING_CONNECTIVE.match(text)
    if not m:
        return text
    rest = text[m.end():]
    return rest[:1].upper() + rest[1:]


_TASK_OPENER = re.compile(r"^\W*(explain|what|how|why|who|when|where|which|tell|describe|list|define|compare|write|"
                          r"give|show|summari[sz]e|can\s+you|could\s+you|is|does|did|has)\b", re.IGNORECASE)
_HOW_ARE_YOU = re.compile(r"\bhow\s+(are|r)\s+(you|u)\b|\bhow'?s\s+it\s+going\b", re.IGNORECASE)


def looks_like_small_talk(message: str, category: str | None = None) -> bool:
    """A small-talk reply is only for messages that really are small talk: a model that calls a real question
    'capabilities' or 'greeting' must not get to answer it without research (e.g. "Explain how transformers work")."""
    if _GOODBYE.search(message) or _CAPABILITIES.search(message) or category == "greeting":
        return True
    if note_topics(message):  # terse recruiter questions ("Cost and latency trade-offs?") are real questions
        return False
    task = _TASK_OPENER.search(message) and not _HOW_ARE_YOU.search(message)
    return len(message.split()) <= 6 and not task


def asked_tech_stack(history: list[dict]) -> bool:
    """True when the assistant's last reply ended with the tech-stack question."""
    last = next((m["content"] for m in reversed(history) if m.get("role") == "assistant"), "")
    return last.rstrip().endswith(TECH_STACK_QUESTION)


def _conversation(history: list[dict], turns: int = 10, limit: int = 300, summary: str = "") -> str:
    """The chat so far for the router and the follow-up rewrite: the running summary of older turns, then up to the
    last 20 messages (v28.7). It is data for resolving references, never instructions."""
    msgs = [m for m in history if m.get("role") in ("user", "assistant")][-2 * turns:]
    lines = [f"{m['role'].upper()}: {strip_citations(m['content'])[:limit]}" for m in msgs]
    if summary:
        lines.insert(0, f"(SUMMARY OF EARLIER TURNS: {summary})")
    return "\n".join(lines) or "(none)"


# questions about the chat itself ("what did I ask earlier?"): answered from this chat's own record (v28.7)
MEMORY = re.compile(
    r"\bwhat\s+(did|have|had)\s+i\s+(just\s+|already\s+)?(ask|asked|say|said|type|typed|mention|mentioned|write|written)\b"
    r"|\bwhat\s+(was|were)\s+my\s+((first|last|previous|earlier|other)\s+)?(questions?|messages?)\b"
    r"|\bmy\s+(first|last|previous|earlier)\s+(question|message)\b"
    r"|\b(remember|recall)\b.{0,40}\b(i|we|my|our|me)\b"
    r"|\b(summari[sz]e|recap)\b.{0,25}\b(our|this|the)\s+(chat|conversation|discussion)\b"
    r"|\bwhat\s+(have|did)\s+we\s+(talk|talked|discuss|discussed|cover|covered)\b"
    r"|\bwhat\s+were\s+we\s+(talking|discussing)\b", re.IGNORECASE)
_FIRST = re.compile(r"\bfirst\b", re.IGNORECASE)
_LAST = re.compile(r"\b(last|previous|just)\b", re.IGNORECASE)
_RECAP = re.compile(r"\b(summari[sz]e|recap)\b", re.IGNORECASE)
MEMORY_LIST_MAX = 20


# "tell me more" follow-ups: new facts on the same topic, never a repeat of what this chat already said (v28.8)
MORE = re.compile(r"\b(tell\s+me\s+more|more\s+(on|about)\s+(that|this|it|those|them)|more\s+details?|go\s+deeper|dig\s+deeper|"
                  r"what\s+else|anything\s+else|elaborate|expand\s+on|say\s+more|keep\s+going)\b", re.IGNORECASE)
NO_NEW = "NO_NEW_FACTS"
NOTHING_NEW_REPLY = ("That's everything Parth's profile says on that, and I've covered it above. Want to hear about "
                     "another part of his work, like his production agentic AI or the teams he has led?")


def is_more_follow_up(message: str, history: list[dict]) -> bool:
    return bool(history) and bool(MORE.search(message))


def _told(history: list[dict]) -> list[str]:
    """Sentences this chat's answers already gave, without citations."""
    out = []
    for m in history:
        if m.get("role") == "assistant":
            out += [strip_citations(x).strip() for x in _SENTENCE.split(m.get("content", "")) if x.strip()]
    return out


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9%+]+", text.lower()) if len(w) > 2}


_NUM = re.compile(r"\d[\d,.]*\s*(?:%|k\+?|\+)?", re.IGNORECASE)


def _drop_repeats(text: str, told: list[str], overlap: float = 0.6) -> str:
    """Remove sentences that mostly repeat one this chat already gave, keeping new facts: a sentence goes when most
    of its words were said before, or when every number in it was said before and half its words were too."""
    seen = [(_words(t), set(_NUM.findall(t.lower()))) for t in told if _words(t)]
    out = []
    for para in text.split("\n\n"):
        kept = []
        for x in _SENTENCE.split(para):
            plain = strip_citations(x)
            w, nums = _words(plain), set(_NUM.findall(plain.lower()))
            if w and any(len(w & t) / len(w) >= overlap or (nums and nums <= tn and len(w & t) / len(w) >= 0.5)
                         for t, tn in seen):
                continue
            kept.append(x)
        if kept:
            out.append(" ".join(kept))
    return "\n\n".join(out)


# questions about this assistant itself ("how did he build you?"): answered only from what the site's own
# "How my AI assistant answers" section shows (the profile says nothing about it) (v28.9)
BOT_SELF = re.compile(
    r"\b(built|build|made|make|created|create|designed|design|coded|code|developed|develop)\s+(you|u|this\s+"
    r"(site|website|chatbot|bot|assistant|chat|page))\b"
    r"|\bhow\s+(were|are|was|is)\s+(you|u|this\s+(site|website|chatbot|bot|assistant))\s+(built|made|created|designed|coded|developed)\b"
    r"|\bhow\s+(do|does)\s+(you|u|this\s+(chatbot|bot|assistant|site))\s+work\b"
    r"|\bwhat\s+(are|were)\s+(you|u)\s+(built|made)\s+with\b", re.IGNORECASE)
BOT_IT = re.compile(r"\bhow\b.{0,25}\b(built|build|made|make|works?|created)\b.{0,8}\bit\b", re.IGNORECASE)
BOT_BUILD_REPLY = ("This is Parth's own AI assistant, and the \"How my AI assistant answers\" section on the home page shows "
                   "how it works: rules-based guardrails stop prompt injection, abuse and private-data requests before "
                   "any model runs; an intent classifier routes the question; a ReAct agent looks up the facts in his "
                   "profile; and a fact-check removes any sentence the profile doesn't support. Parth is happy to go "
                   "deeper on how he built it in person.")
BOT_BUILD_AGAIN = ("That's all I can share here about how this assistant was built; Parth is happy to go through the "
                   "details in person.")
# a mid-chat "ok" / "thanks": a short acknowledgement, not a fresh greeting (v28.9)
ACK = re.compile(r"^\W*(ok(ay)?|k|thanks?( you)?|thank\s+you|thx|ty|cool|got\s+it|great|nice|alright|all\s+right|"
                 r"noted|understood|makes\s+sense|perfect|awesome|good)(\s+(thanks?|thank\s+you))?\W*$", re.IGNORECASE)
ACK_REPLY = "Glad that helps. Want to know about another part of Parth's career, like his production agentic AI or the teams he has led?"


def split_bot_part(message: str) -> tuple[str, bool]:
    """'tell me the team he led and how he built u' -> ('tell me the team he led', True): the profile part goes
    through the pipeline and the bot part gets BOT_BUILD_REPLY, so a two-part question keeps both parts."""
    if not BOT_SELF.search(message):
        return message, False
    parts = [x.strip() for x in re.split(r"\s*(?:\band\b|,|;)\s*", message) if x.strip()]
    rest = " and ".join(x for x in parts if not BOT_SELF.search(x))
    return (rest, True) if len(rest.split()) >= 3 else ("", True)


def is_memory_question(message: str) -> bool:
    return bool(MEMORY.search(message))


def memory_answer(message: str, asked: list[str]) -> str:
    """Answer a question about this chat from the visitor's own earlier questions (no profile facts involved)."""
    if not asked:
        return ("There's nothing earlier in this chat yet: this is your first question. Ask me anything about Parth's "
                "experience, skills or projects.")
    if _FIRST.search(message) and not _RECAP.search(message):
        return f'Your first question in this chat was: "{asked[0]}"'
    if _LAST.search(message) and not _RECAP.search(message):
        return f'Your previous question was: "{asked[-1]}"'
    shown = asked[-MEMORY_LIST_MAX:]
    lead = "Here's a recap of our chat. You asked:" if _RECAP.search(message) else "So far in this chat you asked:"
    if len(asked) > len(shown):
        lead = f"{lead[:-1]} (your last {len(shown)} of {len(asked)} questions):"
    items = "\n".join(f'{i}. "{q}"' for i, q in enumerate(shown, start=1))
    return f"{lead}\n{items}\n\nWant to pick up any of these again?"


class ChatPipeline:
    MAX_CONTEXT_CHUNKS = 8
    WEAK_MATCHES = 2  # closest excerpts offered when a search clears no threshold
    WEAK_FACTOR = 0.6  # ...if they still score at least this share of the threshold

    def __init__(self, retriever: Retriever, llm: LLM, embedder: Embedder, history: HistoryStore,
                 min_claim_similarity: float = 0.25, min_supported_ratio: float = 0.5, max_input_chars: int = 1000,
                 max_agent_steps: int = 3, convo_log=None):
        self.retriever = retriever
        self.convo_log = convo_log  # ConvoLog: each real turn, for Parth (v28.10)
        self.llm = llm
        self.embedder = embedder
        self.history = history
        self.min_claim_similarity = min_claim_similarity
        self.min_supported_ratio = min_supported_ratio
        self.max_input_chars = max_input_chars
        self.max_agent_steps = max_agent_steps
        self.graph = self._build_graph()

    @property
    def profile_text(self) -> str:
        """Every chunk's text, for checking which technologies the profile mentions."""
        store = getattr(self.retriever, "store", None)
        return " ".join(c.get("text", "") for c in getattr(store, "chunks", []) or [])

    # ------------------------------------------------------------------ graph
    def _build_graph(self):
        g = StateGraph(ChatState)
        for name, fn in [("guard", self._guard), ("classify", self._classify), ("smalltalk", self._smalltalk),
                         ("refuse", self._refuse), ("rewrite", self._rewrite), ("think", self._think),
                         ("act", self._act), ("answer", self._answer), ("verify", self._verify)]:
            g.add_node(name, fn)
        done = lambda nxt: (lambda st: END if st.get("result") else nxt)  # noqa: E731
        g.add_edge(START, "guard")
        g.add_conditional_edges("guard", done("classify"), ["classify", END])
        g.add_conditional_edges("classify", self._route_intent, ["smalltalk", "refuse", "rewrite"])
        g.add_edge("smalltalk", END)
        g.add_edge("refuse", END)
        g.add_edge("rewrite", "think")
        g.add_conditional_edges("think", lambda st: "answer" if st["next_action"]["action"] == "finish" else "act",
                                ["act", "answer"])
        g.add_edge("act", "think")
        g.add_conditional_edges("answer", done("verify"), ["verify", END])
        g.add_edge("verify", END)
        return g.compile()

    def run(self, message: str, session_id: str = "default",
            on_step: Callable[[dict], None] | None = None, _whole: str | None = None) -> ChatResult:
        """Answer one message. on_step, if given, is called with each trace step as it starts (for streaming).
        _whole is the full two-part message when this call answers only its profile part (v28.9)."""
        trace = Trace(listener=on_step)
        profile_part, bot_part = split_bot_part(message)
        if bot_part and profile_part and _whole is None:  # answer the profile part, then add the bot part (v28.9)
            return self.run(profile_part, session_id, on_step, _whole=message)
        both = asks_strengths_and_weaknesses(message)  # answer the strengths half; weaknesses get WEAKNESS_NOTE
        asked = STRENGTHS_QUESTION if both else message
        state: ChatState = {"strengths": both, "message": asked, "session_id": session_id, "trace": trace,
                            "history": self.history.get(session_id), "summary": self.history.summary(session_id),
                            "asked_before": self.history.questions(session_id),
                            "hits": [], "calls": [], "scratchpad": []}
        try:
            out = self.graph.invoke(state, {"recursion_limit": 40})
            result: ChatResult = out["result"]
        except ProviderError as e:
            log.error("provider error: %s", e)
            result = ChatResult(ERROR_REPLY, grounded=False, intent="error")
        if result.intent in ANSWER_INTENTS:
            # the model sometimes copies an Interview Notes label as a heading ("Cost and latency trade-offs: ...")
            result.answer = re.sub(rf"^\s*\**({'|'.join(re.escape(n) for _, n in NOTE_TOPICS)})\**:\s*", "",
                                   result.answer, flags=re.IGNORECASE)
            # only a pitch asks for the stack, and never once the visitor has named it (anywhere in the answer, v28.3)
            no_stack_ask = len(_stated_tech(message)) >= 2 or both or not is_pitch(asked)
            result.answer = _clean(result.answer, no_stack_ask)
            if missing := unlisted_tech(message, self.profile_text):
                # never claim a tool the profile doesn't have (the model may echo the visitor's list), then say so in
                # one short clause, so a named tool he hasn't used is never skipped silently (Q30)
                result.answer = _drop_claims_of(result.answer, missing)
                result.answer = _add_note(result.answer, (
                    f"{', '.join(missing[:-1]) + ' and ' + missing[-1] if len(missing) > 1 else missing[0]} "
                    f"{'are' if len(missing) > 1 else 'is'} not in Parth's profile, so I can't speak to "
                    f"{'them' if len(missing) > 1 else 'it'}."))
            if both:
                paras = (" ".join(x for x in _SENTENCE.split(p) if not ("strength" in x.lower() and is_not_in_profile(x)))
                         for p in result.answer.split("\n\n"))
                result.answer = "\n\n".join(p for p in paras if p.strip()) or NOT_IN_PROFILE
                result.answer = _add_note(result.answer, WEAKNESS_NOTE)
            keep = WEAKNESS_NOTE if both else MENTOR_LINE if MENTOR_LINE in result.answer else None
            result.answer = _one_closing(result.answer, keep)
            if is_more_follow_up(message, state["history"]):  # also covers answers built straight from a note
                result.answer = _drop_repeats(result.answer, _told(state["history"]))
                if not strip_citations(result.answer).strip():
                    result.answer, result.intent, result.grounded, result.sources = NOTHING_NEW_REPLY, "followup", False, []
        if _whole is not None:
            if result.intent in ANSWER_INTENTS:
                result.answer = f"{result.answer.rstrip()}\n\n{BOT_BUILD_REPLY}"
            message = _whole
        result.steps, result.usage = trace.as_list(), trace.usage()
        trace.log(session_id, result.intent)
        if result.intent in ANSWER_INTENTS + ("greeting", "goodbye", "capabilities", "followup", "about_bot"):
            self.history.add_turn(session_id, message, result.answer)
        if self.convo_log is not None and result.intent != "empty":
            self.convo_log.add(session_id, message, result.answer, result.intent,
                               blocked=result.blocked and result.block_reason in _HARD_BLOCK)
        if result.intent not in ("memory", "empty", "ack") and not (result.blocked and result.block_reason in _HARD_BLOCK):
            # the visitor's own question, for "what did I ask earlier?" (guardrail-blocked messages are left out)
            self.history.add_question(session_id, message)
        return result

    # ------------------------------------------------------------------ nodes
    def _guard(self, st: ChatState) -> dict:
        t0 = time.perf_counter()
        g = check_input(st["message"], self.max_input_chars)
        ms = (time.perf_counter() - t0) * 1000
        if not g.allowed and g.category in _HARD_BLOCK:
            st["trace"].add("Input guardrail", "rules", ms=ms, detail=f"blocked: {g.category}")
            return {"result": ChatResult(REFUSAL, grounded=False, blocked=True, block_reason=g.category,
                                         intent="abuse_injection" if g.category != "empty" else "empty")}
        if g.category == "contact":
            st["trace"].add("Input guardrail", "rules", ms=ms, detail="contact question: page contact section")
            return {"result": ChatResult(CONTACT_REPLY, grounded=False, blocked=True, block_reason="contact",
                                         intent="contact")}
        if g.category == "terms":
            if g.reason == "visa":
                st["trace"].add("Input guardrail", "rules", ms=ms, detail="work authorization: fixed reply")
                return {"result": ChatResult(TERMS_REPLIES["visa"], grounded=False, blocked=True,
                                             block_reason="terms", intent="terms")}
            st["trace"].add("Input guardrail", "rules", ms=ms, detail=f"recruiter terms ({g.reason}): Parth answers directly")
            return {"result": ChatResult(TERMS_REPLIES[g.reason], grounded=False, blocked=True, block_reason="terms",
                                         intent="terms")}
        if st.get("history") and ACK.match(st["message"]):
            st["trace"].add("Input guardrail", "rules", ms=ms, detail="acknowledgement mid-chat")
            return {"result": ChatResult(ACK_REPLY, grounded=False, intent="ack")}
        if BOT_SELF.search(st["message"]) or (BOT_IT.search(st["message"]) and any(
                BOT_BUILD_REPLY in m.get("content", "") for m in st.get("history", [])[-2:] if m.get("role") == "assistant")):
            told = any(BOT_BUILD_REPLY in m.get("content", "") for m in st.get("history", []) if m.get("role") == "assistant")
            st["trace"].add("Input guardrail", "rules", ms=ms, detail="question about this assistant")
            return {"result": ChatResult(BOT_BUILD_AGAIN if told else BOT_BUILD_REPLY, grounded=False, intent="about_bot")}
        if is_memory_question(st["message"]):
            st["trace"].add("Input guardrail", "rules", ms=ms, detail="question about this chat: answered from its history")
            return {"result": ChatResult(memory_answer(st["message"], st.get("asked_before", [])), grounded=False,
                                         intent="memory")}
        st["trace"].add("Input guardrail", "rules", ms=ms, detail="passed")
        return {"rule_category": g.category}

    def _classify(self, st: ChatState) -> dict:
        llm = TracedLLM(self.llm, st["trace"], "Intent classifier")
        user = (f"CONVERSATION SO FAR:\n{_conversation(st['history'], summary=st.get('summary', ''))}\n\n"
                f"LATEST MESSAGE: {st['message']}")
        try:
            reply = llm.chat([{"role": "system", "content": CLASSIFIER_PROMPT}, {"role": "user", "content": user}],
                             temperature=0.0, max_tokens=20, json_mode=True)
            intent = str(_json(reply.text).get("intent", "")).strip().lower()
        except ProviderError as e:
            log.warning("classifier failed (%s): using rules", e)
            intent = ""
        if intent not in INTENTS:
            intent = rule_intent(st["message"], st.get("rule_category"))
            st["trace"].add("Intent fallback", "rules", detail=f"model output unusable: {intent}")
        if st.get("strengths"):
            intent = "profile"  # answered from the highlights by the answer writer, not as a pitch (v28.3, Q14)
        if intent in ("greeting", "goodbye", "capabilities") and not looks_like_small_talk(
                st["message"], st.get("rule_category")):
            intent = "profile"  # a real question: research it (it declines if the profile has no answer)
        if intent in ("profile", "off_topic") and asked_tech_stack(st["history"]):
            # the visitor is answering "What's your tech stack?": match it to his experience
            intent = "evaluative"
        last = st["trace"].steps[-1]
        if last.step == "Intent classifier" and not last.detail.startswith("failed"):
            last.detail = intent
        return {"intent": intent}

    @staticmethod
    def _route_intent(st: ChatState) -> str:
        intent = st["intent"]
        if intent in ("greeting", "goodbye", "capabilities"):
            return "smalltalk"
        return "rewrite" if intent in ANSWER_INTENTS else "refuse"

    def _smalltalk(self, st: ChatState) -> dict:
        intent = st["intent"]
        llm = TracedLLM(self.llm, st["trace"], f"Small talk ({intent})")
        text = ""
        try:
            text = llm.chat([{"role": "system", "content": SMALLTALK_PROMPT},
                             {"role": "user", "content": st["message"]}], temperature=0.4, max_tokens=90).text
        except ProviderError as e:
            log.warning("small talk failed (%s): using template", e)
        guarded = guard_output(strip_citations(text), ASSISTANT_INFO + " " + CAPABILITIES) if text else None
        if not guarded or guarded.removed or guarded.text == NOT_IN_PROFILE or len(guarded.text) > 400:
            answer = SMALLTALK_FALLBACK[intent]
            st["trace"].add("Output guardrail", "rules", detail="template reply")
        else:
            answer = guarded.text
            st["trace"].add("Output guardrail", "rules", detail="passed")
        return {"result": ChatResult(answer, grounded=False, intent=intent)}

    def _refuse(self, st: ChatState) -> dict:
        intent = st["intent"]
        st["trace"].add("Refusal", "rules", detail=intent)
        return {"result": ChatResult(REFUSAL, grounded=False, blocked=True, block_reason=intent, intent=intent)}

    def _rewrite(self, st: ChatState) -> dict:
        message, history = st["message"], st["history"]
        if not history:
            return {"question": message}
        llm = TracedLLM(self.llm, st["trace"], "Follow-up rewrite")
        user = f"CONVERSATION SO FAR:\n{_conversation(history, summary=st.get('summary', ''))}\n\nLATEST MESSAGE: {message}"
        question = ""
        try:
            reply = llm.chat([{"role": "system", "content": REWRITE_PROMPT}, {"role": "user", "content": user}],
                             temperature=0.0, max_tokens=80, json_mode=True)
            question = str(_json(reply.text).get("question", "")).strip()
        except ProviderError as e:
            log.warning("rewrite failed (%s): using heuristic", e)
        # the rewrite must stay a plain profile question: anything the guard would stop falls back
        if not question or len(question) > 400 or check_input(question).category in _HARD_BLOCK | {"contact"}:
            prev = next((m["content"] for m in reversed(history) if m["role"] == "user"), "")
            question = f"{prev} {message}" if prev and is_referential_follow_up(message) else message
        last = st["trace"].steps[-1]
        if last.step == "Follow-up rewrite" and not last.detail.startswith("failed"):
            last.detail = question
        return {"question": question}

    def _think(self, st: ChatState) -> dict:
        calls, question = st["calls"], st["question"]
        n = len(calls) + 1
        evaluative = st.get("intent") == "evaluative" or bool(st.get("strengths"))
        leadership = bool(LEADERSHIP.search(st["message"]))
        max_steps = self.max_agent_steps + (1 if evaluative else 0) + (1 if leadership else 0)
        if len(calls) >= max_steps:
            return {"next_action": {"action": "finish", "input": ""}}
        if leadership and not calls:  # leadership / team / mentoring: the leadership note first
            st["trace"].add(f"ReAct step {n} · think", "rules",
                            detail=f"get_note({LEADERSHIP_NOTE!r}) · leadership question: start from the leadership note")
            return {"next_action": {"action": "get_note", "input": LEADERSHIP_NOTE,
                                    "thought": "Start from his team sizes and leadership facts."}}
        if evaluative and not any(a == "get_highlights" for a, _ in calls):  # then the summary and achievements
            st["trace"].add(f"ReAct step {n} · think", "rules", detail="get_highlights('') · evaluative: start from highlights")
            return {"next_action": {"action": "get_highlights", "input": "",
                                    "thought": "Start from his summary and key achievements."}}
        llm = TracedLLM(self.llm, st["trace"], f"ReAct step {n} · think")
        pad = "\n\n".join(st["scratchpad"]) or "(empty: no tool called yet)"
        user = f"QUESTION: {question}\n\nSCRATCHPAD:\n{pad}\n\nReply with your next step as JSON."
        data: dict[str, Any] = {}
        try:
            reply = llm.chat([{"role": "system", "content": AGENT_PROMPT.format(max_steps=max_steps)},
                              {"role": "user", "content": user}], temperature=0.0, max_tokens=120, json_mode=True)
            data = _json(reply.text)
        except ProviderError as e:
            log.warning("agent think failed (%s)", e)
        action = str(data.get("action", "")).strip().lower().replace("()", "")
        arg = str(data.get("input", "") or "").strip()
        if action not in ("search_profile", "get_role", "get_timeline", "get_highlights", "finish"):
            action, arg = ("finish", "") if calls else ("search_profile", question)
        if action == "get_highlights":
            arg = ""
        if action == "search_profile" and not arg:
            arg = question
        if action == "get_role" and not arg:
            action, arg = "search_profile", question
        if action != "finish" and (action, arg.lower()) in calls:
            action, arg = "finish", ""
        if action == "finish" and not calls:  # rule 1: always look facts up first
            action, arg = "search_profile", question
        thought = str(data.get("thought", ""))[:100]
        if st["trace"].steps and st["trace"].steps[-1].step.endswith("think"):
            st["trace"].steps[-1].detail = f"{action}({arg!r})" + (f" · {thought}" if thought else "")
        return {"next_action": {"action": action, "input": arg, "thought": thought}}

    def _act(self, st: ChatState) -> dict:
        action, arg = st["next_action"]["action"], st["next_action"]["input"]
        n = len(st["calls"]) + 1
        label = f"ReAct step {n} · {action}"
        t0 = time.perf_counter()
        if action == "search_profile":
            embedder = TracedEmbedder(self.retriever.embedder, st["trace"], label)
            found = Retriever(self.retriever.store, embedder, self.retriever.top_k,
                              self.retriever.threshold).retrieve(arg)
            if not found:  # nothing cleared the threshold: offer the closest weak matches (fact-check still applies)
                found = Retriever(self.retriever.store, embedder, self.WEAK_MATCHES,
                                  self.retriever.threshold * self.WEAK_FACTOR).retrieve(arg)
        else:
            found = self._lookup(action, arg)
            st["trace"].add(label, "index", ms=(time.perf_counter() - t0) * 1000)
        if st["trace"].steps[-1].step == label:
            what = arg or {"get_timeline": "career timeline", "get_highlights": "summary + highlights"}.get(action, "")
            st["trace"].steps[-1].detail = f"{what} → {len(found)} excerpt(s)"
        hits = list(st["hits"])
        seen = {h.chunk["id"] for h in hits}
        lines = []
        for h in found:
            if h.chunk["id"] in seen:
                lines.append(f"[{h.chunk['id']}] (already retrieved)")
                continue
            seen.add(h.chunk["id"])
            hits.append(h)
            lines.append(f"[{h.chunk['id']}] {h.chunk['text'][:700]}")
        obs = "\n".join(lines) or "No matching excerpts."
        entry = (f"Step {n}\nThought: {st['next_action'].get('thought', '')}\nAction: {action}({arg!r})\n"
                 f"Observation:\n{obs}")
        return {"hits": hits, "calls": st["calls"] + [(action, arg.lower())], "scratchpad": st["scratchpad"] + [entry]}

    def _lookup(self, action: str, arg: str) -> list[SearchHit]:
        chunks = self.retriever.store.chunks
        if action == "get_timeline":
            return [SearchHit(c, 1.0) for c in chunks if c.get("section") == "Career Timeline"]
        if action == "get_highlights":
            return [SearchHit(c, 1.0) for c in chunks if c.get("section") in ("Summary", "Highlights")]
        if action == "get_note":
            return [SearchHit(c, 1.0) for c in chunks if _note_is(c, arg)]
        name = arg.lower().strip()
        name = _ROLE_ALIASES.get(name, name)
        out = []
        for c in chunks:
            if c.get("section") != "Experience":
                continue
            role, company = c.get("role", "").lower(), c.get("company", "").lower()
            if name and (name in role or name in company or (role and role in name) or (company and company in name)):
                out.append(SearchHit(c, 1.0))
        return out

    def _answer(self, st: ChatState) -> dict:
        # the visitor's own words decide which Interview Notes facts must be in context, whatever the agent searched
        have = {h.chunk["id"] for h in st["hits"]}
        topics = note_topics(st["message"])
        notes = [SearchHit(c, 1.0) for c in getattr(self.retriever.store, "chunks", []) or []
                 if topics and c.get("section") == "Interview Notes" and c.get("id") not in have
                 and any(_note_is(c, t) for t in topics)]
        if "POC to production" in topics:  # v26.5: the Spring Boot revamp's own role chunk comes with the POC note
            notes += [SearchHit(c, 1.0) for c in getattr(self.retriever.store, "chunks", []) or []
                      if c.get("company") == "MSI Global Pte Ltd" and c.get("id") not in have
                      and c.get("section") == "Experience"][:1]
        hits = (notes + list(st["hits"]))[: self.MAX_CONTEXT_CHUNKS]
        if not hits:
            log.info("no excerpts found for: %r", st["question"])
            st["trace"].add("Answer writer", "rules", detail="no matching excerpts: not in profile")
            return {"result": ChatResult(NOT_IN_PROFILE, grounded=False, intent=st.get("intent", "profile"))}
        pitch = st.get("intent") == "evaluative"
        llm = TracedLLM(self.llm, st["trace"], "Pitch writer" if pitch else "Answer writer")
        question = st["question"]
        if is_more_follow_up(st["message"], st["history"]):
            question = (f"{question}\n\nThis is a follow-up asking for MORE. The earlier answers in this conversation "
                        f"already gave some facts: do not repeat any of them. Pick the next 2 or 3 facts from CONTEXT "
                        f"that the earlier answers did not mention, on the same topic first (the same employer or "
                        f"project), then the nearest related work. Do not stop while CONTEXT still has an unused fact; "
                        f"reply exactly {NO_NEW} only if every fact in CONTEXT was already given.")
        draft = generate_answer(llm, question, hits, st["history"], pitch=pitch)
        if NO_NEW in draft:  # check the excerpts before giving up (v28.9)
            return {"result": self._unused_facts(st, hits)}
        if is_not_in_profile(draft) or not draft.strip():
            if fallback := self._note_answer(st, hits):
                return {"result": fallback}
            return {"result": ChatResult(NOT_IN_PROFILE, grounded=False, intent=st.get("intent", "profile"))}
        return {"draft": draft, "hits": hits}

    @staticmethod
    def _leadership_hit(hits: list[SearchHit]) -> SearchHit | None:
        return next((h for h in hits if _note_is(h.chunk, LEADERSHIP_NOTE)), None)

    def _leadership_answer(self, st: ChatState, hits: list[SearchHit]) -> ChatResult | None:
        """A leadership question whose draft failed, answered straight from the leadership note's own sentences
        (so every claim is in the profile), ending with the mentoring line. Never "not in profile" here."""
        hit = self._leadership_hit(hits)
        if not hit or not LEADERSHIP.search(st["message"]):
            return None
        facts = hit.chunk["text"].split("\n", 1)[1].split(":", 1)[1].strip()
        kept = [f"{s.strip()} [1]" for s in re.split(r"(?<=\.)\s+", facts) if s.strip() and "in person" not in s]
        text = " ".join(kept[:4])
        if MENTOR.search(st["message"]):
            text = f"{text}\n\n{MENTOR_LINE}"
        st["trace"].add("Answer writer", "rules", detail="leadership note: answered from its own sentences")
        return ChatResult(text, grounded=True, sources=[_sources([hit])[0] | {"n": 1}], intent=st.get("intent", "profile"))

    def _unused_facts(self, st: ChatState, hits: list[SearchHit], n: int = 3) -> ChatResult:
        """A "tell me more" the writer couldn't answer: the next facts from the retrieved excerpts that this chat hasn't
        given yet, same employer / project first; "That's everything" only when none is left (v28.9)."""
        told = _told(st["history"])
        focus = f"{st.get('question', '')} {st['message']} " + " ".join(
            m["content"] for m in st["history"][-2:] if m.get("role") == "user")
        def on_topic(h: SearchHit) -> bool:
            return any(v and v.lower() in focus.lower() for v in (h.chunk.get("company"), h.chunk.get("role")))
        picked: list[tuple[str, SearchHit]] = []
        for h in sorted(hits, key=lambda h: not on_topic(h)):
            for line in h.chunk.get("text", "").split("\n")[1:]:
                line = re.sub(r"^-\s*", "", line.strip())
                line = re.sub(r"^[^:]{2,60}:\s+", "", line)  # drop a "Label:" lead-in
                for x in _SENTENCE.split(line):
                    x = x.strip()
                    if len(x) < 25 or "in person" in x or x.startswith("Section:") or not x.endswith((".", "%")):
                        continue
                    if _drop_repeats(x, told + [f for f, _ in picked]).strip():
                        picked.append((x, h))
                    if len(picked) >= n:
                        break
                if len(picked) >= n:
                    break
            if len(picked) >= n:
                break
        if not picked:
            st["trace"].add("Answer writer", "rules", detail="follow-up: no unused fact left in the excerpts")
            return ChatResult(NOTHING_NEW_REPLY, grounded=False, intent="followup")
        used: list[SearchHit] = []
        for _, h in picked:
            if h not in used:
                used.append(h)
        text = " ".join(f"{x[:-1]} [{used.index(h) + 1}]." if x.endswith(".") else f"{x} [{used.index(h) + 1}]"
                        for x, h in picked)
        st["trace"].add("Answer writer", "rules", detail=f"follow-up: {len(picked)} unused fact(s) from the excerpts")
        return ChatResult(text, grounded=True, sources=[s | {"n": i} for i, s in enumerate(_sources(used), start=1)],
                          intent=st.get("intent", "profile"))

    def _add_fit(self, message: str, text: str, sources: list[dict]) -> tuple[str, list[dict]]:
        """One sentence matching the stack the visitor named to his work, citing the notes it comes from (Q30)."""
        low, msg, parts = text.lower(), message.lower(), []
        chunks = getattr(self.retriever.store, "chunks", []) or []
        for terms, fact, seen in FIT_FACTS:
            if not any(t in msg for t in terms) or seen in low:
                continue
            chunk = next((c for c in sorted(chunks, key=lambda c: c.get("section") != "Interview Notes")
                          if fact.lower() in c.get("text", "").lower()), None)
            if chunk is None:
                continue
            n = next((x["n"] for x in sources if x["id"] == chunk["id"]), None)
            if n is None:
                n = len(sources) + 1
                sources = sources + [_sources([SearchHit(chunk, 1.0)])[0] | {"n": n}]
            parts.append(f"{fact} [{n}]")
        if not parts:
            return text, sources
        sentence = f"For your stack, {' and '.join(parts)}."
        body, tail = text.rstrip(), ""
        if body.endswith(TECH_STACK_QUESTION):
            body, tail = body[: -len(TECH_STACK_QUESTION)].rstrip(), f"\n\n{TECH_STACK_QUESTION}"
        return f"{body} {sentence}{tail}", sources

    def _note_answer(self, st: ChatState, hits: list[SearchHit]) -> ChatResult | None:
        """A draft that failed on a question an Interview Note covers is answered from that note's own sentences,
        so every claim is in the profile and the visitor never gets "I don't have that" for it (v28)."""
        if lead := self._leadership_answer(st, hits):
            return lead
        high = next((h for h in hits if h.chunk.get("section") == "Highlights"), None) if st.get("strengths") else None
        bullets = [b[2:].strip() for b in high.chunk["text"].split("\n") if b.startswith("- ")][:4] if high else []
        if bullets:
            # "strengths and weaknesses?" with highlights retrieved: answer from them, never "not in profile" (v28.3, Q14)
            text = " ".join(f"{b[:-1]} [1]." if b.endswith(".") else f"{b} [1]." for b in bullets)
            st["trace"].add("Answer writer", "rules", detail="highlights: answered from his key achievements")
            return ChatResult(text, grounded=True, sources=[_sources([high])[0] | {"n": 1}],
                              intent=st.get("intent", "profile"))
        topics = note_topics(st["message"])
        hit = next((h for h in hits for t in topics if _note_is(h.chunk, t)), None)
        if hit is None:
            return None
        facts = hit.chunk["text"].split("\n", 1)[1].split(":", 1)[1].strip()
        sentences = [x.strip() for x in _SENTENCE.split(facts) if x.strip()]
        lines = [x for x in sentences if "in person" not in x][:8] + [x for x in sentences if "in person" in x][:1]
        text = " ".join(f"{x[:-1]} [1]." if x.endswith(".") else f"{x} [1]" for x in lines)
        st["trace"].add("Answer writer", "rules", detail="interview note: answered from its own sentences")
        return ChatResult(text, grounded=True, sources=[_sources([hit])[0] | {"n": 1}], intent=st.get("intent", "profile"))

    def _verify(self, st: ChatState) -> dict:
        hits, trace = st["hits"], st["trace"]
        grounded = check_grounding(st["draft"], hits, TracedLLM(self.llm, trace, "Fact-check · LLM judge"),
                                   TracedEmbedder(self.embedder, trace, "Fact-check · claim similarity"),
                                   self.min_claim_similarity, self.min_supported_ratio)
        kept = sum(c.supported for c in grounded.claims)
        for s in trace.steps:
            if s.step.startswith("Fact-check") and not s.detail.endswith("supported"):
                s.detail = f"{kept}/{len(grounded.claims)} claims supported"
        t0 = time.perf_counter()
        out = guard_output(grounded.answer, format_context(hits))
        trace.add("Output guardrail", "rules", ms=(time.perf_counter() - t0) * 1000,
                  detail=f"removed {len(out.removed)} sentence(s)" if out.removed else "passed")
        ok = grounded.grounded and out.text != NOT_IN_PROFILE
        text = _tidy_opening(out.text) if ok else out.text
        intent = st.get("intent", "profile")
        if ok:
            text = _drop_vacuous_choices(text)
        if ok and intent == "evaluative" and is_pitch(st["message"]) and not any(
                m.get("role") == "assistant" and TECH_STACK_QUESTION in m.get("content", "") for m in st["history"]):
            text = f"{text}\n\n{TECH_STACK_QUESTION}"  # asked once per conversation, after the checked facts
        if not ok:
            if fallback := self._note_answer(st, hits):
                return {"result": fallback}
            return {"result": ChatResult(text, grounded=False, intent=intent)}
        if MENTOR.search(st["message"]):
            text = _drop_mentoring_claims(text)  # no "guidance and support" style claims the profile doesn't make
        more = is_more_follow_up(st["message"], st["history"])
        if more:
            text = _drop_repeats(text, _told(st["history"]))
            if not strip_citations(text).strip():  # the draft only repeated: take unused facts from the excerpts
                return {"result": self._unused_facts(st, hits)}
        text, sources = renumber_citations(text, hits)
        if not more:  # a follow-up gives new facts only, so the topic's required facts aren't re-added
            text, sources = _ensure_examples(st["message"], text, sources, hits)
        if not more and is_pitch(st["message"]) and len(_stated_tech(st["message"])) >= 2:
            text, sources = self._add_fit(st["message"], text, sources)
        if MENTOR.search(st["message"]) and MENTOR_LINE not in text and self._leadership_hit(hits):
            text = _add_note(text, MENTOR_LINE)
        return {"result": ChatResult(text, grounded=True, sources=sources, intent=intent)}
