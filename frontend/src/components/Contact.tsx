import { Download, Linkedin, Mail, Phone, Youtube } from "lucide-react";
import { PDF_URL } from "../api";
import { useResume } from "../hooks/useResume";

const ICON = { LinkedIn: Linkedin, YouTube: Youtube, Email: Mail, Phone } as Record<string, typeof Mail>;

// Parth's AI teaching channel: a site-only link (not in resume.md's Contact section, so the PDF header is unchanged)
const YOUTUBE = { label: "YouTube", value: "youtube.com/@atechjointbyparth", href: "https://www.youtube.com/@atechjointbyparth" };

const HINT: Record<string, (v: string) => string> = {
  LinkedIn: () => "LinkedIn profile",
  YouTube: () => "YouTube: AI teaching channel",
  Email: (v) => `Email ${v}`,
  Phone: (v) => `Call ${v}`,
};

/**
 * Contact links from resume.md's Contact section (LinkedIn, e-mail, phone), plus the YouTube channel after LinkedIn.
 * hero: icon-only round buttons with an aria-label and a hover/focus tooltip. footer: icon + text.
 */
export function ContactLinks({ variant = "hero" }: { variant?: "hero" | "footer" }) {
  const { resume } = useResume();
  if (!resume?.contact.length) return null;
  const hero = variant === "hero";
  const li = resume.contact.findIndex((c) => c.label === "LinkedIn");
  const links = [...resume.contact.slice(0, li + 1), YOUTUBE, ...resume.contact.slice(li + 1)];
  return (
    <ul className={`flex flex-wrap ${hero ? "gap-2" : "gap-x-6 gap-y-2"}`} aria-label="Contact">
      {links.map((c) => {
        const Icon = ICON[c.label] ?? Mail;
        const external = c.href.startsWith("http");
        const hint = (HINT[c.label] ?? ((v: string) => v))(c.value);
        const linkProps = external ? { target: "_blank", rel: "noreferrer" } : {};
        if (!hero)
          return (
            <li key={c.label}>
              <a href={c.href || undefined} aria-label={`${c.label}: ${c.value}`} {...linkProps}
                className="inline-flex items-center gap-1.5 text-sm text-slate-600 transition hover:text-g-pink dark:text-slate-300 dark:hover:text-pink-300">
                <Icon size={15} /> {c.value}
              </a>
            </li>
          );
        return (
          <li key={c.label} className="group relative">
            <a
              href={c.href || undefined}
              aria-label={external ? `${hint} (opens in a new tab)` : hint}
              data-contact={c.label}
              {...linkProps}
              className="grid h-10 w-10 place-items-center rounded-full border border-white/30 bg-black/15 text-white backdrop-blur transition hover:-translate-y-0.5 hover:bg-white/20 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white"
            >
              <Icon size={17} aria-hidden />
            </a>
            <span
              role="tooltip"
              className="pointer-events-none absolute bottom-full left-1/2 z-30 mb-2 -translate-x-1/2 whitespace-nowrap rounded-md bg-black/85 px-2 py-1 text-xs text-white opacity-0 shadow-lg transition group-focus-within:opacity-100 group-hover:opacity-100"
            >
              {hint}
            </span>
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
          <p className="text-sm text-slate-500 dark:text-slate-400">{resume?.title ?? "Team Lead - GenAI & Agentic AI Solutions"} · Singapore</p>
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
