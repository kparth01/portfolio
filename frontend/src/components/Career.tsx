import { Bot, MapPin, Sparkles } from "lucide-react";
import { parseMonth } from "../hooks/useResume";
import type { Role } from "../types";
import Reveal from "./Reveal";

/** "as **Cluster Lead**, ..." -> the words between ** in bold (the resume marks them itself). */
function withBold(text: string) {
  return text.split(/\*\*(.+?)\*\*/g).map((part, i) =>
    i % 2 ? <strong key={i} className="font-semibold text-slate-800 dark:text-slate-100">{part}</strong> : part,
  );
}

/** Roughly the last five years: roles still running or that ended in 2021 or later. */
export const isRecent = (r: Role) => /present/i.test(r.end) || parseMonth(r.end).getFullYear() >= 2021;
/** The role he holds now: the only one that carries a label. */
export const isCurrent = (r: Role) => /present/i.test(r.end);

/** "A; B; and C" -> ["A", "B", "C"], for the agentic-work list. */
const parts = (text: string) =>
  text.replace(/\.$/, "").split(/;\s+(?:and\s+)?/).map((t) => t.trim()).filter(Boolean);

/**
 * Career timeline with the line in the center: role card on the left, its one delivery/impact box on the right.
 * Recent roles glow; only the current role carries a label. Older roles have no glow but stay fully readable.
 * A role's agentic-AI work gets its own box under the impact box. On phones the line moves to the left and the
 * card and box stack.
 */
export default function Career({ roles }: { roles: Role[] }) {
  const firstOlder = roles.findIndex((r) => !isRecent(r));
  return (
    <div className="relative">
      {/* the line: left on phones, centered from md up */}
      <div
        aria-hidden
        className="absolute bottom-2 left-[11px] top-2 w-[2px] rounded-full bg-gradient-to-b from-g-pink via-g-violet to-slate-700/40 md:left-1/2 md:-translate-x-1/2"
      />
      <ol className="space-y-8 md:space-y-10">
        {roles.map((r, i) => {
          const recent = isRecent(r);
          const agentic = r.projects.filter((p) => p.agentic);
          return (
            <li key={`${r.company}-${r.role}`} className="relative">
              {i === firstOlder && firstOlder > 0 && (
                <div className="relative mb-8 pl-9 md:mb-10 md:pl-0 md:text-center">
                  <span className="relative z-10 inline-block rounded-full border border-slate-300 bg-slate-50 px-3 py-1 text-[11px] font-semibold uppercase tracking-[0.18em] text-slate-500 dark:border-white/10 dark:bg-[#07060f] dark:text-slate-400">
                    Earlier career
                  </span>
                </div>
              )}

              {/* dot on the line */}
              <span aria-hidden className="absolute left-[12px] top-7 z-10 -translate-x-1/2 md:left-1/2">
                {recent ? (
                  <span className="relative flex h-4 w-4">
                    <span className="absolute inline-flex h-full w-full rounded-full bg-g-pink opacity-60 motion-safe:animate-ping" />
                    <span className="relative inline-flex h-4 w-4 rounded-full border-2 border-white bg-gradient-to-br from-g-pink to-g-violet shadow-[0_0_14px_rgb(236_72_153/0.8)]" />
                  </span>
                ) : (
                  <span className="block h-3 w-3 rounded-full border-2 border-slate-300 bg-slate-400 dark:border-slate-600 dark:bg-slate-700" />
                )}
              </span>

              <Reveal
                delay={Math.min(i, 3) * 60}
                className="grid gap-3 pl-9 md:grid-cols-2 md:gap-16 md:pl-0"
              >
                {/* role card: left of the line */}
                <div className="self-start md:flex md:justify-end">
                  <div
                    className={`card glow-ring w-full p-5 md:max-w-sm md:text-right ${
                      recent ? "glow-on shadow-[0_0_40px_-14px_rgb(236_72_153/0.55)] dark:bg-white/[0.06]" : ""
                    }`}
                  >
                    <div className="flex items-center gap-2 md:justify-end">
                      <p className={`text-xs font-semibold uppercase tracking-[0.16em] ${recent ? "text-g-pink dark:text-pink-300" : "text-slate-500 dark:text-slate-400"}`}>
                        {r.company}
                      </p>
                      {isCurrent(r) && (
                        <span data-current className="inline-flex items-center gap-1 rounded-full bg-gradient-to-r from-g-pink to-g-violet px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-white">
                          <Sparkles size={10} /> Current
                        </span>
                      )}
                    </div>
                    <h3 className={`mt-1.5 font-bold leading-snug ${recent ? "text-lg" : "text-base text-slate-700 dark:text-slate-200"}`}>{r.role}</h3>
                    <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">{r.period}</p>
                    <p className="mt-0.5 inline-flex items-center gap-1 text-xs text-slate-500 dark:text-slate-400">
                      <MapPin size={12} /> {r.location}
                    </p>
                  </div>
                </div>

                {/* the delivery / impact box, plus the agentic-AI box when the role has one: right of the line */}
                <div className="space-y-3 self-start md:max-w-md">
                {r.featured && (
                  <div
                    className={`card glow-ring p-5 ${
                      recent ? "glow-on border-transparent bg-gradient-to-br from-g-pink/[0.08] via-transparent to-g-blue/[0.08]" : ""
                    }`}
                  >
                    <p className={`text-[15px] font-semibold ${recent ? "text-slate-900 dark:text-white" : "text-slate-700 dark:text-slate-200"}`}>
                      {r.featured.name}
                    </p>
                    <p className="mt-1.5 text-sm leading-relaxed text-slate-600 dark:text-slate-300">{withBold(r.featured.description)}</p>
                  </div>
                )}
                {agentic.map((p) => (
                  <div key={p.name} data-agentic className="card glow-ring glow-on border-transparent bg-gradient-to-br from-g-violet/[0.08] via-transparent to-g-pink/[0.08] p-5">
                    <p className="flex items-center gap-2 text-[15px] font-semibold text-slate-900 dark:text-white">
                      <Bot size={16} className="text-g-violet dark:text-violet-300" /> {p.name}
                    </p>
                    <ul className="mt-2 space-y-1.5 text-sm leading-relaxed text-slate-600 dark:text-slate-300">
                      {parts(p.description).map((t) => (
                        <li key={t} className="flex gap-2">
                          <span aria-hidden className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-gradient-to-r from-g-pink to-g-violet" />
                          <span>{t.charAt(0).toUpperCase() + t.slice(1)}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                ))}
                </div>
              </Reveal>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
