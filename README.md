# Parth Kansara: interactive resume + grounded AI assistant

Parth Kansara's portfolio, with an AI assistant that answers questions about his career using only facts from his resume.

**Live site: https://kansaraparth.com**

![Dashboard](docs/screenshots/dashboard.png)
![Ask AI chat](docs/screenshots/chat.png)

## Features

- **LangGraph ReAct agent:** a gpt-4o-mini classifier routes each message (greeting, goodbye, capabilities,
  profile, evaluative, off-topic, abuse/injection); profile questions go to a ReAct agent that looks facts up with
  retrieval tools (search, role lookup, career timeline, highlights) over `data/resume.md` (FAISS), after vague
  follow-ups are rewritten.
- **"Why hire Parth?":** fit, strengths and why-hire questions get a short pitch tailored to the role named, built
  only from cited profile facts, which ends by asking the visitor's tech stack so the next answer can match it.
- **Grounded answers:** every sentence cites its source and each claim is fact-checked (LLM judge plus embedding
  similarity) before it is shown.
- **Streamed answers:** each agent step shows live while the answer is built; the fact-checked answer then streams
  in (server-sent events). Nothing is streamed before the fact-check and output guardrail have run.
- **"Show how I answered":** a collapsed panel under every answer lists each step with its model and input/output
  tokens, plus the totals (also written to the server log).
- **Guardrails:** prompt-injection, persona-switch, system-prompt and off-topic requests are refused; invented
  employers and numbers are stripped, and phone numbers or e-mails never appear in chat (contact questions
  point to the page's contact links).
- **Voice:** a floating "Talk to my AI" button on every page; ask by microphone and hear answers (OpenAI / Gemini
  speech in the cloud, the browser's speech engine locally).
- **Dashboard:** gradient hero with a profile picture, stats, a credibility strip (Ollama Codex installs read live
  from the VS Code Marketplace, the YouTube and Instagram series), skills, a career timeline (current role labelled,
  agentic AI work in its own box), education and certifications, an open-source carousel, an animated diagram of
  the assistant's pipeline, and a downloadable PDF resume. Open Graph tags give link previews an image.

**Tech stack:** FastAPI · LangGraph · FAISS · OpenAI / Gemini / Ollama · React + Vite + TypeScript + Tailwind · ReportLab · Docker on Railway

## Run locally

```bash
# backend (Python 3.11+)
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env            # add OPENAI_API_KEY (or GEMINI_API_KEY with LLM_PROVIDER=gemini)
cd .. && python backend/scripts/ingestion.py   # build the vector index from data/resume.md

# frontend, then serve everything from FastAPI on http://localhost:8000
cd frontend && npm install && npm run build && cd ../backend
uvicorn app.main:app --port 8000
```

**No API keys? Use Ollama:** install [Ollama](https://ollama.com), `ollama pull gemma3:4b`, then
`pip install -r backend/requirements-local.txt`, set `LLM_PROVIDER=ollama` in `backend/.env`, and rerun the
ingestion and uvicorn steps above.

Tests: `cd backend && pytest`. Edit `data/resume.md` to change the content; the PDF (`python backend/scripts/build_pdf.py`)
and the index are rebuilt from it.
