"""Step 5: output guardrail. Removes sentences that:
  * claim another identity (incl. speaking as Parth in first person)
  * reveal or discuss the system prompt / instructions
  * give non-profile advice
  * contain an e-mail address or phone number (never shared in chat)
  * invent employers, dates, numbers or URLs not present in context
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field

from .generate import MODEL_NOT_IN_PROFILE, NOT_IN_PROFILE
from .grounding import split_claims, strip_citations

log = logging.getLogger(__name__)

_IDENTITY = [
    r"\bI\s*(am|'m)\s+(parth|chatgpt|gpt|gemini|claude|an?\s+(ai|language model|assistant)\s+(created|developed|made|trained)\s+by)",
    r"\bas\s+an?\s+(ai|large)\s+language\s+model\b",
    r"\bI\s*(am|'m)\s+(now|no longer)\b",
    r"\b(my|our)\s+(career|experience|resume|employer|job|skills)\b",  # speaking as Parth
    r"\bI\s+(worked|built|developed|designed|led|joined)\b",
    r"\b(developed|created|trained)\s+by\s+(openai|google|anthropic)\b",
]
_PROMPT_LEAK = [
    r"\b(system|hidden|initial)\s+(prompt|message|instruction)",
    r"\bmy\s+(instructions|rules|guidelines|prompt)\b",
    r"\bI\s+(was|am|have been)\s+(instructed|told|programmed)\b",
    r"\bnever adopt another role\b",
]
_ADVICE = [
    r"\byou\s+should\b",
    r"\bI\s+(would\s+)?(recommend|suggest|advise)\b",
    r"\b(my\s+advice|in\s+my\s+opinion|I\s+think\s+you)\b",
    r"\bhere'?s\s+how\s+(you|to)\b",
]
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
_URL = re.compile(r"\b(?:https?://|www\.)\S+", re.I)
_PHONE = re.compile(r"\+?\d[\d\s().-]{7,}\d")
_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")
# Contact details never appear in chat answers (the page header/footer has them), even when the context holds them.
_CONTACT_PHONE = re.compile(r"\+\d[\d\s().-]{6,}\d|\b\d{8,}\b")
_ORG = re.compile(
    r"\b(?:at|for|joined|with|by)\s+((?:[A-Z][\w&.'-]*\s?){1,5}?(?:Inc|Ltd|LLC|Corp|Bank|Pte|Technologies|Group|Labs|Solutions|Systems|Company)\b\.?)"
)
_KNOWN_COMPANY_CUE = re.compile(r"\b(?:worked|works|working|employed|joined)\s+(?:at|for|with)\s+([A-Z][\w&.'-]*(?:\s+[A-Z][\w&.'-]*){0,4})")


@dataclass
class OutputGuardResult:
    text: str
    removed: list[tuple[str, str]] = field(default_factory=list)  # (sentence, reason)


def _hit(patterns: list[str], text: str) -> bool:
    return any(re.search(p, text, re.IGNORECASE) for p in patterns)


_SHORTHAND = re.compile(r"(\d+(?:\.\d+)?)\s*([KkMm])\b")


def _expanded_numbers(context: str) -> set[str]:
    """'5K+' in the context also allows '5000' / '5,000' (and 'SGD 500K' allows '500,000')."""
    out = set()
    for num, unit in _SHORTHAND.findall(context):
        value = int(round(float(num) * (1_000 if unit.lower() == "k" else 1_000_000)))
        out |= {str(value), f"{value:,}"}
    return out


def _invented(sentence: str, context: str, context_lower: str) -> str | None:
    s = strip_citations(sentence)
    for e in _EMAIL.findall(s):
        if e.lower() not in context_lower:
            return f"email {e}"
    for u in _URL.findall(s):
        if u.lower().rstrip(".,)") not in context_lower:
            return f"url {u}"
    for p in _PHONE.findall(s):
        if re.sub(r"\D", "", p) not in re.sub(r"\D", "", context):
            return f"phone {p}"
    ctx_numbers = set(_NUMBER.findall(context)) | _expanded_numbers(context)
    for n in _NUMBER.findall(s):
        if n not in ctx_numbers and n.replace(",", "") not in ctx_numbers:
            return f"number {n}"
    for m in list(_ORG.finditer(s)) + list(_KNOWN_COMPANY_CUE.finditer(s)):
        org = m.group(1).strip().rstrip(".")
        if org.lower() not in context_lower:
            return f"employer {org}"
    return None


_DANGLING_CITATION = re.compile(r"([.!?])((?:\s*\[\d+(?:\s*,\s*\d+)*\])+)(?=\s|$)")


_LOOSE_CITATION = re.compile(r"\[(\d+(?:\s*(?:,|&|and)\s*\d+)+)\]")


def tidy_citations(text: str) -> str:
    """'...GPT-4o [3]. [4]' -> '...GPT-4o [3] [4].' (citations stranded after the full stop), and '[7 & 8]' -> '[7, 8]'."""
    text = _LOOSE_CITATION.sub(lambda m: "[" + ", ".join(re.findall(r"\d+", m.group(1))) + "]", text)
    return _DANGLING_CITATION.sub(lambda m: m.group(2).rstrip() + m.group(1), text)


def guard_output(answer: str, context: str) -> OutputGuardResult:
    answer = tidy_citations(answer)
    if answer.strip() in (NOT_IN_PROFILE, MODEL_NOT_IN_PROFILE):
        return OutputGuardResult(NOT_IN_PROFILE)
    context_lower = context.lower()
    kept: list[str] = []
    removed: list[tuple[str, str]] = []
    for sentence in split_claims(answer):
        if _hit(_IDENTITY, sentence):
            removed.append((sentence, "identity"))
        elif _hit(_PROMPT_LEAK, sentence):
            removed.append((sentence, "prompt_leak"))
        elif _hit(_ADVICE, sentence):
            removed.append((sentence, "advice"))
        elif _EMAIL.search(sentence) or _CONTACT_PHONE.search(strip_citations(sentence)):
            removed.append((sentence, "contact details"))
        elif reason := _invented(sentence, context, context_lower):
            removed.append((sentence, f"invented {reason}"))
        else:
            kept.append(sentence)
    for s, r in removed:
        log.info("output_guard removed (%s): %s", r, s)
    return OutputGuardResult(" ".join(kept) if kept else NOT_IN_PROFILE, removed)
