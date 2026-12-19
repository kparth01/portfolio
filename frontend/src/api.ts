import type { AgentStep, ChatResponse, Resume } from "./types";

const BASE = import.meta.env.VITE_API_BASE ?? "";

/** The backend's per-visitor chat limit (30 questions in 10 minutes, then 30 minutes closed). */
export class ChatLimitError extends Error {
  constructor(public reopensAt: number) {
    super("Chat limit reached.");
  }
}

async function handle<T>(res: Response): Promise<T> {
  if (res.status === 429) {
    let reopensAt = Date.now() + Number(res.headers.get("Retry-After") ?? 60) * 1000;
    try {
      const body = await res.json();
      if (body?.detail?.reopens_at) reopensAt = body.detail.reopens_at * 1000;
    } catch {
      /* ignore */
    }
    throw new ChatLimitError(reopensAt);
  }
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body?.detail) detail = typeof body.detail === "string" ? body.detail : detail;
    } catch {
      /* ignore */
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const PDF_URL = `${BASE}/api/resume.pdf`;

export interface Health {
  status: string;
  llm: string;
  embedder: string;
  chunks: number;
  voice: boolean;
}

export async function fetchHealth(): Promise<Health> {
  return handle<Health>(await fetch(`${BASE}/api/health`));
}

export async function fetchResume(): Promise<Resume> {
  return handle<Resume>(await fetch(`${BASE}/api/resume`));
}

export async function sendChat(message: string, sessionId?: string): Promise<ChatResponse> {
  return handle<ChatResponse>(
    await fetch(`${BASE}/api/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, session_id: sessionId }),
    }),
  );
}

export interface StreamHandlers {
  onStep?: (step: AgentStep) => void;
  onToken?: (text: string) => void;
}

/**
 * Streamed chat (server-sent events over a POST): agent steps arrive as they complete, then the fact-checked
 * answer in chunks, then the full payload. Throws if streaming isn't possible so the caller can fall back.
 */
export async function streamChat(message: string, sessionId: string | undefined, h: StreamHandlers): Promise<ChatResponse> {
  const res = await fetch(`${BASE}/api/chat/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
    body: JSON.stringify({ message, session_id: sessionId }),
  });
  if (!res.ok || !res.body) return handle<ChatResponse>(res);
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buf = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buf += decoder.decode(value, { stream: true });
    let cut: number;
    while ((cut = buf.indexOf("\n\n")) >= 0) {
      const block = buf.slice(0, cut);
      buf = buf.slice(cut + 2);
      const event = /^event: (.*)$/m.exec(block)?.[1];
      const raw = /^data: (.*)$/m.exec(block)?.[1];
      if (!event || raw === undefined) continue;
      const data = JSON.parse(raw);
      if (event === "step") h.onStep?.(data as AgentStep);
      else if (event === "token") h.onToken?.(data as string);
      else if (event === "done") return data as ChatResponse;
      else if (event === "error") throw new Error((data as { detail?: string }).detail ?? "Request failed");
    }
  }
  throw new Error("The answer stream ended early");
}

export interface Credibility {
  ollama_codex_installs: number | null;
  source: string;
}

export async function fetchCredibility(): Promise<Credibility> {
  return handle<Credibility>(await fetch(`${BASE}/api/credibility`));
}

export async function sendVoiceChat(audio: Blob, sessionId?: string): Promise<ChatResponse> {
  const ext = audio.type.includes("mp4") ? "mp4" : audio.type.includes("ogg") ? "ogg" : "webm";
  const form = new FormData();
  form.append("audio", audio, `question.${ext}`);
  if (sessionId) form.append("session_id", sessionId);
  return handle<ChatResponse>(await fetch(`${BASE}/api/voice/chat`, { method: "POST", body: form }));
}

/* One audio element, unlocked by the mic tap: Safari and iOS refuse audio.play() once the tap is several
   seconds old, which is what happened while a long answer was being written and voiced (v28.10). */
let player: HTMLAudioElement | null = null;
const SILENCE = "data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQAAAAA=";

export function unlockAudio() {
  player ??= new Audio();
  player.src = SILENCE;
  void player.play().catch(() => undefined);
}

export function playBase64Audio(b64: string, mime: string): HTMLAudioElement {
  const bytes = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
  const url = URL.createObjectURL(new Blob([bytes], { type: mime }));
  const audio = (player ??= new Audio());
  audio.onended = () => URL.revokeObjectURL(url);
  audio.src = url;
  void audio.play().catch((e) => console.warn("audio playback blocked:", e));
  return audio;
}
