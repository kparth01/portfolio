import { Download, Moon, Sun } from "lucide-react";
import { NavLink } from "react-router-dom";
import { PDF_URL } from "../api";
import { useTheme } from "../hooks/useTheme";

const link = ({ isActive }: { isActive: boolean }) =>
  `rounded-lg px-3 py-2 text-sm font-medium transition ${
    isActive
      ? "bg-brand-50 text-brand-700 dark:bg-brand-500/15 dark:text-brand-400"
      : "text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white"
  }`;

export default function Navbar() {
  const { dark, toggle } = useTheme();
  return (
    <header className="sticky top-0 z-30 border-b border-slate-200/70 bg-white/80 backdrop-blur dark:border-slate-800/70 dark:bg-slate-950/80">
      <nav className="mx-auto flex max-w-6xl items-center justify-between gap-2 px-4 py-3 sm:px-6">
        <NavLink to="/" className="flex items-center gap-2 font-bold tracking-tight">
          <span className="grid h-8 w-8 place-items-center rounded-lg bg-brand-600 text-sm text-white">PK</span>
          <span className="hidden sm:inline">Parth Kansara</span>
        </NavLink>
        <div className="flex items-center gap-1">
          <NavLink to="/" end className={link}>Dashboard</NavLink>
          <NavLink to="/resume" className={link}>Resume</NavLink>
          <NavLink to="/chat" className={link}>Ask AI</NavLink>
          <a href={PDF_URL} className="ml-1 hidden rounded-lg p-2 text-slate-600 hover:bg-slate-100 sm:inline-flex dark:text-slate-300 dark:hover:bg-slate-800" title="Download PDF" aria-label="Download PDF">
            <Download size={18} />
          </a>
          <button onClick={toggle} className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800" aria-label="Toggle dark mode" title="Toggle theme">
            {dark ? <Sun size={18} /> : <Moon size={18} />}
          </button>
        </div>
      </nav>
    </header>
  );
}
