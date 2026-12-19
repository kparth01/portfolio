"""HTTP routes: health, resume, credibility, chat (plain and streamed), voice."""

from typing import Optional
import base64
import hmac
import json
import logging
import queue
import re
import threading
import time
import urllib.request
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, Response, StreamingResponse
from pydantic import BaseModel, Field
from slowapi import Limiter
from slowapi.util import get_remote_address

from ..config import get_settings
from .chat_limit import enforce_chat_limit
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


@router.get("/admin/conversations", include_in_schema=False)
@limiter.limit("10/minute")
def conversations(request: Request) -> Response:
    """Parth's private download of the conversation log (v28.10): needs 'Authorization: Bearer <LOG_API_TOKEN>'.
    With no LOG_API_TOKEN set the endpoint does not exist (404)."""
    token = get_settings().log_api_token
    if not token:
        raise HTTPException(404, "Not Found")
    given = request.headers.get("authorization", "").removeprefix("Bearer ").strip()
    if not hmac.compare_digest(given.encode(), token.encode()):
        raise HTTPException(401, "Unauthorized")
    log_file = _services(request).pipeline.convo_log
    return Response(content=log_file.read() if log_file else "", media_type="text/plain; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="conversations.txt"', "Cache-Control": "no-store"})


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


@router.post("/chat", dependencies=[Depends(enforce_chat_limit)])
@limiter.limit(RATE)
def chat(request: Request, body: ChatRequest) -> dict:
    session_id = body.session_id or uuid.uuid4().hex
    result = _services(request).pipeline.run(body.message, session_id)
    return _chat_payload(result, session_id)


def _sse(event: str, data) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


STREAM_CHUNK_DELAY = 0.02  # seconds between answer chunks


@router.post("/chat/stream", dependencies=[Depends(enforce_chat_limit)])
@limiter.limit(RATE)
def chat_stream(request: Request, body: ChatRequest):
    """Server-sent events: `step` as each agent step completes, then the answer in `token` chunks, then `done`
    with the full payload. The answer is streamed only after the fact-check and output guardrail have run, so
    nothing unchecked ever reaches the visitor."""
    session_id = body.session_id or uuid.uuid4().hex
    pipeline = _services(request).pipeline
    events: "queue.Queue[tuple[str, object]]" = queue.Queue()

    def work() -> None:
        try:
            result = pipeline.run(body.message, session_id, on_step=lambda st: events.put(("step", st)))
            events.put(("result", result))
        except Exception as e:  # noqa: BLE001
            log.exception("stream chat failed")
            events.put(("error", str(e)))

    threading.Thread(target=work, daemon=True).start()

    def gen():
        while True:
            kind, item = events.get()
            if kind == "step":
                yield _sse("step", item)
            elif kind == "error":
                yield _sse("error", {"detail": "Sorry, I couldn't answer that right now."})
                return
            else:
                payload = _chat_payload(item, session_id)
                for piece in re.findall(r"\S+\s*", payload["answer"]):
                    yield _sse("token", piece)
                    time.sleep(STREAM_CHUNK_DELAY)
                yield _sse("done", payload)
                return

    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# Ollama Codex install count, read from the VS Code Marketplace's public API and cached. The site shows the count
# only when this lookup succeeded, so it is always a verified number, never a hard-coded one.
MARKETPLACE_ID = "kparth01.ollama-codex"
_CRED_TTL = 6 * 3600
_cred_cache: dict = {"at": 0.0, "installs": None}


def fetch_marketplace_installs(ext_id: str = MARKETPLACE_ID, timeout: float = 4.0) -> Optional[int]:
    body = json.dumps({"filters": [{"criteria": [{"filterType": 7, "value": ext_id}]}], "flags": 914}).encode()
    req = urllib.request.Request(
        "https://marketplace.visualstudio.com/_apis/public/gallery/extensionquery", data=body, method="POST",
        headers={"Content-Type": "application/json", "Accept": "application/json;api-version=3.0-preview.1"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.load(r)
        ext = data["results"][0]["extensions"][0]
        stats = {s["statisticName"]: s["value"] for s in ext.get("statistics", [])}
        return int(stats["install"]) if "install" in stats else None
    except Exception as e:  # noqa: BLE001
        log.warning("marketplace lookup failed: %s", e)
        return None


@router.get("/credibility")
def credibility() -> dict:
    now = time.time()
    if now - _cred_cache["at"] > _CRED_TTL or _cred_cache["installs"] is None and now - _cred_cache["at"] > 300:
        installs = fetch_marketplace_installs()
        _cred_cache.update(at=now, installs=installs if installs is not None else _cred_cache["installs"])
    return {"ollama_codex_installs": _cred_cache["installs"], "source": "VS Code Marketplace"}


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


@router.post("/voice/chat", dependencies=[Depends(enforce_chat_limit)])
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
