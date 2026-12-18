import { Award, ChevronLeft, ChevronRight, ExternalLink, GitBranch, GraduationCap, Github, PlayCircle, Puzzle, Star } from "lucide-react";
import { useRef } from "react";
import type { Resume } from "../types";
import Reveal from "./Reveal";

export function EducationCerts({ resume }: { resume: Resume }) {
  return (
    <div className="grid gap-5 md:grid-cols-2">
      <Reveal className="card glow-ring p-6">
        <h2 className="flex items-center gap-2 text-xl font-bold"><GraduationCap className="text-g-pink dark:text-pink-300" size={22} /> Education</h2>
        <ul className="mt-4 space-y-3">
          {resume.education.map((e) => (
            <li key={e.detail}>
              <p className="text-xs font-semibold uppercase tracking-[0.16em] text-slate-500 dark:text-slate-400">{e.period}</p>
              <p className="mt-1 font-medium">{e.detail}</p>
            </li>
          ))}
        </ul>
      </Reveal>
      <Reveal delay={80} className="card glow-ring p-6">
        <h2 className="flex items-center gap-2 text-xl font-bold"><Award className="text-g-blue dark:text-sky-300" size={22} /> Certifications</h2>
        <ul className="mt-4 space-y-2">
          {resume.certifications.map((c) => (
            <li key={c} className="flex items-center gap-2 font-medium">
              <span className="h-2 w-2 rounded-full bg-gradient-to-r from-g-pink to-g-blue" /> {c}
            </li>
          ))}
        </ul>
      </Reveal>
    </div>
  );
}

const ICONS: Record<string, typeof Github> = { GitHub: Github, "Live demo": PlayCircle, "VS Code Marketplace": Puzzle };

/** Open-source projects as cards that slide horizontally (swipe, trackpad, or the arrow buttons). */
export function OpenSourceCarousel({ projects: all }: { projects: Resume["open_source"] }) {
  // top projects first (the API already orders them; this keeps it true for any data)
  const projects = [...all].sort((a, b) => Number(b.top) - Number(a.top));
  const track = useRef<HTMLDivElement>(null);
  const slide = (dir: number) => {
    const el = track.current;
    if (!el) return;
    const card = el.querySelector<HTMLElement>("[data-card]");
    el.scrollBy({ left: dir * ((card?.offsetWidth ?? 320) + 20), behavior: "smooth" });
  };
  return (
    <Reveal>
      <div className="mb-5 flex items-end justify-between gap-4">
        <div>
          <h2 className="flex items-center gap-2 text-2xl font-bold"><GitBranch className="text-g-violet dark:text-violet-300" size={24} /> Open source</h2>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">Agentic AI projects · top projects first</p>
        </div>
        <div className="flex gap-2">
          <button onClick={() => slide(-1)} className="btn-ghost h-10 w-10 p-0" aria-label="Previous project"><ChevronLeft size={18} /></button>
          <button onClick={() => slide(1)} className="btn-ghost h-10 w-10 p-0" aria-label="Next project"><ChevronRight size={18} /></button>
        </div>
      </div>
      <div
        ref={track}
        className="no-scrollbar -mx-4 flex snap-x snap-mandatory scroll-px-4 gap-5 overflow-x-auto scroll-smooth px-4 pb-4 sm:-mx-6 sm:scroll-px-6 sm:px-6"
        tabIndex={0}
        aria-label="Open source projects"
      >
        {projects.map((p, i) => (
          <article
            key={p.name}
            data-card
            data-top={p.top || undefined}
            className={`card glow-ring relative flex w-[85%] shrink-0 snap-start flex-col overflow-hidden p-6 sm:w-[380px] lg:w-[calc((100%-2.5rem)/3)] ${p.top ? "glow-on" : ""}`}
          >
            <div className={`absolute inset-x-0 top-0 h-1 bg-gradient-to-r ${["from-g-pink to-g-violet", "from-g-violet to-g-blue", "from-g-blue to-g-pink"][i % 3]}`} />
            <div className="flex items-center justify-between gap-2">
              <p className="text-xs font-semibold uppercase tracking-[0.16em] text-slate-500 dark:text-slate-400">Agentic AI</p>
              {p.top && (
                <span className="inline-flex items-center gap-1 rounded-full bg-gradient-to-r from-g-pink to-g-violet px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-white">
                  <Star size={10} className="fill-current" /> Top project
                </span>
              )}
            </div>
            {/* display names in the sans face; raw repo slugs (no spaces) in mono */}
            <h3 className={`mt-2 break-words font-semibold text-slate-900 dark:text-white ${/\s/.test(p.name) ? "text-lg" : "font-mono text-base"}`}>{p.name}</h3>
            <p className="mt-2 flex-1 text-sm leading-relaxed text-slate-600 dark:text-slate-300">{p.description}</p>
            <div className="mt-5 flex flex-wrap gap-2">
              {p.links.length === 0 && <span className="text-xs text-slate-400">Link coming soon</span>}
              {p.links.map((l) => {
                const Icon = ICONS[l.label] ?? ExternalLink;
                return (
                  <a key={l.url} href={l.url} target="_blank" rel="noreferrer" className={l.label === "Live demo" ? "btn-primary px-3 py-2" : "btn-ghost px-3 py-2"}>
                    <Icon size={15} /> {l.label}
                  </a>
                );
              })}
            </div>
          </article>
        ))}
      </div>
    </Reveal>
  );
}
