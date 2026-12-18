import { Bot, Maximize2, X } from "lucide-react";
import { useState } from "react";
import { Link, useLocation } from "react-router-dom";
import ChatPanel from "./ChatPanel";

export default function ChatWidget() {
  const [open, setOpen] = useState(false);
  const { pathname } = useLocation();
  if (pathname === "/chat") return null;

  return (
    <div className="fixed bottom-4 right-4 z-40 sm:bottom-6 sm:right-6">
      {open && (
        <div className="card mb-3 flex h-[min(560px,75vh)] w-[min(400px,calc(100vw-2rem))] flex-col overflow-hidden shadow-2xl">
          <div className="flex items-center justify-between border-b border-slate-200 bg-brand-600 px-4 py-3 text-white dark:border-slate-800">
            <div className="flex items-center gap-2 text-sm font-semibold"><Bot size={18} /> Ask Parth's AI</div>
            <div className="flex items-center gap-1">
              <Link to="/chat" onClick={() => setOpen(false)} className="rounded p-1 hover:bg-white/15" title="Open full chat" aria-label="Open full chat">
                <Maximize2 size={16} />
              </Link>
              <button onClick={() => setOpen(false)} className="rounded p-1 hover:bg-white/15" aria-label="Close chat"><X size={16} /></button>
            </div>
          </div>
          <ChatPanel compact />
        </div>
      )}
      <button
        onClick={() => setOpen((o) => !o)}
        className="ml-auto flex h-14 w-14 items-center justify-center rounded-full bg-brand-600 text-white shadow-lg transition hover:scale-105 hover:bg-brand-700"
        aria-label={open ? "Close AI chat" : "Open AI chat"}
      >
        {open ? <X size={22} /> : <Bot size={24} />}
      </button>
    </div>
  );
}
