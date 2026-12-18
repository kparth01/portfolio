"""OpenAI chat, embeddings, transcription and TTS."""
from __future__ import annotations

import io
from typing import Sequence

import numpy as np

from .base import LLMReply, Message, ProviderError


class _OpenAIBase:
    def __init__(self, api_key: str):
        from openai import OpenAI

        self.client = OpenAI(api_key=api_key, timeout=60)


class OpenAIEmbedder(_OpenAIBase):
    def __init__(self, api_key: str, model: str):
        super().__init__(api_key)
        self.model = model
        self.name = f"openai:{model}"

    def embed(self, texts: Sequence[str]) -> np.ndarray:
        try:
            resp = self.client.embeddings.create(model=self.model, input=list(texts))
        except Exception as e:  # noqa: BLE001
            raise ProviderError(f"OpenAI embedding failed: {e}") from e
        return np.array([d.embedding for d in resp.data], dtype=np.float32)


class OpenAILLM(_OpenAIBase):
    def __init__(self, api_key: str, model: str):
        super().__init__(api_key)
        self.model = model
        self.name = f"openai:{model}"

    def chat(self, messages: list[Message], temperature: float = 0.0, max_tokens: int = 400,
             json_mode: bool = False) -> LLMReply:
        extra = {"response_format": {"type": "json_object"}} if json_mode else {}
        try:
            resp = self.client.chat.completions.create(
                model=self.model, messages=messages, temperature=temperature, max_tokens=max_tokens, **extra
            )
        except Exception as e:  # noqa: BLE001
            raise ProviderError(f"OpenAI chat failed: {e}") from e
        usage = resp.usage
        return LLMReply((resp.choices[0].message.content or "").strip(),
                        getattr(usage, "prompt_tokens", 0) or 0, getattr(usage, "completion_tokens", 0) or 0)

    def complete(self, messages: list[Message], temperature: float = 0.0, max_tokens: int = 400) -> str:
        return self.chat(messages, temperature, max_tokens).text


class OpenAIVoice(_OpenAIBase):
    def __init__(self, api_key: str, transcribe_model: str, tts_model: str, voice: str):
        super().__init__(api_key)
        self.transcribe_model = transcribe_model
        self.tts_model = tts_model
        self.voice = voice
        self.name = "openai-voice"

    def transcribe(self, audio: bytes, filename: str) -> str:
        buf = io.BytesIO(audio)
        buf.name = filename
        try:
            resp = self.client.audio.transcriptions.create(model=self.transcribe_model, file=buf)
        except Exception as e:  # noqa: BLE001
            raise ProviderError(f"OpenAI transcription failed: {e}") from e
        return (resp.text or "").strip()

    def speak(self, text: str) -> tuple[bytes, str]:
        try:
            resp = self.client.audio.speech.create(
                model=self.tts_model, voice=self.voice, input=text, response_format="mp3"
            )
        except Exception as e:  # noqa: BLE001
            raise ProviderError(f"OpenAI TTS failed: {e}") from e
        return resp.content, "audio/mpeg"
