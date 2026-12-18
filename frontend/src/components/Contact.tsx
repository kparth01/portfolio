import { Download, Linkedin, Mail, Phone } from "lucide-react";
import { PDF_URL } from "../api";
import { useResume } from "../hooks/useResume";

const ICON = { LinkedIn: Linkedin, Email: Mail, Phone } as Record<string, typeof Mail>;

/** Contact links from resume.md's Contact section (LinkedIn, e-mail, phone). */
export function ContactLinks({ variant = "hero" }: { variant?: "hero" | "footer" }) {
  const { resume } = useResume();
  if (!resume?.contact.length) return null;
  const cls =
    variant === "hero"
      ? "inline-flex items-center gap-1.5 rounded-full border border-white/25 bg-black/15 px-3 py-1.5 text-[13px] text-white/95 sm:text-sm backdrop-blur transition hover:bg-white/15"
      : "inline-flex items-center gap-1.5 text-sm text-slate-600 transition hover:text-g-pink dark:text-slate-300 dark:hover:text-pink-300";
  return (
    <ul className={`flex flex-wrap ${variant === "hero" ? "gap-2" : "gap-x-6 gap-y-2"}`} aria-label="Contact">
      {resume.contact.map((c) => {
        const Icon = ICON[c.label] ?? Mail;
        const external = c.href.startsWith("http");
        return (
          <li key={c.label}>
            <a
              href={c.href || undefined}
              className={cls}
              aria-label={`${c.label}: ${c.value}`}
              {...(external ? { target: "_blank", rel: "noreferrer" } : {})}
            >
              <Icon size={15} /> {c.value}
            </a>
          </li>
        );
      })}
    </ul>
  );
}

export function Footer() {
  const { resume } = useResume();
  return (
    <footer className="mt-20 border-t border-slate-200 dark:border-white/10">
      <div className="mx-auto flex max-w-6xl flex-col gap-6 px-4 py-10 sm:px-6 md:flex-row md:items-center md:justify-between">
        <div>
          <p className="text-lg font-bold">{resume?.name ?? "Parth Kansara"}</p>
          <p className="text-sm text-slate-500 dark:text-slate-400">{resume?.title ?? "Sr. AI Engineer / Team Lead"} · Singapore</p>
        </div>
        <div className="flex flex-col gap-4 md:items-end">
          <ContactLinks variant="footer" />
          <a href={PDF_URL} className="inline-flex items-center gap-1.5 text-sm font-medium text-g-violet hover:underline dark:text-violet-300">
            <Download size={14} /> Download resume (PDF)
          </a>
        </div>
      </div>
    </footer>
  );
}
