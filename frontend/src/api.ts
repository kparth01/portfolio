import type { ChatResponse, Resume } from "./types";

const BASE = import.meta.env.VITE_API_BASE ?? "";

async function handle<T>(res: Response): Promise<T> {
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

export async function sendVoiceChat(audio: Blob, sessionId?: string): Promise<ChatResponse> {
  const ext = audio.type.includes("mp4") ? "mp4" : audio.type.includes("ogg") ? "ogg" : "webm";
  const form = new FormData();
  form.append("audio", audio, `question.${ext}`);
  if (sessionId) form.append("session_id", sessionId);
  return handle<ChatResponse>(await fetch(`${BASE}/api/voice/chat`, { method: "POST", body: form }));
}

export function playBase64Audio(b64: string, mime: string): HTMLAudioElement {
  const bytes = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
  const url = URL.createObjectURL(new Blob([bytes], { type: mime }));
  const audio = new Audio(url);
  audio.onended = () => URL.revokeObjectURL(url);
  void audio.play();
  return audio;
}
