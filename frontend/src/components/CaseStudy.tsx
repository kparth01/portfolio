import { ArrowRight, AudioLines, BarChart3, FileText, Timer, Users } from "lucide-react";
import Reveal from "./Reveal";

/**
 * APAC GenAI speech analytics, told only with facts from the resume: call audio becomes text and analytics,
 * Parth architected and delivered it end to end with a team of 4 developers, and 3 days of manual work now
 * takes under 5 minutes. Model choices and design trade-offs are not shown until Parth confirms them.
 */
const STAGES = [
  { icon: AudioLines, title: "Call audio", detail: "Recorded calls go in" },
  { icon: FileText, title: "Speech to text", detail: "Audio becomes transcripts" },
  { icon: BarChart3, title: "GenAI analytics", detail: "Transcripts become analytics" },
];

export default function CaseStudy() {
  return (
    <section data-case-study aria-labelledby="case-study-heading">
      <Reveal>
        <p className="text-xs font-semibold uppercase tracking-[0.2em] text-g-violet dark:text-pink-300">Case study</p>
        <h2 id="case-study-heading" className="mt-1 text-2xl font-extrabold tracking-tight text-slate-900 dark:text-white">
          APAC GenAI speech analytics at Accenture
        </h2>
      </Reveal>
      <div className="card mt-4 space-y-6 p-6 sm:p-8">
        <div className="flex flex-col items-stretch gap-3 md:flex-row md:items-center">
          {STAGES.map(({ icon: Icon, title, detail }, i) => (
            <div key={title} className="flex flex-1 flex-col items-stretch gap-3 md:flex-row md:items-center">
              <Reveal delay={i * 90} className="flex-1 rounded-2xl border border-slate-200 bg-white/60 p-4 dark:border-white/10 dark:bg-white/5">
                <Icon size={20} className="text-g-pink dark:text-pink-300" />
                <p className="mt-2 font-semibold text-slate-900 dark:text-white">{title}</p>
                <p className="text-sm text-slate-600 dark:text-slate-400">{detail}</p>
              </Reveal>
              {i < STAGES.length - 1 && (
                <ArrowRight size={18} aria-hidden className="mx-auto shrink-0 rotate-90 text-slate-400 md:rotate-0" />
              )}
            </div>
          ))}
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="flex gap-3">
            <Users size={20} className="mt-0.5 shrink-0 text-g-violet dark:text-pink-300" />
            <p className="text-sm text-slate-700 dark:text-slate-300">
              <span className="font-semibold text-slate-900 dark:text-white">Role: </span>
              architected and delivered the system end to end, with a team of 4 developers.
            </p>
          </div>
          <div className="flex gap-3">
            <Timer size={20} className="mt-0.5 shrink-0 text-g-violet dark:text-pink-300" />
            <p className="text-sm text-slate-700 dark:text-slate-300">
              <span className="font-semibold text-slate-900 dark:text-white">Result: </span>
              3 days of manual work cut to <span className="font-semibold">under 5 minutes</span>.
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}
