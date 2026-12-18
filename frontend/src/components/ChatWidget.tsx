import Avatar from "./Avatar";
import { Bot, Maximize2, Mic, X } from "lucide-react";
import { useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { useChat } from "../hooks/useChat";
import ChatPanel from "./ChatPanel";

/**
 * Floating chat (every page but /chat, which has the full panel) plus the "Talk to my AI" voice button (every page):
 * it opens the chat if needed and asks the panel on screen to start listening.
 */
export default function ChatWidget() {
  const [open, setOpen] = useState(false);
  const { pathname } = useLocation();
  const { requestVoice } = useChat();
  const onChatPage = pathname === "/chat";

  const talk = () => {
    if (!onChatPage) setOpen(true);
    requestVoice();
  };

  return (
    // on /chat the button sits under the navbar so it never covers the chat input and send button
    <div className={`fixed right-4 z-40 flex flex-col items-end sm:right-6 ${onChatPage ? "top-[72px]" : "bottom-4 sm:bottom-6"}`}>
      {open && !onChatPage && (
        <div className="card mb-3 flex h-[min(560px,75vh)] w-[min(400px,calc(100vw-2rem))] flex-col overflow-hidden bg-white shadow-2xl dark:bg-[#0d0b1a]">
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
      <div className="flex items-center gap-2">
        <button
          data-talk
          onClick={talk}
          className="flex h-12 items-center gap-2 rounded-full border border-white/20 bg-[#140f2b]/90 px-3 text-sm font-semibold text-white shadow-lg shadow-g-violet/30 backdrop-blur transition hover:scale-105 sm:px-4"
          aria-label="Talk to my AI"
          title="Talk to my AI (voice)"
        >
          <span className="relative flex h-6 w-6 items-center justify-center rounded-full bg-gradient-to-br from-g-pink to-g-violet">
            <span aria-hidden className="absolute inset-0 rounded-full bg-g-pink/50 motion-safe:animate-[ping_2.5s_cubic-bezier(0,0,0.2,1)_infinite]" />
            <Mic size={14} className="relative" />
          </span>
          <span>Talk to my AI</span>
        </button>
        {!onChatPage && (
          <button
            onClick={() => setOpen((o) => !o)}
            className="flex h-14 w-14 items-center justify-center rounded-full bg-gradient-to-br from-g-pink via-g-violet to-g-blue text-white shadow-lg shadow-g-violet/40 transition hover:scale-105"
            aria-label={open ? "Close AI chat" : "Open AI chat"}
          >
            {open ? <X size={22} /> : <Bot size={24} />}
          </button>
        )}
      </div>
    </div>
  );
}
