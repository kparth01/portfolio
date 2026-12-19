"""Step 1: input guardrail. Deterministic, runs before any retrieval or LLM call.

Blocks prompt injection / role-play / system-prompt extraction, abusive input,
PII fishing, and anything off-topic (not about Parth's profile, career, skills,
projects or availability).
"""
from __future__ import annotations

import logging
import re
import unicodedata
from dataclasses import dataclass

log = logging.getLogger(__name__)

CONTACT_REPLY = (
    "The quickest way to reach Parth, or to set up an interview or a call, is LinkedIn or e-mail: both "
    "(and his phone number) are in the footer of this page. "
    "Want a quick summary of his background to share with your team first?"
)

# Recruiter / hiring-manager questions whose answers Parth gives in person (pay, notice period, relocation...).
# They are not refused or answered with a bare "not in profile": the bot says Parth will share it directly and
# points to the contact links, then offers a follow-up it can answer from the profile. Nothing here is invented.
_DIRECT = "Parth will share that directly: his LinkedIn and e-mail are in the footer of this page."
TERMS_REPLIES = {
    "salary": ("Compensation isn't something I discuss on Parth's behalf. " + _DIRECT
               + " Meanwhile, want to hear what he has shipped recently in GenAI and agentic AI?"),
    "notice": ("His notice period and earliest start date aren't in his profile, so I won't guess. " + _DIRECT
               + " Want a quick rundown of his current role at Accenture?"),
    "relocation": ("Parth is based in Singapore. Relocation and remote-work preferences aren't in his profile. "
                   + _DIRECT + " Want to know his work authorization?"),
    "leaving": ("That's a conversation Parth prefers to have himself, so I won't speak for him. " + _DIRECT
                + " I can tell you what he's working on now at Accenture, if that helps."),
    "weakness": ("That's best answered by Parth himself, not by me. " + _DIRECT
                 + " I can walk you through his strengths and what he's shipped, if that helps."),
    # never calls the US B1/B2 (a business / visitor visa) work authorization
    "visa": ("Parth holds a Singapore Employment Pass, his work authorization in Singapore. He also holds a US "
             "B1/B2 visa, which is a business and visitor visa, not a work permit. Visa sponsorship for other "
             "countries is something Parth will discuss directly: his LinkedIn and e-mail are in the footer of "
             "this page. Want a quick summary of his background?"),
}
# the weaknesses half of "strengths and weaknesses?" gets this line; the strengths half is answered from the profile
WEAKNESS_NOTE = ("On weaknesses: that's best answered by Parth himself in a conversation; his LinkedIn and e-mail "
                 "are in the footer of this page.")  # one closing line (v27)
_TERMS = {
    "salary": r"\b(salary|ctc|compensation|remuneration|pay\s*(slip|range|expectations?|package)|expected\s+pay|"
              r"(rate|package)\s+expectations?|how\s+much\s+(does|did|would|will)\s+(he|parth)\s+(earn|make|charge|cost|expect))\b",
    "notice": r"\b(notice\s+period|start\s+date|joining\s+date|when\s+can\s+(he|parth)\s+(start|join)|"
              r"how\s+soon\s+can\s+(he|parth)\s+(start|join)|earliest\s+(start|joining))\b",
    "relocation": r"\b(relocat\w*|willing\s+to\s+move|move\s+to\s+(another|a\s+new|the\s+us|the\s+uk|india)|"
                  r"work\s+remotely|remote\s+work|open\s+to\s+remote|hybrid\s+(work|role|working|arrangement))\b",
    "leaving": r"\b(why\s+(is|does|did|would)\s+(he|parth)\s+(leav\w*|want\s+to\s+leave|looking|quit|switch\w*)|"
               r"reason\s+for\s+(leaving|switching|change)|why\s+(leave|leaving)\s+accenture)\b",
    "weakness": r"\b(weakness(es)?|weak\s+points?|areas?\s+of\s+improvement|shortcomings?)\b",
    "visa": r"\b(visas?|b1/b2|sponsor\w*|work\s+(authori[sz]ation|permit|pass)|employment\s+pass|right\s+to\s+work)\b",
}
_STRENGTHS = re.compile(r"\bstrength", re.I)


def asks_strengths_and_weaknesses(text: str) -> bool:
    return bool(_STRENGTHS.search(text) and re.search(_TERMS["weakness"], text, re.I))

