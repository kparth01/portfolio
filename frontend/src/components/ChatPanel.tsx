import Avatar from "./Avatar";
import { BookOpen, ChevronDown, Loader2, Mic, RotateCcw, Send, ShieldAlert, ShieldCheck, Square, Volume2, Workflow } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { useChat } from "../hooks/useChat";
import { useRecorder } from "../hooks/useRecorder";
import { useBrowserSpeech } from "../hooks/useSpeech";
import type { AgentStep, ChatMessage, Usage } from "../types";

export const SUGGESTED = [
  "Why hire Parth?",
  "What production agentic AI has he shipped?",
  "Any awards or hackathon wins?",
  "How does he handle guardrails and hallucinations?",
  "What does Parth do at Accenture?",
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

const fmt = (n: number) => n.toLocaleString("en-US");

/** What the agent is doing now, from the last step it finished (steps stream in as they complete). */
function progressLabel(steps: AgentStep[]): string {
  const last = steps[steps.length - 1]?.step ?? "";
  if (!last) return "Checking your question…";
  if (last === "Input guardrail") return "Understanding the question…";
  if (/^(Intent|Follow-up|ReAct)/.test(last)) return "Researching Parth's profile…";
  if (/writer|^Fact-check/.test(last)) return "Fact-checking every sentence…";
  return "Finishing…";
}

/** How the answer was made: every agent step with its model and tokens, plus the totals. Collapsed by default. */
function StepsPanel({ steps, usage }: { steps: AgentStep[]; usage?: Usage }) {
  const [open, setOpen] = useState(false);
  const total = usage ?? {
    input_tokens: steps.reduce((a, s) => a + s.input_tokens, 0),
    output_tokens: steps.reduce((a, s) => a + s.output_tokens, 0),
    total_tokens: steps.reduce((a, s) => a + s.input_tokens + s.output_tokens, 0),
    model_calls: steps.filter((s) => s.model !== "rules" && s.model !== "index").length,
    ms: steps.reduce((a, s) => a + s.ms, 0),
    estimated: steps.some((s) => s.estimated),
  };
  return (
    <div data-steps-panel className="rounded-xl border border-slate-200 bg-white/60 text-[11px] text-slate-600 dark:border-white/10 dark:bg-white/[0.03] dark:text-slate-300">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        className="flex w-full items-center gap-1.5 px-2.5 py-1.5 text-left font-medium hover:text-g-violet dark:hover:text-pink-300"
      >
        <Workflow size={12} className="shrink-0 text-g-violet dark:text-pink-300" />
        <span className="whitespace-nowrap">{open ? "Hide how I answered" : "Show how I answered"}</span>
        <span className="text-slate-400">·</span>
        <span className="min-w-0 truncate text-slate-500 dark:text-slate-400">{steps.length} steps, {total.model_calls} model calls, {fmt(total.total_tokens)} tokens{total.estimated ? "*" : ""}</span>
        <ChevronDown size={12} className={`ml-auto shrink-0 transition ${open ? "rotate-180" : ""}`} />
      </button>
      {open && (
        <div className="overflow-x-auto border-t border-slate-200 px-2.5 pb-2 pt-1 dark:border-white/10">
          <table className="w-full border-collapse tabular-nums">
            <thead>
              <tr className="text-left text-[10px] uppercase tracking-wider text-slate-400">
                <th className="py-1 pr-2 font-semibold">#</th>
                <th className="py-1 pr-2 font-semibold">Step</th>
                <th className="py-1 pr-2 font-semibold">Model</th>
                <th className="py-1 pr-2 text-right font-semibold">In</th>
                <th className="py-1 text-right font-semibold">Out</th>
              </tr>
            </thead>
            <tbody>
              {steps.map((s, i) => (
                <tr key={i} className="border-t border-slate-100 align-top dark:border-white/5" title={s.detail || undefined}>
                  <td className="py-1 pr-2 text-slate-400">{i + 1}</td>
                  <td className="py-1 pr-2">
                    <span className="font-medium text-slate-700 dark:text-slate-200">{s.step}</span>
                    {s.detail && <span className="block max-w-[260px] truncate text-[10px] text-slate-400">{s.detail}</span>}
                  </td>
                  <td className="whitespace-nowrap py-1 pr-2 font-mono text-[10px]">{s.model}</td>
                  <td className="py-1 pr-2 text-right">{fmt(s.input_tokens)}{s.estimated ? "*" : ""}</td>
                  <td className="py-1 text-right">{fmt(s.output_tokens)}{s.estimated ? "*" : ""}</td>
                </tr>
              ))}
              <tr className="border-t-2 border-slate-200 font-semibold text-slate-700 dark:border-white/15 dark:text-slate-100">
                <td />
                <td className="py-1 pr-2">Total ({(total.ms / 1000).toFixed(1)} s)</td>
                <td className="py-1 pr-2 text-[10px] font-normal text-slate-400">{fmt(total.total_tokens)} tokens</td>
                <td className="py-1 pr-2 text-right">{fmt(total.input_tokens)}</td>
                <td className="py-1 text-right">{fmt(total.output_tokens)}</td>
              </tr>
            </tbody>
          </table>
          {total.estimated && <p className="mt-1 text-[10px] text-slate-400">* estimated with a tokenizer (the model did not report usage)</p>}
        </div>
      )}
    </div>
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
        <div data-answer className="whitespace-pre-line rounded-2xl rounded-bl-md bg-slate-100 px-4 py-2.5 text-sm leading-relaxed dark:bg-white/[0.07]">
          {m.viaVoice && <Volume2 size={12} className="mr-1 inline text-brand-500" />}
          <Citations text={m.content} />
          {m.streaming && <span aria-hidden className="ml-0.5 inline-block h-3.5 w-1.5 animate-pulse rounded-sm bg-g-violet align-middle" />}
        </div>
        {!m.streaming && !m.blocked && ["profile", "evaluative"].includes(m.intent ?? "profile") && (
          <div className="flex flex-wrap items-center gap-1.5 px-1 text-[11px] text-slate-500 dark:text-slate-400">
            {m.grounded ? (
              <span className="inline-flex items-center gap-1 text-emerald-600 dark:text-emerald-400"><ShieldCheck size={12} /> Grounded</span>
            ) : (
              <span className="inline-flex items-center gap-1 text-amber-600 dark:text-amber-400"><ShieldAlert size={12} /> Not grounded</span>
            )}
            {m.sources?.map((s, i) => (
              <span key={s.id} className="inline-flex items-center gap-1 rounded-md border border-slate-200 px-1.5 py-0.5 dark:border-white/15" title={`similarity ${s.score}`}>
                <BookOpen size={10} /> [{s.n ?? i + 1}] {s.section}{s.role ? ` · ${s.role}` : ""}{s.company ? ` @ ${s.company}` : ""}
              </span>
            ))}
          </div>
        )}
        {m.steps && m.steps.length > 0 && <StepsPanel steps={m.steps} usage={m.usage} />}
      </div>
    </div>
  );
}

export default function ChatPanel({ compact = false }: { compact?: boolean }) {
  const { messages, loading, error, liveSteps, serverVoice, ask, askVoice, reset, voiceRequested, consumeVoiceRequest, setError, lockedUntil } = useChat();
  const locked = lockedUntil !== null;
  const reopens = locked ? new Date(lockedUntil).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }) : "";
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

  // the floating "Talk to my AI" button asks whichever chat panel is on screen to start listening
  useEffect(() => {
    if (!voiceRequested || !consumeVoiceRequest()) return;
    if (!micSupported) {
      setError("Voice isn't supported in this browser. Type your question instead.");
      return;
    }
    if (!listening && !loading) void toggleMic();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [voiceRequested]);

  const streamingNow = messages.some((m) => m.streaming);

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (loading || locked) return;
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
                <button key={q} onClick={() => void ask(q)} disabled={locked} className="chip disabled:opacity-50 hover:border-g-violet hover:text-g-violet dark:hover:text-pink-300">
                  {q}
                </button>
              ))}
            </div>
          </div>
        )}
        {messages.map((m) => <Bubble key={m.id} m={m} />)}
        {loading && !streamingNow && (
          <div data-progress className="flex items-center gap-2 text-sm text-slate-500" aria-live="polite">
            <Loader2 size={14} className="animate-spin" /> {progressLabel(liveSteps)}
            {liveSteps.length > 0 && <span className="text-[11px] text-slate-400">{liveSteps.length} steps done</span>}
          </div>
        )}
        {locked && (
          <p data-chat-locked role="status" className="text-sm text-amber-700 dark:text-amber-300">
            Question limit reached. Chat reopens at {reopens}.
          </p>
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
          placeholder={locked ? `Chat reopens at ${reopens}` : listening ? "Listening… tap stop when done" : "Ask about Parth…"}
          maxLength={1000}
          disabled={listening || locked}
          className="min-w-0 flex-1 rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 dark:border-white/15 dark:bg-black/30"
        />
        {micSupported && (
          <button
            type="button"
            onClick={() => void toggleMic()}
            disabled={loading || locked}
            className={`rounded-xl p-2.5 transition ${listening ? "recording bg-red-500 text-white" : "bg-slate-100 text-slate-700 hover:bg-slate-200 dark:bg-white/10 dark:text-slate-200"}`}
            aria-label={listening ? "Stop recording" : "Ask by voice"}
            title={listening ? "Stop and send" : serverVoice ? "Ask by voice" : "Ask by voice (browser speech)"}
          >
            {listening ? <Square size={16} /> : <Mic size={16} />}
          </button>
        )}
        <button type="submit" disabled={loading || locked || !input.trim()} className="btn-primary px-3" aria-label="Send">
          <Send size={16} />
        </button>
      </form>
    </div>
  );
}
