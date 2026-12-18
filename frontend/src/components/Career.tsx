import { Briefcase, MapPin } from "lucide-react";
import { durationLabel } from "../hooks/useResume";
import type { Role } from "../types";
import Reveal from "./Reveal";

/** Career: each role (company, title, dates) on the left, the projects done in that role on the right. */
export default function Career({
  roles,
  activeSkills = [],
  onSkill,
}: {
  roles: Role[];
  activeSkills?: string[];
  onSkill?: (s: string) => void;
}) {
  if (!roles.length) {
    return <p className="card p-6 text-sm text-slate-500">No role matches all selected skills.</p>;
  }
  return (
    <ol className="relative space-y-6 before:absolute before:bottom-4 before:left-[11px] before:top-4 before:w-px before:bg-gradient-to-b before:from-g-pink before:via-g-violet before:to-g-blue md:before:left-[15px]">
      {roles.map((r, i) => (
        <li key={`${r.company}-${r.role}`} className="relative pl-9 md:pl-12">
          <span
            className={`absolute left-[5px] top-6 h-[14px] w-[14px] rounded-full border-2 border-white/80 md:left-[9px] ${
              i === 0 ? "bg-g-pink shadow-[0_0_0_6px_rgb(236_72_153/0.25)]" : "bg-g-violet"
            }`}
          />
          <Reveal delay={Math.min(i, 3) * 60} className="grid gap-4 lg:grid-cols-[300px_1fr]">
            <div className="card glow-ring self-start p-5">
              <p className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-[0.16em] text-g-pink dark:text-pink-300">
                <Briefcase size={13} /> {r.company}
              </p>
              <h3 className="mt-2 text-lg font-bold leading-snug">{r.role}</h3>
              <p className="mt-1 text-sm font-medium text-slate-600 dark:text-slate-300">
                {r.period} <span className="text-slate-400">· {durationLabel(r.start, r.end)}</span>
              </p>
              <p className="mt-1 flex items-center gap-1 text-xs text-slate-500 dark:text-slate-400">
                <MapPin size={12} /> {r.location}
                {r.employment ? ` · ${r.employment}` : ""}
              </p>
              {r.note && <p className="mt-3 text-xs italic leading-relaxed text-slate-500 dark:text-slate-400">{r.note}</p>}
              {r.skills.length > 0 && (
                <div className="mt-4 flex flex-wrap gap-1.5">
                  {r.skills.map((s) => (
                    <button
                      key={s}
                      type="button"
                      onClick={() => onSkill?.(s)}
                      disabled={!onSkill}
                      className={`chip ${activeSkills.includes(s) ? "border-g-pink text-g-pink dark:text-pink-300" : ""} ${onSkill ? "cursor-pointer hover:border-g-violet" : "cursor-default"}`}
                    >
                      {s}
                    </button>
                  ))}
                </div>
              )}
            </div>
            <ul className="grid gap-3 sm:grid-cols-2">
              {r.projects.map((p) => (
                <li key={p.name} className="card glow-ring p-4 transition hover:-translate-y-0.5">
                  <p className="text-sm font-semibold text-slate-900 dark:text-white">{p.name}</p>
                  <p className="mt-1 text-sm leading-relaxed text-slate-600 dark:text-slate-300">{p.description}</p>
                </li>
              ))}
            </ul>
          </Reveal>
        </li>
      ))}
    </ol>
  );
}
