import { useCallback, useRef, useState } from "react";

/* Browser-native speech (Web Speech API): used when the backend has no cloud voice keys. */

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnyRecognition = any;

function getRecognitionCtor(): (new () => AnyRecognition) | null {
  const w = window as unknown as Record<string, unknown>;
  return (w.SpeechRecognition || w.webkitSpeechRecognition || null) as (new () => AnyRecognition) | null;
}

export const browserSpeechSupported = () => typeof window !== "undefined" && !!getRecognitionCtor();

/** Sentence-aligned pieces of at most ~maxChars, in order. */
export function splitForSpeech(text: string, maxChars = 200): string[] {
  const pieces: string[] = [];
  for (let s of text.split(/(?<=[.!?])\s+|\n+/)) {
    s = s.trim();
    while (s.length > maxChars) {
      const cut = Math.max(s.lastIndexOf(", ", maxChars), s.lastIndexOf(" ", maxChars));
      const at = cut > 0 ? cut : maxChars;
      pieces.push(s.slice(0, at + 1).trim());
      s = s.slice(at + 1).trim();
    }
    if (!s) continue;
    if (pieces.length && pieces[pieces.length - 1].length + 1 + s.length <= maxChars) pieces[pieces.length - 1] += " " + s;
    else pieces.push(s);
  }
  return pieces;
}

/* Long answers are queued as short utterances: Chrome's speech engine stops a single long utterance after
   about 15 seconds, so a long answer used to go silent part-way (v28.10). */
export function speakText(text: string) {
  if (!("speechSynthesis" in window)) return;
  window.speechSynthesis.cancel();
  for (const piece of splitForSpeech(text.replace(/\s*\[\d+(?:,\s*\d+)*\]/g, ""))) {
    const u = new SpeechSynthesisUtterance(piece);
    u.lang = "en-US";
    u.rate = 1.02;
    window.speechSynthesis.speak(u);
  }
}

/** start() resolves with the final transcript (or "" if nothing was heard). */
export function useBrowserSpeech() {
  const [listening, setListening] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const recRef = useRef<AnyRecognition | null>(null);

  const start = useCallback((): Promise<string> => {
    const Ctor = getRecognitionCtor();
    if (!Ctor) return Promise.resolve("");
    setError(null);
    window.speechSynthesis?.cancel();
    return new Promise((resolve) => {
      const rec = new Ctor();
      rec.lang = "en-US";
      rec.interimResults = false;
      rec.maxAlternatives = 1;
      let transcript = "";
      rec.onresult = (e: AnyRecognition) => {
        transcript = Array.from(e.results as ArrayLike<AnyRecognition>).map((r) => r[0].transcript).join(" ");
      };
      rec.onerror = (e: AnyRecognition) => {
        if (e.error !== "no-speech" && e.error !== "aborted") setError(`Speech recognition error: ${e.error}`);
      };
      rec.onend = () => {
        setListening(false);
        recRef.current = null;
        resolve(transcript.trim());
      };
      recRef.current = rec;
      setListening(true);
      rec.start();
    });
  }, []);

  const stop = useCallback(() => recRef.current?.stop(), []);

  return { listening, start, stop, error, supported: browserSpeechSupported() };
}
