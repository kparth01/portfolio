"""Google Gemini chat, embeddings, transcription and TTS (google-genai SDK)."""
from __future__ import annotations

import io
import mimetypes
import wave
from typing import Sequence

import numpy as np

from .base import LLMReply, Message, ProviderError


class _GeminiBase:
    def __init__(self, api_key: str):
        from google import genai

        self.client = genai.Client(api_key=api_key)


class GeminiEmbedder(_GeminiBase):
    def __init__(self, api_key: str, model: str):
        super().__init__(api_key)
        self.model = model
        self.name = f"gemini:{model}"

    def embed(self, texts: Sequence[str]) -> np.ndarray:
        try:
            resp = self.client.models.embed_content(model=self.model, contents=list(texts))
        except Exception as e:  # noqa: BLE001
            raise ProviderError(f"Gemini embedding failed: {e}") from e
        return np.array([e.values for e in resp.embeddings], dtype=np.float32)


class GeminiLLM(_GeminiBase):
    def __init__(self, api_key: str, model: str):
        super().__init__(api_key)
        self.model = model
        self.name = f"gemini:{model}"

    def complete(self, messages: list[Message], temperature: float = 0.0, max_tokens: int = 400) -> str:
        return self.chat(messages, temperature, max_tokens).text

    def chat(self, messages: list[Message], temperature: float = 0.0, max_tokens: int = 400,
             json_mode: bool = False) -> LLMReply:
        from google.genai import types

        system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
        contents = [
            types.Content(role="model" if m["role"] == "assistant" else "user", parts=[types.Part(text=m["content"])])
            for m in messages
            if m["role"] != "system"
        ]
        try:
            resp = self.client.models.generate_content(
                model=self.model,
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=system or None,
                    temperature=temperature,
                    max_output_tokens=max_tokens,
                    response_mime_type="application/json" if json_mode else None,
                ),
            )
        except Exception as e:  # noqa: BLE001
            raise ProviderError(f"Gemini chat failed: {e}") from e
        meta = getattr(resp, "usage_metadata", None)
        return LLMReply((resp.text or "").strip(), getattr(meta, "prompt_token_count", 0) or 0,
                        getattr(meta, "candidates_token_count", 0) or 0)


class GeminiVoice(_GeminiBase):
    def __init__(self, api_key: str, chat_model: str, tts_model: str, voice: str):
        super().__init__(api_key)
        self.chat_model = chat_model
        self.tts_model = tts_model
        self.voice = voice
        self.name = "gemini-voice"

    def transcribe(self, audio: bytes, filename: str) -> str:
        from google.genai import types

        mime = mimetypes.guess_type(filename)[0] or "audio/webm"
        try:
            resp = self.client.models.generate_content(
                model=self.chat_model,
                contents=[
                    "Transcribe this audio verbatim. Return only the transcript text.",
                    types.Part.from_bytes(data=audio, mime_type=mime),
                ],
            )
        except Exception as e:  # noqa: BLE001
            raise ProviderError(f"Gemini transcription failed: {e}") from e
        return (resp.text or "").strip()

    def speak(self, text: str) -> tuple[bytes, str]:
        from google.genai import types

        try:
            resp = self.client.models.generate_content(
                model=self.tts_model,
                contents=text,
                config=types.GenerateContentConfig(
                    response_modalities=["AUDIO"],
                    speech_config=types.SpeechConfig(
                        voice_config=types.VoiceConfig(
                            prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=self.voice)
                        )
                    ),
                ),
            )
            pcm = resp.candidates[0].content.parts[0].inline_data.data
        except Exception as e:  # noqa: BLE001
            raise ProviderError(f"Gemini TTS failed: {e}") from e
        # Gemini returns raw 24kHz 16-bit mono PCM: wrap it as WAV.
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(24000)
            wf.writeframes(pcm)
        return buf.getvalue(), "audio/wav"
