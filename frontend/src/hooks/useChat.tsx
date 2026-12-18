import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { fetchHealth, playBase64Audio, sendChat, sendVoiceChat, streamChat } from "../api";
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
}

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
  const voiceRef = useRef(false);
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
    if (!q) return;
    setError(null);
    setLiveSteps([]);
    setMessages((m) => [...m, { id: uid(), role: "user", content: q, viaVoice: opts.viaVoice }]);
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
        if (started) throw e;
        r = await sendChat(q, sessionRef.current); // streaming unavailable (proxy, network): plain request
      }
      remember(r);
      const final = toMessage(r, id, opts.viaVoice);
      setMessages((m) => (m.some((x) => x.id === id) ? m.map((x) => (x.id === id ? final : x)) : [...m, final]));
      if (opts.speak) speakText(r.answer);
    } catch (e) {
      setMessages((m) => m.filter((x) => x.id !== id));
      setError((e as Error).message);
    } finally {
      setLoading(false);
      setLiveSteps([]);
    }
  }, []);

  const askVoice = useCallback(async (audio: Blob) => {
    setError(null);
    setLoading(true);
    try {
      const r = await sendVoiceChat(audio, sessionRef.current);
      setMessages((m) => [...m, { id: uid(), role: "user", content: r.transcript || "(voice message)", viaVoice: true }]);
      remember(r);
      setMessages((m) => [...m, toMessage(r, uid(), true)]);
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
        consumeVoiceRequest, setError }}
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
