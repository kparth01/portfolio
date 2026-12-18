import { Bot, Briefcase, Building2, Download, MapPin, MessagesSquare, PiggyBank } from "lucide-react";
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
      {/* hero: editorial / poster style. Black panel, oversized name on the left with the gradient as accent,
          cut-out portrait standing on the panel's bottom edge on the right. The panel stays black in both themes. */}
      <section className="relative isolate overflow-hidden rounded-[2rem] bg-[#060509] text-white shadow-2xl shadow-black/50 ring-1 ring-white/10 lg:min-h-[600px]">
        <ParticleField />
        {/* gradient hairline + glow behind the portrait */}
        <div aria-hidden className="absolute inset-x-0 top-0 h-[3px] bg-gradient-to-r from-g-pink via-g-violet to-g-blue" />
        <div
          aria-hidden
          className="absolute -bottom-[15%] -right-[10%] h-[70%] w-[90%] rounded-full bg-gradient-to-tr from-g-pink/45 via-g-violet/40 to-g-blue/45 blur-[90px] motion-safe:animate-[glow-breathe_9s_ease-in-out_infinite] lg:h-[95%] lg:w-[60%]"
        />
        <div aria-hidden className="absolute -left-24 -top-24 h-72 w-72 rounded-full bg-g-violet/20 blur-[100px]" />

        {/* left: poster type + details (in front of the portrait where they meet) */}
        <div className="relative z-20 px-6 pt-10 sm:px-10 sm:pt-14 lg:w-[60%] lg:pb-14">
          <Reveal>
            <p className="flex items-center gap-3 text-[11px] font-semibold uppercase tracking-[0.32em] text-white/60">
              <span className="h-px w-10 bg-gradient-to-r from-g-pink to-g-blue" />
              From Java backends to Generative AI
            </p>
          </Reveal>
          <Reveal delay={80}>
            <h1 className="mt-5 text-[clamp(3.4rem,12.5vw,8rem)] font-black uppercase leading-[0.84] tracking-[-0.045em]">
              <span className="block">Parth</span>
              <span className="block bg-gradient-to-r from-pink-400 via-violet-400 to-sky-400 bg-clip-text pb-[0.06em] text-transparent">
                Kansara
              </span>
            </h1>
          </Reveal>
          <Reveal delay={160} className="mt-6 flex flex-wrap items-center gap-x-4 gap-y-2">
            <p className="text-xl font-semibold sm:text-2xl">{resume?.title ?? "Sr. AI Engineer / Team Lead"}</p>
            <p className="inline-flex items-center gap-1.5 text-sm text-white/60"><MapPin size={14} /> Singapore</p>
          </Reveal>
          <Reveal delay={240}>
            <p className="mt-4 max-w-md text-[15px] leading-relaxed text-white/75 sm:text-base">
              11+ years from banking backends to GenAI: speech pipelines and a RAG chatbot used by 5K+ people.
            </p>
          </Reveal>
          <Reveal delay={320} className="mt-6 flex flex-wrap gap-3">
            <Link to="/chat" className="btn-light"><Bot size={16} /> Ask my AI</Link>
            <a href={PDF_URL} className="btn-glass"><Download size={16} /> Download PDF</a>
          </Reveal>
          <Reveal delay={400} className="mt-5">
            <ContactLinks />
          </Reveal>
        </div>

        {/* right: portrait. Phones: below the text, with the "Now" card above it. lg: pinned to the right half. */}
        <div className="relative z-10 mt-8 flex flex-col items-end lg:absolute lg:inset-y-0 lg:right-0 lg:mt-0 lg:w-[50%] lg:flex-row lg:items-end lg:justify-end">
          <Reveal
            delay={360}
            className="z-20 mx-6 mb-3 self-stretch rounded-2xl border border-white/15 bg-white/[0.06] p-4 backdrop-blur-md sm:mx-10 lg:absolute lg:bottom-8 lg:right-8 lg:m-0 lg:w-[230px] lg:self-auto lg:bg-black/45"
          >
            <p className="text-[10px] font-semibold uppercase tracking-[0.2em] text-pink-300">Now</p>
            <p className="mt-1 text-sm font-bold leading-snug">Senior AI Engineer @ Accenture</p>
            <ul className="mt-2 space-y-1 text-xs text-white/80">
              <li>• Speech-to-text + LLM insights</li>
              <li>• RAG chatbot for 5K+ users</li>
              <li>• Team Lead for go-lives</li>
            </ul>
          </Reveal>
          <Reveal delay={150} className="relative w-[min(82%,360px)] lg:h-[93%] lg:w-auto">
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
