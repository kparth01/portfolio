import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { ChatLimitError, fetchHealth, playBase64Audio, sendChat, sendVoiceChat, streamChat } from "../api";
import { speakText } from "./useSpeech";
import type { AgentStep, ChatMessage, ChatResponse } from "../types";

interface ChatState {
  messages: ChatMessage[];
  loading: boolean;
  error: string | null;
  /** steps the agent has finished so far for the answer in progress (live progress while streaming) */
  liveSteps: AgentStep[];
  /** true when the backend has cloud STT/TTS; otherwise the browser's Web Speech API is used */
  serverVoice: boolean;
  ask: (text: string, opts?: { viaVoice?: boolean; speak?: boolean }) => Promise<void>;
  askVoice: (audio: Blob) => Promise<void>;
  reset: () => void;
  /** set by the floating "Talk to my AI" button; the chat panel on screen starts the mic and clears it */
  voiceRequested: boolean;
  requestVoice: () => void;
  consumeVoiceRequest: () => boolean;
  setError: (e: string | null) => void;
  /** epoch ms until which chat is closed by the rate limit, or null */
  lockedUntil: number | null;
}

const LOCK_KEY = "chat_locked_until";
const storedLock = () => {
  const t = Number(localStorage.getItem(LOCK_KEY));
  return t > Date.now() ? t : null;
};

const Ctx = createContext<ChatState | null>(null);
const uid = () => Math.random().toString(36).slice(2);

/** Shared chat state so the /chat page and the floating widget use one conversation + session. */
export function ChatProvider({ children }: { children: ReactNode }) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [liveSteps, setLiveSteps] = useState<AgentStep[]>([]);
  const [serverVoice, setServerVoice] = useState(false);
  const [voiceRequested, setVoiceRequested] = useState(false);
  const [lockedUntil, setLockedUntil] = useState<number | null>(storedLock);
  const lockRef = useRef<number | null>(lockedUntil);
  const voiceRef = useRef(false);
  // reopen the chat by itself when the lock runs out
  useEffect(() => {
    lockRef.current = lockedUntil;
    if (!lockedUntil) return;
    const t = window.setTimeout(() => {
      localStorage.removeItem(LOCK_KEY);
      setLockedUntil(null);
    }, Math.max(0, lockedUntil - Date.now()));
    return () => window.clearTimeout(t);
  }, [lockedUntil]);
  const lock = (until: number) => {
    localStorage.setItem(LOCK_KEY, String(until));
    lockRef.current = until;
    setLockedUntil(until);
  };
  const isLocked = () => (lockRef.current ?? 0) > Date.now();
  useEffect(() => {
    fetchHealth().then((h) => setServerVoice(h.voice)).catch(() => setServerVoice(false));
  }, []);
  const sessionRef = useRef<string | undefined>(sessionStorage.getItem("chat_session") ?? undefined);

  const toMessage = (r: ChatResponse, id: string, viaVoice = false): ChatMessage => ({
    id, role: "assistant", content: r.answer, grounded: r.grounded, sources: r.sources, blocked: r.blocked, viaVoice,
    intent: r.intent, steps: r.steps, usage: r.usage,
  });

  const remember = (r: ChatResponse) => {
    sessionRef.current = r.session_id;
    sessionStorage.setItem("chat_session", r.session_id);
  };

  const ask = useCallback(async (text: string, opts: { viaVoice?: boolean; speak?: boolean } = {}) => {
    const q = text.trim();
    if (!q || isLocked()) return; // closed by the rate limit: nothing is sent or queued
    setError(null);
    setLiveSteps([]);
    const userId = uid();
    setMessages((m) => [...m, { id: userId, role: "user", content: q, viaVoice: opts.viaVoice }]);
    setLoading(true);
    const id = uid();
    let started = false;
    try {
      let r: ChatResponse;
      try {
        r = await streamChat(q, sessionRef.current, {
          onStep: (s) => setLiveSteps((all) => [...all, s]),
          onToken: (t) => {
            if (!started) {
              started = true;
              setMessages((m) => [...m, { id, role: "assistant", content: t, streaming: true, viaVoice: opts.viaVoice }]);
            } else {
              setMessages((m) => m.map((x) => (x.id === id ? { ...x, content: x.content + t } : x)));
            }
          },
        });
      } catch (e) {
        if (started || e instanceof ChatLimitError) throw e;
        r = await sendChat(q, sessionRef.current); // streaming unavailable (proxy, network): plain request
      }
      remember(r);
      const final = toMessage(r, id, opts.viaVoice);
      setMessages((m) => (m.some((x) => x.id === id) ? m.map((x) => (x.id === id ? final : x)) : [...m, final]));
      if (opts.speak) speakText(r.answer);
    } catch (e) {
      if (e instanceof ChatLimitError) {
        setMessages((m) => m.filter((x) => x.id !== id && x.id !== userId)); // the question was not accepted
        lock(e.reopensAt);
      } else {
        setMessages((m) => m.filter((x) => x.id !== id));
        setError((e as Error).message);
      }
    } finally {
      setLoading(false);
      setLiveSteps([]);
    }
  }, []);

  const askVoice = useCallback(async (audio: Blob) => {
    if (isLocked()) return;
    setError(null);
    setLoading(true);
    try {
      const r = await sendVoiceChat(audio, sessionRef.current);
      setMessages((m) => [...m, { id: uid(), role: "user", content: r.transcript || "(voice message)", viaVoice: true }]);
      remember(r);
      setMessages((m) => [...m, toMessage(r, uid(), true)]);
      if (r.audio && r.audio_mime) playBase64Audio(r.audio, r.audio_mime);
    } catch (e) {
      if (e instanceof ChatLimitError) lock(e.reopensAt);
      else setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }, []);

  const reset = useCallback(() => {
    setMessages([]);
    sessionRef.current = undefined;
    sessionStorage.removeItem("chat_session");
  }, []);

  const requestVoice = useCallback(() => {
    voiceRef.current = true;
    setVoiceRequested(true);
  }, []);

  const consumeVoiceRequest = useCallback(() => {
    const was = voiceRef.current;
    voiceRef.current = false;
    setVoiceRequested(false);
    return was;
  }, []);

  return (
    <Ctx.Provider
      value={{ messages, loading, error, liveSteps, serverVoice, ask, askVoice, reset, voiceRequested, requestVoice,
        consumeVoiceRequest, setError, lockedUntil }}
    >
      {children}
    </Ctx.Provider>
  );
}

export function useChat(): ChatState {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useChat must be used inside ChatProvider");
  return ctx;
}
