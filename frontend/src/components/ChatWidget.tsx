import Avatar from "./Avatar";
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
        <div className="card mb-3 flex bg-white dark:bg-[#0d0b1a] h-[min(560px,75vh)] w-[min(400px,calc(100vw-2rem))] flex-col overflow-hidden shadow-2xl">
          <div className="flex items-center justify-between border-b border-white/10 bg-gradient-to-r from-g-pink via-g-violet to-g-blue px-4 py-3 text-white">
            <div className="flex items-center gap-2 text-sm font-semibold"><Avatar size={26} ring={1.5} /> Ask Parth's AI</div>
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
        className="ml-auto flex h-14 w-14 items-center justify-center rounded-full bg-gradient-to-br from-g-pink via-g-violet to-g-blue text-white shadow-lg shadow-g-violet/40 transition hover:scale-105"
        aria-label={open ? "Close AI chat" : "Open AI chat"}
      >
        {open ? <X size={22} /> : <Bot size={24} />}
      </button>
    </div>
  );
}
