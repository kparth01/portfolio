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
  { icon: MessagesSquare, value: "80K", label: "Active users on his RAG chatbot" },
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
      {/* hero: the resume's gradient panel */}
      <section className="gradient-panel rounded-[2rem] px-6 pt-10 text-white shadow-2xl shadow-g-violet/30 sm:px-10 sm:pt-14 lg:pb-0">
        <ParticleField />
        <div className="relative grid gap-8 lg:grid-cols-[1.25fr_1fr] lg:gap-6">
          <div className="space-y-5 lg:pb-14">
            <Reveal>
              <span className="inline-flex items-center gap-1.5 rounded-full border border-white/30 bg-white/10 px-3 py-1 text-xs font-medium backdrop-blur">
                <Sparkles size={12} /> From Java / Spring backends to Generative AI
              </span>
            </Reveal>
            <Reveal delay={80}>
              <h1 className="text-4xl font-extrabold tracking-tight drop-shadow-sm sm:text-6xl">Parth Kansara</h1>
            </Reveal>
            <Reveal delay={160}>
              <p className="text-xl font-semibold text-white/95 sm:text-2xl">{resume?.title ?? "Sr. AI Engineer / Team Lead"}</p>
              <div className="mt-3 h-px w-48 bg-white/60" />
            </Reveal>
            <Reveal delay={220}>
              <p className="flex items-center gap-1.5 text-sm text-white/85"><MapPin size={14} /> Singapore</p>
            </Reveal>
            <Reveal delay={280}>
              <p className="max-w-xl text-[15px] leading-relaxed text-white/90 sm:text-base">
                11+ years from banking backends to GenAI: speech pipelines and a RAG chatbot used by 80K people.
              </p>
            </Reveal>
            <Reveal delay={340} className="flex flex-wrap gap-3 pt-1">
              <Link to="/chat" className="btn-light"><Bot size={16} /> Ask my AI</Link>
              <a href={PDF_URL} className="btn-glass"><Download size={16} /> Download PDF</a>
            </Reveal>
            <Reveal delay={400}>
              <ContactLinks />
            </Reveal>
          </div>
          {/* full portrait (background removed), standing on the bottom edge of the panel.
              Phones: the "Now" card sits above the photo; from lg up it floats over the photo's lower-left. */}
          <div className="relative -mx-6 flex flex-col items-end sm:-mx-10 lg:ml-0 lg:flex-row lg:justify-end">
            <Reveal
              delay={350}
              className="z-10 mx-6 mb-2 self-stretch rounded-2xl border border-white/25 bg-black/25 p-4 backdrop-blur-md sm:mx-10 lg:absolute lg:-left-10 lg:bottom-10 lg:m-0 lg:max-w-[250px] lg:self-auto lg:bg-black/30"
            >
              <p className="text-[10px] font-semibold uppercase tracking-[0.2em] text-white/70">Now</p>
              <p className="mt-1 text-sm font-bold leading-snug">Senior AI Engineer @ Accenture</p>
              <ul className="mt-2 space-y-1 text-xs text-white/90">
                <li>• Speech-to-text + LLM insights</li>
                <li>• RAG chatbot for 80K users</li>
                <li>• Team Lead for go-lives</li>
              </ul>
            </Reveal>
            <Reveal delay={150} className="relative w-[min(80%,340px)] lg:w-full lg:max-w-[460px]">
              {/* soft gradient glow behind the cut-out, in the site's pink → violet → blue */}
              <span
                aria-hidden
                className="absolute inset-x-[6%] bottom-0 top-[10%] rounded-full bg-gradient-to-br from-g-pink/70 via-g-violet/60 to-g-blue/70 blur-3xl motion-safe:animate-[glow-breathe_8s_ease-in-out_infinite]"
              />
              <span aria-hidden className="absolute inset-x-[22%] top-[18%] h-[45%] rounded-full bg-white/20 blur-2xl" />
              <picture>
                <source srcSet={portraitWebp} type="image/webp" />
                <img
                  src={portraitPng}
                  alt="Parth Kansara"
                  width={640}
                  height={635}
                  fetchPriority="high"
                  className="relative block w-full drop-shadow-[0_20px_40px_rgb(30_10_60/0.45)]"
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
