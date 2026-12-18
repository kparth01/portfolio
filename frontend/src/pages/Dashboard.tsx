import { ArrowRight, Bot, Briefcase, Building2, Cpu, Download, MapPin, PiggyBank, Sparkles } from "lucide-react";
import { Link } from "react-router-dom";
import { PDF_URL } from "../api";
import Timeline from "../components/Timeline";
import { useResume } from "../hooks/useResume";

const STATS = [
  { icon: Briefcase, value: "11+", label: "Years in software engineering" },
  { icon: Building2, value: "4", label: "Companies: Accenture, SCB, MSI Global, Aurionpro" },
  { icon: PiggyBank, value: "SGD 500K+", label: "Annual savings from banking automation" },
  { icon: Cpu, value: "2", label: "Flagship systems: call-center GenAI pipeline & cloud notification platform" },
];

export default function Dashboard() {
  const { resume, error } = useResume();
  const groups = resume ? Object.entries(resume.skills) : [];

  return (
    <div className="mx-auto max-w-6xl space-y-14 px-4 py-10 sm:px-6 sm:py-16">
      <section className="grid items-center gap-10 lg:grid-cols-[1.4fr_1fr]">
        <div className="space-y-6">
          <span className="chip gap-1.5 border-brand-200 bg-brand-50 text-brand-700 dark:border-brand-500/30 dark:bg-brand-500/10 dark:text-brand-400">
            <Sparkles size={12} /> From Java / Spring backends to Generative AI
          </span>
          <h1 className="text-4xl font-extrabold tracking-tight sm:text-5xl">
            Hi, I'm <span className="bg-gradient-to-r from-brand-600 to-fuchsia-500 bg-clip-text text-transparent">Parth Kansara</span>
          </h1>
          <p className="text-xl font-semibold text-slate-700 dark:text-slate-200">Senior AI Engineer</p>
          <p className="flex items-center gap-1.5 text-sm text-slate-500 dark:text-slate-400"><MapPin size={14} /> Singapore</p>
          <p className="max-w-2xl leading-relaxed text-slate-600 dark:text-slate-300">
            11+ years building software, from Java / Spring Boot microservices for banks to Whisper + GPT-4o
            speech pipelines and grounded semantic retrieval at Accenture.
          </p>
          <div className="flex flex-wrap gap-3">
            <Link to="/chat" className="btn-primary"><Bot size={16} /> Ask my AI</Link>
            <a href={PDF_URL} className="btn-ghost"><Download size={16} /> Download PDF</a>
            <Link to="/resume" className="btn-ghost">Full resume <ArrowRight size={16} /></Link>
          </div>
        </div>
        <div className="card relative overflow-hidden p-6">
          <div className="absolute -right-16 -top-16 h-48 w-48 rounded-full bg-brand-500/20 blur-3xl" />
          <h2 className="mb-3 text-sm font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">Now</h2>
          <p className="text-lg font-semibold">Senior AI Engineer @ Accenture</p>
          <ul className="mt-3 space-y-2 text-sm text-slate-600 dark:text-slate-300">
            <li>• Multilingual call-center speech-to-text + LLM insights (Whisper, GPT-4o)</li>
            <li>• Sentiment, intent and satisfaction extraction workflows</li>
            <li>• Semantic retrieval on vector databases for grounded answers</li>
            <li>• Prompt optimisation to reduce hallucinations</li>
          </ul>
        </div>
      </section>

      <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {STATS.map(({ icon: Icon, value, label }) => (
          <div key={value + label} className="card p-5">
            <Icon size={20} className="text-brand-600 dark:text-brand-400" />
            <p className="mt-3 text-3xl font-extrabold tracking-tight">{value}</p>
            <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">{label}</p>
          </div>
        ))}
      </section>

      {error && <p className="card p-4 text-sm text-red-600">Couldn't load resume data: {error}. Is the backend running?</p>}

      <section className="grid gap-8 lg:grid-cols-2">
        <div className="card p-6">
          <h2 className="mb-6 text-xl font-bold">Career timeline</h2>
          {resume ? <Timeline roles={resume.experience} /> : <p className="text-sm text-slate-500">Loading…</p>}
        </div>
        <div className="card p-6">
          <h2 className="mb-6 text-xl font-bold">Skills</h2>
          <div className="space-y-4">
            {groups.map(([cat, items]) => (
              <div key={cat}>
                <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">{cat}</h3>
                <div className="flex flex-wrap gap-1.5">
                  {items.map((s) => (
                    <Link key={s} to={`/resume?skill=${encodeURIComponent(s)}`} className="chip hover:border-brand-400 hover:text-brand-700 dark:hover:text-brand-400">{s}</Link>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {resume && (
        <section className="card p-6">
          <h2 className="mb-4 text-xl font-bold">Highlights</h2>
          <ul className="grid gap-3 md:grid-cols-2">
            {resume.highlights.map((h) => (
              <li key={h} className="flex gap-2 text-sm text-slate-600 dark:text-slate-300"><Sparkles size={16} className="mt-0.5 shrink-0 text-brand-500" />{h}</li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
