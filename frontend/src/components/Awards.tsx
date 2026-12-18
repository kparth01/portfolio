import { Trophy } from "lucide-react";
import Reveal from "./Reveal";

/** Hackathon wins from the resume's Awards section (same text the PDF and the chatbot use). */
export default function Awards({ awards }: { awards: { name: string; description: string }[] }) {
  return (
    <section data-awards aria-labelledby="awards-heading">
      <h2 id="awards-heading" className="mb-3 text-lg font-bold text-slate-900 dark:text-white">Awards</h2>
      <div className="grid gap-3 md:grid-cols-2">
        {awards.map((a, i) => (
          <Reveal key={a.name} delay={i * 70} className="card glow-ring flex gap-3 p-4">
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-amber-400/20 to-g-pink/15 text-amber-600 dark:text-amber-300">
              <Trophy size={20} />
            </span>
            <span className="min-w-0">
              <span className="block font-semibold text-slate-900 dark:text-white">{a.name}</span>
              <span className="mt-1 block text-sm text-slate-600 dark:text-slate-400">{a.description}</span>
            </span>
          </Reveal>
        ))}
      </div>
    </section>
  );
}
