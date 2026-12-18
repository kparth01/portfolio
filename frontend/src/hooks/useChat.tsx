import { createContext, useCallback, useContext, useRef, useState, type ReactNode } from "react";
import { playBase64Audio, sendChat, sendVoiceChat } from "../api";
import type { ChatMessage, ChatResponse } from "../types";

interface ChatState {
  messages: ChatMessage[];
  loading: boolean;
  error: string | null;
  ask: (text: string) => Promise<void>;
  askVoice: (audio: Blob) => Promise<void>;
  reset: () => void;
}

const Ctx = createContext<ChatState | null>(null);
const uid = () => Math.random().toString(36).slice(2);

/** Shared chat state so the /chat page and the floating widget use one conversation + session. */
export function ChatProvider({ children }: { children: ReactNode }) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const sessionRef = useRef<string | undefined>(sessionStorage.getItem("chat_session") ?? undefined);

  const addAnswer = (r: ChatResponse, viaVoice = false) => {
    sessionRef.current = r.session_id;
    sessionStorage.setItem("chat_session", r.session_id);
    setMessages((m) => [
      ...m,
      { id: uid(), role: "assistant", content: r.answer, grounded: r.grounded, sources: r.sources, blocked: r.blocked, viaVoice },
    ]);
  };

  const ask = useCallback(async (text: string) => {
    const q = text.trim();
    if (!q) return;
    setError(null);
    setMessages((m) => [...m, { id: uid(), role: "user", content: q }]);
    setLoading(true);
    try {
      addAnswer(await sendChat(q, sessionRef.current));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }, []);

  const askVoice = useCallback(async (audio: Blob) => {
    setError(null);
    setLoading(true);
    try {
      const r = await sendVoiceChat(audio, sessionRef.current);
      setMessages((m) => [...m, { id: uid(), role: "user", content: r.transcript || "(voice message)", viaVoice: true }]);
      addAnswer(r, true);
      if (r.audio && r.audio_mime) playBase64Audio(r.audio, r.audio_mime);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }, []);

  const reset = useCallback(() => {
    setMessages([]);
    sessionRef.current = undefined;
    sessionStorage.removeItem("chat_session");
  }, []);

  return <Ctx.Provider value={{ messages, loading, error, ask, askVoice, reset }}>{children}</Ctx.Provider>;
}

export function useChat(): ChatState {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useChat must be used inside ChatProvider");
  return ctx;
}
