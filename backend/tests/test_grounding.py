from app.pipeline.generate import NOT_IN_PROFILE
from app.pipeline.grounding import _parse_judge, check_grounding, split_claims, strip_citations
from tests.conftest import FakeLLM, hit

HITS = [
    hit("Senior AI Engineer at Accenture. Whisper and GPT pipeline for call-center audio.", id="c1"),
    hit("Software Developer at Aurionpro. Bank automation with Java and Spring delivering savings.", id="c2",
        role="Software Developer", company="Aurionpro"),
]


def test_split_claims_keeps_citations_and_abbreviations():
    ans = "He was a Sr. Software Developer at SCB [1]. He used Spring Boot [2]! Did he? Yes."
    claims = split_claims(ans)
    assert claims[0] == "He was a Sr. Software Developer at SCB [1]."
    assert claims[1] == "He used Spring Boot [2]!"
    assert len(claims) == 4


def test_strip_citations():
    assert strip_citations("Built X [1, 2].") == "Built X."


def test_parse_judge_tolerates_formats():
    assert _parse_judge("1. yes\n2) No\n3: YES\nnoise", 4) == [True, False, True, False]


def test_all_claims_supported(keyword_embedder):
    llm = FakeLLM(["1. yes\n2. yes"])
    answer = "He built a Whisper and GPT pipeline at Accenture [1]. He automated bank work with Java and Spring [2]."
    r = check_grounding(answer, HITS, llm, keyword_embedder, min_similarity=0.25)
    assert r.grounded and not r.fallback
    assert r.answer == answer
    # judge prompt contains context and numbered claims (citations stripped)
    prompt = llm.calls[0][-1]["content"]
    assert "CONTEXT:" in prompt and "1. He built a Whisper and GPT pipeline at Accenture." in prompt


def test_unsupported_claim_is_removed(keyword_embedder):
    llm = FakeLLM(["1. yes\n2. yes\n3. no"])
    answer = ("He built a Whisper and GPT pipeline at Accenture [1]. He used Java and Spring at the bank [2]. "
              "He also worked at Google on Java [2].")
    r = check_grounding(answer, HITS, llm, keyword_embedder)
    assert r.grounded
    assert "Google" not in r.answer
    assert [c.supported for c in r.claims] == [True, True, False]


def test_low_similarity_claim_removed_even_if_judge_says_yes(keyword_embedder):
    llm = FakeLLM(["1. yes\n2. yes"])
    answer = "He built a Whisper and GPT pipeline at Accenture [1]. He enjoys cooking [1]."
    r = check_grounding(answer, HITS, llm, keyword_embedder, min_similarity=0.25)
    assert r.grounded and "cooking" not in r.answer
    assert r.claims[1].judge_supported and not r.claims[1].supported


def test_mostly_unsupported_falls_back(keyword_embedder):
    llm = FakeLLM(["1. yes\n2. no\n3. no"])
    answer = "He used Whisper at Accenture [1]. He founded Google [1]. He was a cooking champion [2]."
    r = check_grounding(answer, HITS, llm, keyword_embedder)
    assert r.fallback and not r.grounded
    assert r.answer == NOT_IN_PROFILE


def test_not_in_profile_answer_short_circuits(keyword_embedder):
    llm = FakeLLM()
    r = check_grounding(NOT_IN_PROFILE, HITS, llm, keyword_embedder)
    assert r.fallback and not llm.calls


def test_judge_failure_treated_as_unsupported(keyword_embedder):
    from app.providers.base import ProviderError

    class Boom:
        name = "boom"

        def complete(self, *a, **k):
            raise ProviderError("down")

    r = check_grounding("He used Whisper at Accenture [1].", HITS, Boom(), keyword_embedder)
    assert r.fallback and r.answer == NOT_IN_PROFILE
