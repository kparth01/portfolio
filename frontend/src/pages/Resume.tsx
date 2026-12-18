import { ChevronDown, Download, Filter, X } from "lucide-react";
import { useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { PDF_URL } from "../api";
import { durationLabel, useResume } from "../hooks/useResume";

export default function ResumePage() {
  const { resume, error } = useResume();
  const [params, setParams] = useSearchParams();
  const active = params.getAll("skill");
  const [open, setOpen] = useState<Record<number, boolean>>({ 0: true, 1: true });

  const usedSkills = useMemo(() => {
    const s = new Set<string>();
    resume?.experience.forEach((r) => r.skills.forEach((k) => s.add(k)));
    return s;
  }, [resume]);

  if (error) return <p className="mx-auto max-w-4xl p-6 text-red-600">Couldn't load resume: {error}</p>;
  if (!resume) return <p className="mx-auto max-w-4xl p-6 text-slate-500">Loading…</p>;

  const toggleSkill = (s: string) => {
    const next = active.includes(s) ? active.filter((x) => x !== s) : [...active, s];
    setParams(next.length ? { skill: next } : {});
  };
  const visible = resume.experience
    .map((r, i) => ({ r, i }))
    .filter(({ r }) => active.every((s) => r.skills.includes(s)));
  const allOpen = visible.every(({ i }) => open[i]);

  return (
    <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
      <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-extrabold tracking-tight">{resume.name}</h1>
          <p className="text-brand-700 dark:text-brand-400">{resume.headline}</p>
        </div>
        <a href={PDF_URL} className="btn-primary"><Download size={16} /> Download PDF</a>
      </div>

      <div className="grid gap-8 lg:grid-cols-[280px_1fr]">
        <aside className="space-y-4 lg:sticky lg:top-20 lg:self-start">
          <div className="card p-4">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="flex items-center gap-1.5 text-sm font-semibold"><Filter size={14} /> Filter by skill</h2>
              {active.length > 0 && (
                <button onClick={() => setParams({})} className="flex items-center gap-1 text-xs text-brand-600 hover:underline"><X size={12} /> Clear</button>
              )}
            </div>
            <div className="max-h-[60vh] space-y-3 overflow-y-auto pr-1">
              {Object.entries(resume.skills).map(([cat, items]) => {
                const filterable = items.filter((s) => usedSkills.has(s));
                if (!filterable.length) return null;
                return (
                  <div key={cat}>
                    <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">{cat}</p>
                    <div className="flex flex-wrap gap-1.5">
                      {filterable.map((s) => (
                        <button
                          key={s}
                          onClick={() => toggleSkill(s)}
                          aria-pressed={active.includes(s)}
                          className={`chip cursor-pointer ${active.includes(s) ? "border-brand-600 bg-brand-600 text-white dark:border-brand-500 dark:bg-brand-500 dark:text-white" : "hover:border-brand-400"}`}
                        >
                          {s}
                        </button>
                      ))}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </aside>

        <div className="space-y-6">
          <section className="card p-6">
            <h2 className="mb-2 text-lg font-bold">Summary</h2>
            <p className="leading-relaxed text-slate-600 dark:text-slate-300">{resume.summary}</p>
          </section>

          <section>
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-lg font-bold">
                Experience {active.length > 0 && <span className="text-sm font-normal text-slate-500">· {visible.length} matching role{visible.length === 1 ? "" : "s"}</span>}
              </h2>
              <button
                onClick={() => setOpen(Object.fromEntries(visible.map(({ i }) => [i, !allOpen])))}
                className="text-sm text-brand-600 hover:underline dark:text-brand-400"
              >
                {allOpen ? "Collapse all" : "Expand all"}
              </button>
            </div>
            <div className="space-y-3">
              {visible.length === 0 && <p className="card p-6 text-sm text-slate-500">No role matches all selected skills.</p>}
              {visible.map(({ r, i }) => (
                <article key={i} className="card overflow-hidden">
                  <button
                    onClick={() => setOpen((o) => ({ ...o, [i]: !o[i] }))}
                    className="flex w-full items-start justify-between gap-4 p-5 text-left hover:bg-slate-50 dark:hover:bg-slate-800/50"
                    aria-expanded={!!open[i]}
                  >
                    <div>
                      <h3 className="font-semibold">{r.role}</h3>
                      <p className="text-sm text-brand-700 dark:text-brand-400">{r.company}</p>
                      <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                        {r.period} · {durationLabel(r.start, r.end)} · {r.location}{r.employment ? ` · ${r.employment}` : ""}
                      </p>
                    </div>
                    <ChevronDown size={18} className={`mt-1 shrink-0 transition ${open[i] ? "rotate-180" : ""}`} />
                  </button>
                  {open[i] && (
                    <div className="border-t border-slate-100 px-5 pb-5 pt-4 dark:border-slate-800">
                      <ul className="list-disc space-y-1.5 pl-5 text-sm leading-relaxed text-slate-700 marker:text-brand-500 dark:text-slate-300">
                        {r.bullets.map((b) => <li key={b}>{b}</li>)}
                      </ul>
                      {r.skills.length > 0 && (
                        <div className="mt-4 flex flex-wrap gap-1.5">
                          {r.skills.map((s) => (
                            <button key={s} onClick={() => toggleSkill(s)} className={`chip ${active.includes(s) ? "border-brand-500 text-brand-700 dark:text-brand-400" : ""}`}>{s}</button>
                          ))}
                        </div>
                      )}
                    </div>
                  )}
                </article>
              ))}
            </div>
          </section>

          <section className="card p-6">
            <h2 className="mb-3 text-lg font-bold">Highlights</h2>
            <ul className="list-disc space-y-1.5 pl-5 text-sm text-slate-700 marker:text-brand-500 dark:text-slate-300">
              {resume.highlights.map((h) => <li key={h}>{h}</li>)}
            </ul>
          </section>
        </div>
      </div>
    </div>
  );
}
