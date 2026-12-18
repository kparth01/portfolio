import { BadgeCheck, Bot, Route, ShieldCheck, Workflow } from "lucide-react";
import { Fragment } from "react";
import { useNavigate } from "react-router-dom";
import { useChat } from "../hooks/useChat";
import Reveal from "./Reveal";

/** The assistant's real pipeline (backend/app/pipeline/chat.py), in order. */
const STAGES = [
  { icon: ShieldCheck, name: "Guardrail", detail: "Rules stop prompt injection, abuse and private-data requests before any model runs." },
  { icon: Route, name: "Intent classifier", detail: "An LLM in JSON mode routes the question: profile, why-hire, small talk or refuse." },
  { icon: Workflow, name: "ReAct agent", detail: "Thinks, then calls search_profile, get_role, get_timeline or get_highlights until it has the facts." },
  { icon: BadgeCheck, name: "Fact-check", detail: "An LLM judge plus embedding similarity check every sentence; unsupported ones are removed." },
];
const CYCLE = 6; // seconds for one pass through the four stages

/**
 * Animated diagram of how the assistant answers: each stage lights up in turn while a pulse travels along the
 * connectors. Horizontal from md up, vertical on phones; static for visitors who prefer reduced motion.
 */
export default function PipelineDiagram() {
  const { ask } = useChat();
  const navigate = useNavigate();
  const tryIt = () => {
    navigate("/chat");
    void ask("Why hire Parth?");
  };

  return (
    <section data-pipeline aria-label="How the AI assistant answers">
      <Reveal>
        <div className="mb-6">
          <p className="text-xs font-semibold uppercase tracking-[0.22em] text-g-pink dark:text-pink-300">Under the hood</p>
          <h2 className="mt-1 text-2xl font-extrabold tracking-tight sm:text-3xl">How my AI assistant answers</h2>
          <p className="mt-2 max-w-2xl text-sm text-slate-600 dark:text-slate-400">
            A LangGraph agent I built for this site. Every answer comes only from my profile, is fact-checked and cites its sources.
          </p>
        </div>
      </Reveal>
      <Reveal className="card p-5 sm:p-7">
        <ol className="flex flex-col items-stretch md:flex-row md:items-stretch">
          {STAGES.map(({ icon: Icon, name, detail }, i) => (
            <Fragment key={name}>
              <li
                data-stage
                className="pipeline-stage relative flex flex-1 gap-3 rounded-2xl border border-slate-200 bg-white/70 p-4 dark:border-white/10 dark:bg-white/[0.03] md:flex-col md:gap-2"
                style={{ animationDelay: `${(i * CYCLE) / STAGES.length}s` }}
              >
                <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-g-pink to-g-violet text-white shadow-md shadow-g-violet/30">
                  <Icon size={20} />
                </span>
                <span>
                  <span className="block text-[11px] font-semibold uppercase tracking-[0.16em] text-slate-400">Step {i + 1}</span>
                  <span className="block font-semibold text-slate-900 dark:text-white">{name}</span>
                  <span className="mt-1 block text-xs leading-relaxed text-slate-600 dark:text-slate-400">{detail}</span>
                </span>
              </li>
              {i < STAGES.length - 1 && (
                <li aria-hidden className="pipeline-link relative mx-auto h-6 w-[2px] shrink-0 md:mx-0 md:my-auto md:h-[2px] md:w-8">
                  <span className="pipeline-dot" style={{ animationDelay: `${((i + 0.75) * CYCLE) / STAGES.length}s` }} />
                </li>
              )}
            </Fragment>
          ))}
        </ol>
        <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 pt-4 text-sm dark:border-white/10">
          <p className="text-slate-600 dark:text-slate-400">
            Result: a short, cited answer, plus every step, model and token count behind “Show how I answered”.
          </p>
          <button onClick={tryIt} className="btn-primary px-4 py-2"><Bot size={16} /> Try it: Why hire Parth?</button>
        </div>
      </Reveal>
    </section>
  );
}
