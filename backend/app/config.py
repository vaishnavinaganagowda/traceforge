"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import List


BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BASE_DIR.parent
SAMPLE_CORPUS_DIR = Path(__file__).resolve().parent / "sample_corpus"


@dataclass(frozen=True)
class Settings:
    app_name: str = "TraceForge"
    app_version: str = "1.0.0"
    llm_provider: str = os.getenv("LLM_PROVIDER", "local").lower()
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    ollama_base_url: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    ollama_model: str = os.getenv("OLLAMA_MODEL", "llama3.2")
    database_path: str = os.getenv(
        "DATABASE_PATH", str(BASE_DIR / "data" / "traceforge.db")
    )
    golden_dataset_path: str = os.getenv(
        "GOLDEN_DATASET_PATH", str(PROJECT_ROOT / "evals" / "golden_dataset.json")
    )
    chunk_size: int = int(os.getenv("CHUNK_SIZE", "520"))
    chunk_overlap: int = int(os.getenv("CHUNK_OVERLAP", "90"))
    rrf_k: int = int(os.getenv("RRF_K", "60"))
    min_evidence_score: float = float(os.getenv("MIN_EVIDENCE_SCORE", "0.22"))
    cors_origins_raw: str = os.getenv(
       "CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000,https://frontend-psi-eight-72.vercel.app"

    @property
    def cors_origins(self) -> List[str]:
        return [o.strip() for o in self.cors_origins_raw.split(",") if o.strip()]

    @property
    def active_provider(self) -> str:
        """Return effective provider, falling back to local when keys are absent."""
        if self.llm_provider == "openai" and self.openai_api_key:
            return "openai"
        if self.llm_provider == "gemini" and self.gemini_api_key:
            return "gemini"
        if self.llm_provider == "ollama":
            return "ollama"
        return "local"


settings = Settings()
