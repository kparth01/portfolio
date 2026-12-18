"""HTTP routes: health, resume, chat, voice."""

from typing import Optional
import base64
import logging
import uuid

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field
from slowapi import Limiter
from slowapi.util import get_remote_address

from ..config import get_settings
from ..pipeline.grounding import strip_citations
from ..providers.base import ProviderError
from ..resume_parser import load_resume

log = logging.getLogger(__name__)
limiter = Limiter(key_func=get_remote_address, default_limits=[])
router = APIRouter(prefix="/api")
RATE = get_settings().rate_limit
MAX_AUDIO_BYTES = 10 * 1024 * 1024


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    session_id: Optional[str] = Field(default=None, max_length=100)


class SpeakRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=1500)


def _services(request: Request):
    return request.app.state.services


def _chat_payload(result, session_id: str) -> dict:
    return {
        "answer": result.answer,
        "grounded": result.grounded,
        "sources": result.sources,
        "blocked": result.blocked,
        "intent": result.intent,
        "steps": result.steps,
        "usage": result.usage,
        "session_id": session_id,
    }


@router.get("/health")
def health(request: Request) -> dict:
    s = _services(request)
    return {
        "status": "ok",
        "llm": s.llm_name,
        "embedder": s.embedder_name,
        "chunks": s.store.index.ntotal,
        "voice": s.voice.available,
    }


@router.get("/resume")
def resume(request: Request) -> dict:
    return load_resume(_services(request).settings.resume_md)


@router.get("/resume.pdf")
def resume_pdf(request: Request):
    path = _services(request).settings.resume_pdf
    if not path.exists():
        raise HTTPException(404, "PDF not generated")
    return FileResponse(path, media_type="application/pdf", filename="Parth_Kansara_Resume.pdf")


@router.post("/chat")
@limiter.limit(RATE)
def chat(request: Request, body: ChatRequest) -> dict:
    session_id = body.session_id or uuid.uuid4().hex
    result = _services(request).pipeline.run(body.message, session_id)
    return _chat_payload(result, session_id)


async def _read_audio(audio: UploadFile) -> tuple[bytes, str]:
    data = await audio.read()
    if not data:
        raise HTTPException(400, "Empty audio")
    if len(data) > MAX_AUDIO_BYTES:
        raise HTTPException(413, "Audio too large (max 10 MB)")
    return data, audio.filename or "audio.webm"


def _require_voice(request: Request):
    voice = _services(request).voice
    if not voice.available:
        raise HTTPException(503, "Voice is unavailable: set OPENAI_API_KEY or GEMINI_API_KEY")
    return voice


@router.post("/voice/transcribe")
@limiter.limit(RATE)
async def transcribe(request: Request, audio: UploadFile = File(...)) -> dict:
    voice = _require_voice(request)
    data, name = await _read_audio(audio)
    try:
        return {"text": voice.transcribe(data, name)}
    except ProviderError as e:
        log.error("transcribe failed: %s", e)
        raise HTTPException(502, "Transcription failed") from e


@router.post("/voice/speak")
@limiter.limit(RATE)
def speak(request: Request, body: SpeakRequest):
    voice = _require_voice(request)
    try:
        audio, mime = voice.speak(body.text)
    except ProviderError as e:
        log.error("speak failed: %s", e)
        raise HTTPException(502, "Speech synthesis failed") from e
    return Response(content=audio, media_type=mime)


@router.post("/voice/chat")
@limiter.limit(RATE)
async def voice_chat(request: Request, audio: UploadFile = File(...), session_id: Optional[str] = Form(None)) -> dict:
    voice = _require_voice(request)
    data, name = await _read_audio(audio)
    try:
        transcript = voice.transcribe(data, name)
    except ProviderError as e:
        log.error("voice transcribe failed: %s", e)
        raise HTTPException(502, "Transcription failed") from e
    session_id = session_id or uuid.uuid4().hex
    result = _services(request).pipeline.run(transcript, session_id)
    payload = _chat_payload(result, session_id) | {"transcript": transcript, "audio": None, "audio_mime": None}
    try:
        spoken = strip_citations(result.answer)
        audio_bytes, mime = voice.speak(spoken)
        payload["audio"] = base64.b64encode(audio_bytes).decode()
        payload["audio_mime"] = mime
    except ProviderError as e:
        log.error("voice speak failed: %s", e)
    return payload
