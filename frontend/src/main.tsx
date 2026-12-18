import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import ChatWidget from "./components/ChatWidget";
import Navbar from "./components/Navbar";
import { ChatProvider } from "./hooks/useChat";
import { ResumeProvider } from "./hooks/useResume";
import "./index.css";
import ChatPage from "./pages/Chat";
import Dashboard from "./pages/Dashboard";
import ResumePage from "./pages/Resume";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <BrowserRouter>
      <ResumeProvider>
        <ChatProvider>
          <div className="ambient" aria-hidden />
          <Navbar />
          <main>
            <Routes>
              <Route path="/" element={<Dashboard />} />
              <Route path="/resume" element={<ResumePage />} />
              <Route path="/chat" element={<ChatPage />} />
              <Route path="*" element={<Dashboard />} />
            </Routes>
          </main>
          <ChatWidget />
        </ChatProvider>
      </ResumeProvider>
    </BrowserRouter>
  </StrictMode>,
);
