"""Builds providers from settings: openai | gemini | ollama (local), with offline stubs as the last resort."""
from __future__ import annotations

import logging

from ..config import Settings
from .base import Embedder, LLM, ProviderError, Voice
from .stub import StubEmbedder, StubLLM

log = logging.getLogger(__name__)


def _key_for(provider: str, s: Settings) -> str:
    return s.openai_api_key if provider == "openai" else s.gemini_api_key if provider == "gemini" else ""


def _local_embedder(s: Settings) -> Embedder:
    try:
        from .ollama_provider import SentenceTransformerEmbedder

        return SentenceTransformerEmbedder(s.local_embedding_model)
    except ProviderError as e:
        log.warning("%s: using offline stub embedder", e)
        return StubEmbedder()


def _ollama_embedder(s: Settings) -> Embedder:
    """Ollama embedding model if one is configured or installed, else local sentence-transformers."""
    from .ollama_provider import OllamaEmbedder, find_ollama_embedding_model, list_ollama_models

    model = s.ollama_embedding_model
    if not model:
        try:
            model = find_ollama_embedding_model(list_ollama_models(s.ollama_base_url)) or ""
        except ProviderError as e:
            log.warning("%s", e)
    if model:
        return OllamaEmbedder(s.ollama_base_url, model)
    log.info("No Ollama embedding model installed: using local sentence-transformers (%s)", s.local_embedding_model)
    return _local_embedder(s)


def get_embedder(s: Settings) -> Embedder:
    provider = s.effective_embedding_provider
    if provider == "stub":
        return StubEmbedder()
    if provider == "ollama":
        return _ollama_embedder(s)
    if provider == "local":
        return _local_embedder(s)
    if not _key_for(provider, s):
        log.warning("No API key for embedding provider %r: using offline stub embedder", provider)
        return StubEmbedder()
    if provider == "gemini":
        from .gemini_provider import GeminiEmbedder

        return GeminiEmbedder(s.gemini_api_key, s.gemini_embedding_model)
    from .openai_provider import OpenAIEmbedder

    return OpenAIEmbedder(s.openai_api_key, s.openai_embedding_model)


def get_llm(s: Settings) -> LLM:
    provider = s.llm_provider.lower()
    if provider == "ollama":
        from .ollama_provider import OllamaLLM, list_ollama_models

        try:
            installed = list_ollama_models(s.ollama_base_url)
        except ProviderError as e:
            log.warning("%s: using offline stub LLM", e)
            return StubLLM()
        if s.ollama_chat_model not in installed and f"{s.ollama_chat_model}:latest" not in installed:
            log.warning("Ollama model %r not installed (have: %s): using offline stub LLM",
                        s.ollama_chat_model, ", ".join(installed))
            return StubLLM()
        llm = OllamaLLM(s.ollama_base_url, s.ollama_chat_model)
        llm.warm_up()
        return llm
    if not _key_for(provider, s):
        log.warning("No API key for LLM provider %r: using offline stub LLM", provider)
        return StubLLM()
    if provider == "gemini":
        from .gemini_provider import GeminiLLM

        return GeminiLLM(s.gemini_api_key, s.gemini_chat_model)
    from .openai_provider import OpenAILLM

    return OpenAILLM(s.openai_api_key, s.openai_chat_model)


class FallbackVoice:
    """Tries each voice provider in order (OpenAI first, then Gemini)."""

    name = "fallback-voice"

    def __init__(self, voices: list[Voice]):
        self.voices = voices

    @property
    def available(self) -> bool:
        return bool(self.voices)

    def _run(self, op: str, *args):
        if not self.voices:
            raise ProviderError("Voice is unavailable: set OPENAI_API_KEY or GEMINI_API_KEY")
        errors = []
        for v in self.voices:
            try:
                return getattr(v, op)(*args)
            except ProviderError as e:
                log.warning("%s %s failed, trying next: %s", v.name, op, e)
                errors.append(str(e))
        raise ProviderError("; ".join(errors))

    def transcribe(self, audio: bytes, filename: str) -> str:
        return self._run("transcribe", audio, filename)

    def speak(self, text: str) -> tuple[bytes, str]:
        return self._run("speak", text)


def get_voice(s: Settings) -> FallbackVoice:
    voices: list[Voice] = []
    if s.openai_api_key:
        from .openai_provider import OpenAIVoice

        voices.append(OpenAIVoice(s.openai_api_key, s.openai_transcribe_model, s.openai_tts_model, s.openai_tts_voice))
    if s.gemini_api_key:
        from .gemini_provider import GeminiVoice

        voices.append(GeminiVoice(s.gemini_api_key, s.gemini_chat_model, s.gemini_tts_model, s.gemini_tts_voice))
    if s.llm_provider.lower() == "gemini":
        voices.reverse()
    return FallbackVoice(voices)
