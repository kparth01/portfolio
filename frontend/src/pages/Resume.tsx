import { Download, Filter, Sparkles, X } from "lucide-react";
import { useMemo } from "react";
import { useSearchParams } from "react-router-dom";
import { PDF_URL } from "../api";
import { EducationCerts, OpenSourceCarousel } from "../components/Background";
import Career from "../components/Career";
import Reveal from "../components/Reveal";
import { useResume } from "../hooks/useResume";
import { SectionTitle } from "./Dashboard";

export default function ResumePage() {
  const { resume, error } = useResume();
  const [params, setParams] = useSearchParams();
  const active = params.getAll("skill");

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
  const visible = resume.experience.filter((r) => active.every((s) => r.skills.includes(s)));

  return (
    <div className="mx-auto max-w-6xl space-y-14 px-4 py-8 sm:px-6 sm:py-12">
      <section className="gradient-panel flex flex-wrap items-end justify-between gap-6 rounded-[2rem] px-6 py-8 text-white sm:px-10">
        <Reveal>
          <h1 className="text-3xl font-extrabold tracking-tight sm:text-4xl">{resume.name}</h1>
          <p className="mt-1 text-lg font-medium text-white/90">{resume.title}</p>
          <p className="text-sm text-white/75">{resume.location}</p>
        </Reveal>
        <Reveal delay={100}>
          <a href={PDF_URL} className="btn-light"><Download size={16} /> Download PDF</a>
        </Reveal>
      </section>

      <Reveal as="section" className="card p-6 sm:p-8">
        <h2 className="text-lg font-bold">Summary</h2>
        <p className="mt-2 leading-relaxed text-slate-700 dark:text-slate-300">{resume.summary}</p>
      </Reveal>

      <section>
        <Reveal><SectionTitle kicker="Career" title="Roles & projects" /></Reveal>
        <Reveal className="card mb-6 p-4">
          <div className="flex flex-wrap items-center gap-x-5 gap-y-3">
            <span className="flex items-center gap-1.5 text-sm font-semibold"><Filter size={14} /> Filter by skill</span>
            {Object.entries(resume.skills).map(([cat, items]) => {
              const filterable = items.filter((s) => usedSkills.has(s));
              if (!filterable.length) return null;
              return (
                <div key={cat} className="flex flex-wrap items-center gap-1.5">
                  <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">{cat}</span>
                  {filterable.map((s) => (
                    <button
                      key={s}
                      onClick={() => toggleSkill(s)}
                      aria-pressed={active.includes(s)}
                      className={`chip cursor-pointer ${active.includes(s) ? "border-transparent bg-gradient-to-r from-g-pink to-g-violet text-white dark:text-white" : "hover:border-g-violet"}`}
                    >
                      {s}
                    </button>
                  ))}
                </div>
              );
            })}
            {active.length > 0 && (
              <button onClick={() => setParams({})} className="ml-auto flex items-center gap-1 text-xs font-medium text-g-pink hover:underline dark:text-pink-300">
                <X size={12} /> Clear ({visible.length} matching)
              </button>
            )}
          </div>
        </Reveal>
        <Career roles={visible} activeSkills={active} onSkill={toggleSkill} />
      </section>

      <section><EducationCerts resume={resume} /></section>
      <section><OpenSourceCarousel projects={resume.open_source} /></section>

      <Reveal as="section" className="card p-6 sm:p-8">
        <h2 className="mb-4 text-lg font-bold">Highlights</h2>
        <ul className="grid gap-3 md:grid-cols-2">
          {resume.highlights.map((h) => (
            <li key={h} className="flex gap-2 text-sm text-slate-700 dark:text-slate-300">
              <Sparkles size={16} className="mt-0.5 shrink-0 text-g-pink dark:text-pink-300" />{h}
            </li>
          ))}
        </ul>
      </Reveal>
    </div>
  );
}
