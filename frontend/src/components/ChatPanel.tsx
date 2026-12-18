import Avatar from "./Avatar";
import { BookOpen, Loader2, Mic, RotateCcw, Send, ShieldAlert, ShieldCheck, Square, Volume2 } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { useChat } from "../hooks/useChat";
import { useRecorder } from "../hooks/useRecorder";
import { useBrowserSpeech } from "../hooks/useSpeech";
import type { ChatMessage } from "../types";

export const SUGGESTED = [
  "What does Parth do at Accenture?",
  "Tell me about his RAG chatbot",
  "Tell me about the SGD 500K savings",
  "What open source projects has he built?",
  "How can I contact Parth?",
];

function Citations({ text }: { text: string }) {
  const parts = text.split(/(\[\d+(?:,\s*\d+)*\])/g);
  return (
    <>
      {parts.map((p, i) =>
        /^\[\d/.test(p) ? (
          <sup key={i} className="ml-0.5 text-[10px] font-semibold text-g-violet dark:text-pink-300">{p}</sup>
        ) : (
          <span key={i}>{p}</span>
        ),
      )}
    </>
  );
}

function Bubble({ m }: { m: ChatMessage }) {
  if (m.role === "user") {
    return (
      <div className="flex justify-end">
        <div className="max-w-[85%] rounded-2xl rounded-br-md bg-gradient-to-r from-g-violet to-g-blue px-4 py-2.5 text-sm text-white shadow-md shadow-g-violet/20">
          {m.viaVoice && <Mic size={12} className="mr-1 inline opacity-80" />}
          {m.content}
        </div>
      </div>
    );
  }
  return (
    <div className="flex items-start justify-start gap-2.5">
      <Avatar size={32} className="mt-0.5" />
      <div className="max-w-[85%] space-y-2">
        <div className="rounded-2xl rounded-bl-md bg-slate-100 px-4 py-2.5 text-sm leading-relaxed dark:bg-white/[0.07]">
          {m.viaVoice && <Volume2 size={12} className="mr-1 inline text-brand-500" />}
          <Citations text={m.content} />
        </div>
        {!m.blocked && (
          <div className="flex flex-wrap items-center gap-1.5 px-1 text-[11px] text-slate-500 dark:text-slate-400">
            {m.grounded ? (
              <span className="inline-flex items-center gap-1 text-emerald-600 dark:text-emerald-400"><ShieldCheck size={12} /> Grounded</span>
            ) : (
              <span className="inline-flex items-center gap-1 text-amber-600 dark:text-amber-400"><ShieldAlert size={12} /> Not grounded</span>
            )}
            {m.sources?.map((s, i) => (
              <span key={s.id} className="inline-flex items-center gap-1 rounded-md border border-slate-200 px-1.5 py-0.5 dark:border-white/15" title={`similarity ${s.score}`}>
                <BookOpen size={10} /> [{i + 1}] {s.section}{s.role ? ` · ${s.role}` : ""}{s.company ? ` @ ${s.company}` : ""}
              </span>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

export default function ChatPanel({ compact = false }: { compact?: boolean }) {
  const { messages, loading, error, serverVoice, ask, askVoice, reset } = useChat();
  const rec = useRecorder();
  const speech = useBrowserSpeech();
  // Cloud voice (Whisper/TTS) when the backend has keys; otherwise the browser's own speech engine.
  const micSupported = serverVoice ? rec.supported : speech.supported;
  const listening = serverVoice ? rec.recording : speech.listening;
  const [input, setInput] = useState("");
  const endRef = useRef<HTMLDivElement>(null);

  // Braces matter: newer Chrome returns a Promise from scrollIntoView, and React would treat a returned
  // value as the effect's cleanup function and crash calling it.
  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, loading]);

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (loading) return;
    void ask(input);
    setInput("");
  };

  const toggleMic = async () => {
    if (!serverVoice) {
      if (speech.listening) return speech.stop();
      const text = await speech.start();
      if (text) await ask(text, { viaVoice: true, speak: true });
      return;
    }
    if (rec.recording) {
      const blob = await rec.stop();
      if (blob) await askVoice(blob);
    } else {
      await rec.start();
    }
  };

  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="flex-1 space-y-3 overflow-y-auto p-4">
        {messages.length === 0 && (
          <div className="space-y-3">
            <p className="text-sm text-slate-600 dark:text-slate-300">
              Hi! I answer questions about Parth's experience, skills and projects, using only his profile.
              Type a question or tap the mic to ask by voice.
            </p>
            <div className="flex flex-wrap gap-2">
              {(compact ? SUGGESTED.slice(0, 3) : SUGGESTED).map((q) => (
                <button key={q} onClick={() => void ask(q)} className="chip hover:border-g-violet hover:text-g-violet dark:hover:text-pink-300">
                  {q}
                </button>
              ))}
            </div>
          </div>
        )}
        {messages.map((m) => <Bubble key={m.id} m={m} />)}
        {loading && (
          <div className="flex items-center gap-2 text-sm text-slate-500"><Loader2 size={14} className="animate-spin" /> Thinking…</div>
        )}
        {(error || rec.error || speech.error) && <p className="text-sm text-red-600 dark:text-red-400">{error || rec.error || speech.error}</p>}
        <div ref={endRef} />
      </div>
      <form onSubmit={submit} className="flex items-center gap-2 border-t border-slate-200 p-3 dark:border-white/10">
        {messages.length > 0 && (
          <button type="button" onClick={reset} className="rounded-lg p-2 text-slate-500 hover:bg-slate-100 dark:hover:bg-white/10" title="New conversation" aria-label="New conversation">
            <RotateCcw size={16} />
          </button>
        )}
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={listening ? "Listening… tap stop when done" : "Ask about Parth…"}
          maxLength={1000}
          disabled={listening}
          className="min-w-0 flex-1 rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 dark:border-white/15 dark:bg-black/30"
        />
        {micSupported && (
          <button
            type="button"
            onClick={() => void toggleMic()}
            disabled={loading}
            className={`rounded-xl p-2.5 transition ${listening ? "recording bg-red-500 text-white" : "bg-slate-100 text-slate-700 hover:bg-slate-200 dark:bg-white/10 dark:text-slate-200"}`}
            aria-label={listening ? "Stop recording" : "Ask by voice"}
            title={listening ? "Stop and send" : serverVoice ? "Ask by voice" : "Ask by voice (browser speech)"}
          >
            {listening ? <Square size={16} /> : <Mic size={16} />}
          </button>
        )}
        <button type="submit" disabled={loading || !input.trim()} className="btn-primary px-3" aria-label="Send">
          <Send size={16} />
        </button>
      </form>
    </div>
  );
}
