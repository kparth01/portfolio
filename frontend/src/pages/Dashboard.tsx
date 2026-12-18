import { Bot, Briefcase, Building2, Download, MapPin, MessagesSquare, PiggyBank, Sparkles } from "lucide-react";
import { Link } from "react-router-dom";
import { PDF_URL } from "../api";
import { EducationCerts, OpenSourceCarousel } from "../components/Background";
import Career from "../components/Career";
import portraitPng from "../assets/parth-portrait.png";
import portraitWebp from "../assets/parth-portrait.webp";
import { ContactLinks } from "../components/Contact";
import ParticleField from "../components/ParticleField";
import Reveal from "../components/Reveal";
import SkillCloud from "../components/SkillCloud";
import { useResume } from "../hooks/useResume";

const STATS = [
  { icon: Briefcase, value: "11+", label: "Years in software engineering" },
  { icon: Building2, value: "4", label: "Companies: Accenture, SCB, MSI Global, Aurionpro" },
  { icon: MessagesSquare, value: "5K+", label: "Active users on his RAG chatbot" },
  { icon: PiggyBank, value: "SGD 500K+", label: "Annual savings from banking automation" },
];

export function SectionTitle({ kicker, title }: { kicker: string; title: string }) {
  return (
    <div className="mb-6">
      <p className="text-xs font-semibold uppercase tracking-[0.22em] text-g-pink dark:text-pink-300">{kicker}</p>
      <h2 className="mt-1 text-2xl font-extrabold tracking-tight sm:text-3xl">{title}</h2>
    </div>
  );
}

export default function Dashboard() {
  const { resume, error } = useResume();

  return (
    <div className="mx-auto max-w-6xl space-y-16 px-4 py-8 sm:px-6 sm:py-12">
      {/* hero: a black panel with the portrait and its glow on the right; on the left, the gradient name card
          (pill, name, title + divider, Singapore, intro, buttons, contacts) with the "Now" card in its own spot below.
          Phones stack: name card, then the portrait. The outer panel stays black in both themes. */}
      <section className="relative isolate overflow-hidden rounded-[2rem] bg-[#060509] p-3 text-white shadow-2xl shadow-black/50 ring-1 ring-white/10 sm:p-4">
        <div aria-hidden className="absolute inset-x-0 top-0 h-[3px] bg-gradient-to-r from-g-pink via-g-violet to-g-blue" />
        <div
          aria-hidden
          className="absolute -bottom-[10%] -right-[5%] h-[45%] w-[90%] rounded-full bg-gradient-to-tr from-g-pink/45 via-g-violet/40 to-g-blue/45 blur-[90px] motion-safe:animate-[glow-breathe_9s_ease-in-out_infinite] lg:h-[90%] lg:w-[45%]"
        />
        <div className="relative grid gap-4 lg:grid-cols-2 lg:items-stretch">
          {/* left: the gradient name card */}
          <div data-hero="card" className="gradient-panel rounded-[1.6rem] px-5 py-8 sm:px-8 lg:px-7 lg:py-7">
            <ParticleField />
            <div className="relative space-y-4 lg:space-y-3.5">
              <Reveal>
                <span className="inline-flex items-center gap-1.5 rounded-full border border-white/30 bg-white/10 px-3 py-1 text-xs font-medium backdrop-blur">
                  <Sparkles size={12} /> From Java / Spring backends to Generative AI
                </span>
              </Reveal>
              <Reveal delay={80}>
                <h1 className="text-4xl font-extrabold tracking-tight drop-shadow-sm sm:text-5xl lg:text-[2.6rem] xl:text-5xl">Parth Kansara</h1>
              </Reveal>
              <Reveal delay={160}>
                <p className="text-xl font-semibold text-white/95 sm:text-2xl lg:text-xl">{resume?.title ?? "Sr. AI Engineer / Team Lead"}</p>
                <div className="mt-2.5 h-px w-48 bg-white/60" />
              </Reveal>
              <Reveal delay={220}>
                <p className="flex items-center gap-1.5 text-sm text-white/85"><MapPin size={14} /> Singapore</p>
              </Reveal>
              <Reveal delay={280}>
                <p className="max-w-xl text-[15px] leading-relaxed text-white/90 sm:text-base lg:text-sm">
                  11+ years from banking backends to GenAI: speech pipelines and a RAG chatbot used by 5K+ people.
                </p>
              </Reveal>
              <Reveal delay={340} className="flex flex-wrap gap-3">
                <Link to="/chat" className="btn-light"><Bot size={16} /> Ask my AI</Link>
                <a href={PDF_URL} className="btn-glass"><Download size={16} /> Download PDF</a>
              </Reveal>
              <Reveal delay={400}>
                <ContactLinks />
              </Reveal>
              {/* "Now" card: its own spot under the contacts, never over the portrait */}
              <Reveal delay={460} className="max-w-xl rounded-2xl border border-white/25 bg-black/20 px-4 py-3 backdrop-blur-md">
                <p className="flex flex-wrap items-baseline gap-x-2 text-sm">
                  <span className="text-[10px] font-semibold uppercase tracking-[0.2em] text-white/70">Now</span>
                  <span className="font-bold">Senior AI Engineer @ Accenture</span>
                </p>
                <ul className="mt-1.5 flex flex-wrap gap-x-4 gap-y-1 text-xs text-white/85">
                  <li>• Speech-to-text + LLM insights</li>
                  <li>• RAG chatbot for 5K+ users</li>
                  <li>• Team Lead for go-lives</li>
                </ul>
              </Reveal>
            </div>
          </div>

          {/* right: portrait on the black panel, standing on its bottom edge (same size as v7). Hidden on phones. */}
          <div data-hero="photo" className="relative -mb-3 hidden items-end justify-center sm:-mb-4 sm:flex lg:justify-end">
            <Reveal delay={150} className="relative w-[min(72%,300px)] pt-4 lg:h-[400px] lg:w-auto lg:pt-0 xl:h-[460px]">
              <picture>
                <source srcSet={portraitWebp} type="image/webp" />
                <img
                  src={portraitPng}
                  alt="Parth Kansara"
                  width={640}
                  height={635}
                  fetchPriority="high"
                  className="relative block h-auto w-full drop-shadow-[0_0_50px_rgb(168_85_247/0.35)] lg:h-full lg:w-auto lg:max-w-none"
                />
              </picture>
            </Reveal>
          </div>
        </div>
      </section>

      <section className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {STATS.map(({ icon: Icon, value, label }, i) => (
          <Reveal key={label} delay={i * 70} className="card glow-ring p-5">
            <Icon size={20} className="text-g-pink dark:text-pink-300" />
            <p className="text-gradient mt-3 text-3xl font-extrabold tracking-tight">{value}</p>
            <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">{label}</p>
          </Reveal>
        ))}
      </section>

      {error && <p className="card p-4 text-sm text-red-600">Couldn't load resume data: {error}. Is the backend running?</p>}

      {resume && (
        <>
          <section>
            <Reveal><SectionTitle kicker="Toolbox" title="Skills" /></Reveal>
            <div className="card overflow-hidden p-6 sm:p-8">
              <SkillCloud skills={resume.skills} />
            </div>
          </section>

          <section>
            <Reveal><SectionTitle kicker="Career" title="Roles & impact" /></Reveal>
            <Career roles={resume.experience} />
          </section>

          <section>
            <EducationCerts resume={resume} />
          </section>

          <section>
            <OpenSourceCarousel projects={resume.open_source} />
          </section>
        </>
      )}
    </div>
  );
}
