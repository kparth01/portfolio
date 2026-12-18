export interface Role {
  company: string;
  role: string;
  period: string;
  start: string;
  end: string;
  location: string;
  employment: string;
  bullets: string[];
  skills: string[];
}

export interface Resume {
  name: string;
  headline: string;
  summary: string;
  experience: Role[];
  skills: Record<string, string[]>;
  highlights: string[];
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