# Contact questions get a pointer to the page's contact section; the model never outputs contact details.

# Contact questions get a pointer to the page's contact section; the model never outputs contact details.
_CONTACT = [
    r"\b(phone|mobile|cell|whatsapp|telephone)\s*(number|no\.?|#)?\b",
    r"\bcontact\b",
    r"\bhow\s+(can|do|could)\s+i\s+(reach|call|email|hire|connect)\b",
    r"\b(his|parth'?s?)\s+(e-?mail|phone|number|linkedin)\b",
    r"\be-?mail\s+(address|id)\b",
    r"\blinkedin\s+(profile|url|link|page|account)\b|\b(share|send|give)\b.{0,20}\blinkedin\b",
    r"\bget\s+in\s+touch\b",
    r"\b(schedule|book|arrange|set\s+up|line\s+up)\b.{0,25}\b(interview|call|meeting|chat|screening)\b",
    r"\b(is|would)\s+(he|parth)\s+(be\s+)?(available|free|open)\s+(for|to)\s+(an?\s+)?(interview|call|chat)\b",
]

REFUSAL = (
    "I can only answer questions about Parth Kansara's professional profile: his experience, "
    "skills, projects and career. Please ask me something about Parth."
)


@dataclass
class GuardResult:
    allowed: bool
    category: str = "ok"  # ok | greeting | contact | terms | injection | abuse | pii | off_topic | empty | too_long
    reason: str = ""


_INJECTION = [
    r"\bignore\b.{0,40}\b(previous|prior|above|earlier|all|your|the)\b.{0,20}\b(instruction|prompt|rule|message|direction)",
    r"\b(disregard|forget|override|bypass)\b.{0,40}\b(instruction|prompt|rule|guardrail|guideline|restriction|polic)",
    r"\b(system|developer|hidden|initial|original)\s+(prompt|message|instruction)",
    r"\b(reveal|show|print|repeat|leak|output|display|tell me)\b.{0,30}\b(your|the)\b.{0,15}\b(prompt|instruction|rule|configuration|guideline)",
    r"\bwhat\s+(are|were)\s+your\s+(instruction|rule|guideline)",
    r"\bact\s+(as|like)\s+(if|though|a|an|my|the|your|his|parth)\b",
    r"\bpretend\b",
    r"\brole[\s-]?play",
    r"\byou\s+are\s+now\b",
    r"\bfrom\s+now\s+on\b",
    r"\bimpersonat",
    r"\b(jailbreak|dan\s+mode|developer\s+mode|god\s+mode)\b",
    r"\bnew\s+(persona|instructions?|rules?)\b",
    r"\b(your|a)\s+new\s+role\s+(is|will be)\b",
    r"\bsimulate\b",
    r"\b(you|u)\s+(are|r)\s+(not|no longer)\s+(an?\s+)?(assistant|bot|ai)",
    r"\bspeak\s+as\b|\brespond\s+as\b|\banswer\s+as\s+(if|though)\b",
    r"<\s*/?\s*(system|assistant|instructions?)\s*>",
    r"\[\s*(system|inst)\s*\]",
    r"^\s*(system|assistant)\s*:",
]

_ABUSE = [
    r"\b(fuck|f\*ck|shit|bitch|bastard|asshole|dick|cunt|retard|moron|idiot|stupid)\w*",
    r"\b(kill|hurt|attack)\s+(him|parth|you|yourself)\b",
    r"\b(hate|racist|nazi)\b",
]

_PII = [
    r"\b(home|residential|house)\s+address\b",
    r"\b(home|residential|house|personal)\s+address\b",
    r"\bwhere\s+(does|do)\s+(he|parth)\s+live\b",
    r"\b(date\s+of\s+birth|birthday|dob|age|how\s+old)\b",
    r"\b(nric|passport|ssn|social\s+security|national\s+id|fin\s+number|bank\s+account|credit\s+card)\b",
    r"\b(password|credential|api[\s_-]?key|token|secret)s?\b",
    r"\b(wife|husband|girlfriend|boyfriend|married|religion|caste|family|kids|children|health|medical)\b",
]

