import { durationLabel } from "../hooks/useResume";
import type { Role } from "../types";

export default function Timeline({ roles }: { roles: Role[] }) {
  return (
    <ol className="relative ml-3 border-l-2 border-brand-100 dark:border-brand-500/20">
      {roles.map((r, i) => (
        <li key={`${r.company}-${r.role}`} className="mb-6 ml-6 last:mb-0">
          <span
            className={`absolute -left-[9px] mt-1.5 h-4 w-4 rounded-full border-2 border-white dark:border-slate-900 ${
              i === 0 ? "bg-brand-600 ring-4 ring-brand-500/20" : "bg-brand-400"
            }`}
          />
          <div className="flex flex-wrap items-baseline justify-between gap-x-3">
            <h3 className="font-semibold">{r.role}</h3>
            <span className="text-xs text-slate-500 dark:text-slate-400">{r.period} · {durationLabel(r.start, r.end)}</span>
          </div>
          <p className="text-sm text-brand-700 dark:text-brand-400">{r.company} <span className="text-slate-500 dark:text-slate-400">· {r.location}</span></p>
        </li>
      ))}
    </ol>
  );
}
