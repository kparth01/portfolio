export interface Project {
  name: string;
  description: string;
  /** agentic-AI work, shown in its own box on the role card */
  agentic?: boolean;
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
  awards?: { name: string; description: string }[];
  work_authorization?: string[];
  contact: { label: string; value: string; href: string }[];
}

export interface Source {
  /** citation number in the answer, e.g. 2 for [2] */
  n?: number;
  id: string;
  section: string;
  role: string;
  company: string;
  period: string;
  score: number;
}

/** One step the chat agent took for an answer: which model ran and the tokens it used. */
export interface AgentStep {
  step: string;
  model: string;
  input_tokens: number;
  output_tokens: number;
  ms: number;
  detail: string;
  estimated: boolean;
}

export interface Usage {
  input_tokens: number;
  output_tokens: number;
  total_tokens: number;
  model_calls: number;
  ms: number;
  estimated: boolean;
}

export interface ChatResponse {
  answer: string;
  grounded: boolean;
  sources: Source[];
  blocked: boolean;
  intent?: string;
  steps?: AgentStep[];
  usage?: Usage;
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
  intent?: string;
  steps?: AgentStep[];
  usage?: Usage;
  /** true while the answer is still arriving */
  streaming?: boolean;
}