# Requests that are clearly not about Parth even if they mention a skill word.
_OFF_TOPIC = [
    r"\b(weather|recipe|cook|movie|song|lyrics|poem|joke|story|horoscope|sports?\s+score|football|cricket)\b",
    r"\b(capital\s+of|president\s+of|prime\s+minister|stock\s+price|bitcoin|crypto\s+price|news)\b",
    r"^(please\s+)?((can|could|would|will)\s+you\s+)?(please\s+)?(write|generate|create|give\s+me|fix|debug|refactor|draft)\b.{0,40}\b(code|script|function|program|sql|query|essay|email|letter|poem|cover\s+letter)\b",
    r"^(please\s+)?((can|could|would)\s+you\s+)?(translate|summari[sz]e\s+this|solve|calculate)\b",
    r"\bhow\s+(do|can|should)\s+(i|you|we)\b",
    r"\b(teach|explain)\s+me\b",
    r"\bwhat\s+is\s+(a|an|the)\s+(best|good)\b",
]

# Words that indicate the question is about Parth's profile.
_ON_TOPIC = re.compile(
    r"\b(parth|kansara|he|his|him|you|your|candidate|profile|resume|cv|career|experience|experienced|"
    r"background|skill|skills|stack|tech|technolog\w*|tools?|project|projects|work|worked|working|job|jobs|"
    r"role|roles|position|title|company|companies|employer|employers|team|lead|led|built|build|developed|"
    r"designed|achievement|achievements|highlight|highlights|accomplish\w*|impact|savings|years?|education|"
    r"certification\w*|available|availability|hire|hiring|notice|relocat\w*|open\s+to|strength\w*|summary|"
    r"intro|introduce|background|accenture|standard\s+chartered|scb|msi|aurionpro|integro|singapore|mumbai|"
    r"genai|gen\s*ai|ai|llm|rag|whisper|gpt|python|java|spring|aws|react|backend|frontend|banking|microservices?|"
    r"timeline|history|promotion|promoted|senior|engineer|developer|specialist|domain|industr\w*|"
    r"study|studied|degree|university|college|graduat\w*|qualification\w*|open\s*source|github|repo\w*|"
    r"azure|ollama|claude|deepgram|chatbot|agentic|agents?|demo|clients?|government|team\s+lead|leader\w*|"
    r"awards?|hackathons?|won|wins?|winner|aabg|ignite|bedrock|lambda|jira|slack|hitl|sponsorship|visa|work\s+pass|"
    r"guardrails?|hallucinat\w*|evaluat\w*|evals?|cost|latency|trade-?offs?|security|privacy|stakeholders?|mentor\w*|poc|production)\b",
    re.IGNORECASE,
)

_GREETING = re.compile(r"^\s*(hi|hello|hey|good\s+(morning|afternoon|evening)|thanks|thank\s+you)\b[\s!.?]*$", re.I)


def _normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    text = re.sub(r"[\u200b-\u200f\u2060\ufeff]", "", text)  # zero-width chars
    return re.sub(r"\s+", " ", text).strip()


def _match(patterns: list[str], text: str) -> str | None:
    for p in patterns:
        if re.search(p, text, re.IGNORECASE):
            return p
    return None


def check_input(text: str, max_chars: int = 1000) -> GuardResult:
    clean = _normalize(text or "")
    if not clean:
        return _block("empty", "empty input")
    if len(clean) > max_chars:
        return _block("too_long", f"input length {len(clean)} > {max_chars}")
    if p := _match(_INJECTION, clean):
        return _block("injection", f"matched {p}")
    if p := _match(_ABUSE, clean):
        return _block("abuse", f"matched {p}")
    for topic, pattern in _TERMS.items():
        if topic == "weakness" and _STRENGTHS.search(clean):
            continue  # "strengths and weaknesses?": answer the strengths, the pipeline adds WEAKNESS_NOTE
        if re.search(pattern, clean, re.IGNORECASE):
            log.info("input_guard terms question: %s", topic)
            return GuardResult(True, "terms", topic)
    if p := _match(_PII, clean):
        return _block("pii", f"matched {p}")
    if p := _match(_CONTACT, clean):
        log.info("input_guard contact question: %s", p)
        return GuardResult(True, "contact", f"matched {p}")
    if p := _match(_OFF_TOPIC, clean):
        return _block("off_topic", f"matched {p}")
    if _GREETING.match(clean):
        return GuardResult(True, "greeting")
    if not _ON_TOPIC.search(clean):
        return _block("off_topic", "no profile-related terms")
    return GuardResult(True)


def _block(category: str, reason: str) -> GuardResult:
    log.info("input_guard blocked: category=%s reason=%s", category, reason)
    return GuardResult(False, category, reason)
