import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { fetchResume } from "../api";
import type { Resume } from "../types";

interface ResumeState {
  resume: Resume | null;
  error: string | null;
}

const Ctx = createContext<ResumeState>({ resume: null, error: null });

export function ResumeProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<ResumeState>({ resume: null, error: null });
  useEffect(() => {
    fetchResume()
      .then((resume) => setState({ resume, error: null }))
      .catch((e: Error) => setState({ resume: null, error: e.message }));
  }, []);
  return <Ctx.Provider value={state}>{children}</Ctx.Provider>;
}

export const useResume = () => useContext(Ctx);

const MONTHS: Record<string, number> = {
  jan: 0, feb: 1, mar: 2, apr: 3, may: 4, jun: 5, jul: 6, aug: 7, sep: 8, oct: 9, nov: 10, dec: 11,
};

export function parseMonth(s: string): Date {
  if (!s || /present/i.test(s)) return new Date();
  const [m, y] = s.trim().split(/\s+/);
  return new Date(Number(y), MONTHS[m.slice(0, 3).toLowerCase()] ?? 0, 1);
}

export function durationLabel(start: string, end: string): string {
  const a = parseMonth(start);
  const b = parseMonth(end);
  const months = Math.max(1, (b.getFullYear() - a.getFullYear()) * 12 + b.getMonth() - a.getMonth() + 1);
  const y = Math.floor(months / 12);
  const m = months % 12;
  return [y ? `${y} yr${y > 1 ? "s" : ""}` : "", m ? `${m} mo${m > 1 ? "s" : ""}` : ""].filter(Boolean).join(" ");
}
