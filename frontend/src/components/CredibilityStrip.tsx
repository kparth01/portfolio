import { ExternalLink, Instagram, Puzzle, Youtube } from "lucide-react";
import { useEffect, useState } from "react";
import { fetchCredibility } from "../api";
import Reveal from "./Reveal";

/**
 * Public proof, real items only: Parth's VS Code extension (the install count is shown only when the backend
 * just read it from the Marketplace API, never a hard-coded number) and his own YouTube and Instagram channels.
 * No talks or hackathon results are listed because none are on record.
 */
export default function CredibilityStrip() {
  const [installs, setInstalls] = useState<number | null>(null);
  useEffect(() => {
    fetchCredibility().then((c) => setInstalls(c.ollama_codex_installs)).catch(() => setInstalls(null));
  }, []);

  const items = [
    {
      icon: Puzzle,
      title: "Ollama Codex",
      detail: installs ? `${installs.toLocaleString("en-US")} installs on the VS Code Marketplace` : "Published on the VS Code Marketplace",
      href: "https://marketplace.visualstudio.com/items?itemName=kparth01.ollama-codex",
    },
    {
      icon: Youtube,
      title: "Building JARVIS",
      detail: "YouTube series: a local, privacy-first AI agent, built in public",
      href: "https://www.youtube.com/@atechjointbyparth",
    },
    {
      icon: Instagram,
      title: "@atechjoint",
      detail: "Parth's Instagram series",
      href: "https://www.instagram.com/atechjoint/",
    },
  ];

  return (
    <section data-credibility aria-label="Credibility" className="grid gap-3 sm:grid-cols-3">
      {items.map(({ icon: Icon, title, detail, href }, i) => (
        <Reveal key={title} delay={i * 70}>
          <a
            href={href}
            target="_blank"
            rel="noreferrer"
            className="card glow-ring group flex h-full items-center gap-3 p-4 transition hover:-translate-y-0.5"
          >
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-g-pink/15 to-g-blue/15 text-g-violet dark:text-pink-300">
              <Icon size={20} />
            </span>
            <span className="min-w-0 flex-1">
              <span className="block font-semibold text-slate-900 dark:text-white">{title}</span>
              <span data-detail className="block text-xs text-slate-600 dark:text-slate-400">{detail}</span>
            </span>
            <ExternalLink size={14} className="shrink-0 text-slate-400 transition group-hover:text-g-violet" />
          </a>
        </Reveal>
      ))}
    </section>
  );
}
