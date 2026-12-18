import { Bot, Briefcase, Building2, Download, MapPin, MessagesSquare, PiggyBank } from "lucide-react";
import { Link } from "react-router-dom";
import { PDF_URL } from "../api";
import { EducationCerts, OpenSourceCarousel } from "../components/Background";
import Career from "../components/Career";
import Awards from "../components/Awards";
import CaseStudy from "../components/CaseStudy";
import CredibilityStrip from "../components/CredibilityStrip";
import PipelineDiagram from "../components/PipelineDiagram";
import avatarPng from "../assets/parth-avatar.png";
import avatarWebp from "../assets/parth-avatar.webp";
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
      {/* hero: the full-width gradient name card. Text on the left; on the right, a round profile picture (cut-out
          portrait on a deep violet disc) with a soft white/gradient ring and glow. Phones: a small avatar above the name. */}
      <section
        data-hero="card"
        className="gradient-panel rounded-[2rem] px-6 py-9 text-white shadow-2xl shadow-g-violet/30 sm:px-10 sm:py-12 lg:px-12"
      >
        <ParticleField />
        <div className="relative grid items-center gap-6 lg:grid-cols-[1fr_auto] lg:gap-12">
          {/* avatar: first on phones (above the name), right column from lg up */}
          <Reveal delay={120} className="lg:order-last">
            <div data-hero="avatar" className="relative h-24 w-24 sm:h-32 sm:w-32 lg:h-[270px] lg:w-[270px] xl:h-[300px] xl:w-[300px]">
              <span
                aria-hidden
                className="absolute -inset-3 rounded-full bg-gradient-to-tr from-white/40 via-pink-200/30 to-sky-200/40 blur-2xl motion-safe:animate-[glow-breathe_8s_ease-in-out_infinite] lg:-inset-6"
              />
              <div className="relative h-full w-full rounded-full bg-gradient-to-br from-white/90 via-pink-200/70 to-sky-200/80 p-[3px] shadow-[0_20px_50px_-10px_rgb(30_10_60/0.6)] lg:p-1">
                <div className="h-full w-full overflow-hidden rounded-full bg-[radial-gradient(circle_at_50%_30%,#3b1d6e_0%,#1a0f33_60%,#0e0820_100%)]">
                  <picture>
                    <source srcSet={avatarWebp} type="image/webp" />
                    <img
                      src={avatarPng}
                      alt="Parth Kansara"
                      width={640}
                      height={640}
                      fetchPriority="high"
                      className="block h-full w-full object-cover"
                    />
                  </picture>
                </div>
              </div>
            </div>
          </Reveal>

          <div className="space-y-4 lg:space-y-4">
            <Reveal>
              <h1 className="text-4xl font-extrabold tracking-tight drop-shadow-sm sm:text-5xl xl:text-6xl">Parth Kansara</h1>
            </Reveal>
            <Reveal delay={80}>
              <p className="text-xl font-semibold text-white/95 sm:text-2xl">{resume?.title ?? "Team Lead - GenAI & Agentic AI Solutions"}</p>
              <div className="mt-3 h-px w-48 bg-white/60" />
            </Reveal>
            <Reveal delay={160}>
              <p className="flex items-center gap-1.5 text-sm text-white/85"><MapPin size={14} /> Singapore</p>
            </Reveal>
            <Reveal delay={220}>
              <p data-headline className="max-w-xl text-lg font-bold text-white sm:text-xl">I design and ship agentic AI systems.</p>
              <p className="mt-1 max-w-xl text-[15px] leading-relaxed text-white/90 sm:text-base">
                11+ years from banking backends to GenAI: an APAC GenAI system and a RAG chatbot used by 5K+ people.
              </p>
            </Reveal>
            <Reveal delay={280} className="flex flex-wrap items-center gap-3">
              <Link to="/chat" className="btn-light"><Bot size={16} /> Ask my AI</Link>
              <a href={PDF_URL} className="btn-glass"><Download size={16} /> Download PDF</a>
              <ContactLinks />
            </Reveal>
            {/* "Now" card */}
            <Reveal delay={340} className="max-w-xl rounded-2xl border border-white/25 bg-black/20 px-4 py-3 backdrop-blur-md">
              <p className="flex flex-wrap items-baseline gap-x-2 text-sm">
                <span className="text-[10px] font-semibold uppercase tracking-[0.2em] text-white/70">Now</span>
                <span className="font-bold">{resume?.title ?? "Team Lead - GenAI & Agentic AI Solutions"} @ Accenture</span>
              </p>
              <ul className="mt-1.5 flex flex-wrap gap-x-4 gap-y-1 text-xs text-white/85">
                <li>• APAC GenAI: 3 days → under 5 min</li>
                <li>• RAG chatbot for 5K+ users</li>
                <li>• Guardrails: 45% → 87% accuracy</li>
                <li>• AABG Hackathon 2026 winner</li>
              </ul>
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

      {resume?.awards?.length ? <Awards awards={resume.awards} /> : null}

      <CredibilityStrip />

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

          <CaseStudy />

          <section>
            <EducationCerts resume={resume} />
          </section>

          <section>
            <OpenSourceCarousel projects={resume.open_source} />
          </section>

          <PipelineDiagram />
        </>
      )}
    </div>
  );
}
