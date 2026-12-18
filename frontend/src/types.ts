export interface Project {
  name: string;
  description: string;
}

export interface Role {
  company: string;
  role: string;
  note: string;
  featured: Project | null;
  projects: Project[];
  period: string;
  start: string;
  end: string;
  location: string;
  employment: string;
  bullets: string[];
  skills: string[];
}

export interface OpenSourceProject {
  name: string;
  description: string;
  links: { label: string; url: string }[];
  top: boolean;
}

export interface Resume {
  name: string;
  headline: string;
  title: string;
  location: string;
  summary: string;
  experience: Role[];
  skills: Record<string, string[]>;
  education: { period: string; detail: string }[];
  certifications: string[];
  open_source: OpenSourceProject[];
  highlights: string[];
  contact: { label: string; value: string; href: string }[];
}

export interface Source {
  id: string;
  section: string;
  role: string;
  company: string;
  period: string;
  score: number;
}

export interface ChatResponse {
  answer: string;
  grounded: boolean;
  sources: Source[];
  blocked: boolean;
  session_id: string;
  transcript?: string;
  audio?: string | null;
  audio_mime?: string | null;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  grounded?: boolean;
  sources?: Source[];
  blocked?: boolean;
  viaVoice?: boolean;
}
