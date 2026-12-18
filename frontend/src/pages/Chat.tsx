import { ShieldCheck } from "lucide-react";
import ChatPanel from "../components/ChatPanel";

export default function ChatPage() {
  return (
    <div className="mx-auto flex h-[calc(100vh-61px)] max-w-3xl flex-col px-4 py-6 sm:px-6">
      <div className="mb-4">
        <h1 className="text-2xl font-extrabold tracking-tight">Ask <span className="text-gradient">Parth's AI</span></h1>
        <p className="mt-1 flex items-center gap-1.5 text-sm text-slate-500 dark:text-slate-400">
          <ShieldCheck size={14} className="text-emerald-500" />
          Answers come only from Parth's profile, are fact-checked, and cite their sources. Voice works too.
        </p>
      </div>
      <div className="card glow-ring min-h-0 flex-1 overflow-hidden">
        <ChatPanel />
      </div>
    </div>
  );
}
