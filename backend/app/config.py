"""Application settings, loaded from environment / backend/.env."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(REPO_ROOT / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Providers
    llm_provider: str = "openai"  # openai | gemini | ollama
    # defaults to llm_provider; also "local" (sentence-transformers) or "stub" (offline hashing)
    embedding_provider: str = ""
    openai_api_key: str = ""
    gemini_api_key: str = ""

    openai_chat_model: str = "gpt-4o-mini"
    openai_embedding_model: str = "text-embedding-3-small"
    openai_transcribe_model: str = "gpt-4o-mini-transcribe"
    openai_tts_model: str = "gpt-4o-mini-tts"
    openai_tts_voice: str = "alloy"

    gemini_chat_model: str = "gemini-2.5-flash"
    gemini_embedding_model: str = "gemini-embedding-001"
    gemini_tts_model: str = "gemini-2.5-flash-preview-tts"
    gemini_tts_voice: str = "Kore"

    # Local (no API keys)
    ollama_base_url: str = "http://localhost:11434"
    ollama_chat_model: str = "gemma3:4b"
    ollama_embedding_model: str = ""  # empty = auto-detect an installed embedding model, else sentence-transformers
    local_embedding_model: str = "BAAI/bge-base-en-v1.5"

    # RAG
    data_dir: Path = REPO_ROOT / "data"
    top_k: int = 5
    similarity_threshold: float = 0.30
    # The offline hashing embedder produces much lower cosine scores than real embeddings.
    stub_similarity_threshold: float = 0.05
    # Local sentence-transformers (BGE) scores are compressed into a higher band than OpenAI's.
    local_similarity_threshold: float = 0.40
    local_claim_min_similarity: float = 0.45
    chunk_max_tokens: int = 450
    chunk_overlap_bullets: int = 1

    # Grounding
    grounding_claim_min_similarity: float = 0.25
    grounding_min_supported_ratio: float = 0.5

    # Chat
    history_turns: int = 10  # 20 messages (user + bot) of context per chat (v28.7)
    agent_max_steps: int = 3  # ReAct tool calls per question
    max_input_chars: int = 1000

    # Conversation log (v28.10): a txt file on the server's disk; the download API is off unless LOG_API_TOKEN is set
    convo_log_path: Path = BACKEND_DIR / "logs" / "conversations.txt"
    convo_log_max_bytes: int = 5_000_000
    log_api_token: str = ""

    # Server
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    rate_limit: str = "20/minute"
    port: int = 8000
    log_level: str = "INFO"

    @property
    def resume_md(self) -> Path:
        return self.data_dir / "resume.md"

    @property
    def resume_pdf(self) -> Path:
        return self.data_dir / "resume.pdf"

    @property
    def vectorstore_dir(self) -> Path:
        return self.data_dir / "vectorstore"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def effective_embedding_provider(self) -> str:
        return (self.embedding_provider or self.llm_provider).lower()


@lru_cache
def get_settings() -> Settings:
    return Settings()
