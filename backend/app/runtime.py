"""Shared application runtime state decoupled from FastAPI.

Allows both the FastAPI HTTP server and the zero-dependency stdio MCP server
to reuse the exact same SQLite database, hybrid index, and agent pipeline.
"""

from __future__ import annotations

import re
import uuid
from pathlib import Path

from app.config import SAMPLE_CORPUS_DIR, settings
from app.db import Database
from app.services.agent import AgenticRAGPipeline
from app.services.chunking import chunk_markdown
from app.services.evaluator import load_golden_dataset, run_evaluation
from app.services.retrieval import HybridRetriever


DOC_TAGS = {
    "kubernetes-autoscaling": ["kubernetes", "cloud", "autoscaling"],
    "distributed-rate-limiting": ["distributed-systems", "redis", "api-gateway"],
    "rag-evaluation-handbook": ["rag", "evals", "ai-engineering"],
    "postgresql-indexing-internals": ["postgres", "databases", "performance"],
    "oauth2-pkce-security": ["security", "oauth2", "auth"],
    "mcp-protocol-spec-notes": ["mcp", "agents", "protocol"],
}


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug[:60] or f"doc-{uuid.uuid4().hex[:6]}"


def extract_title(content: str, fallback: str) -> str:
    for line in content.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return fallback.replace("-", " ").title()


class AppState:
    def __init__(self) -> None:
        self.db = Database(settings.database_path)
        self.retriever = HybridRetriever(rrf_k=settings.rrf_k)
        self.pipeline = AgenticRAGPipeline(self.retriever, settings)

    def refresh_index(self) -> None:
        self.retriever.index_chunks(self.db.get_all_chunks())

    def seed_if_empty(self) -> None:
        if self.db.counts()["documents"] == 0 and SAMPLE_CORPUS_DIR.exists():
            for path in sorted(SAMPLE_CORPUS_DIR.glob("*.md")):
                doc_id = path.stem
                content = path.read_text(encoding="utf-8")
                title = extract_title(content, doc_id)
                chunks = chunk_markdown(
                    doc_id, content, settings.chunk_size, settings.chunk_overlap
                )
                self.db.upsert_document(
                    doc_id=doc_id,
                    title=title,
                    filename=path.name,
                    content=content,
                    tags=DOC_TAGS.get(doc_id, ["engineering"]),
                    chunks=chunks,
                )
        self.refresh_index()

        # Seed one demo trace and baseline eval run on first boot so dashboard is alive.
        if self.db.counts()["traces"] == 0 and self.db.counts()["chunks"] > 0:
            demo = self.pipeline.run(
                query="How does Reciprocal Rank Fusion combine BM25 and dense retrieval?",
                mode="hybrid",
                top_k=4,
            )
            self.db.save_trace(demo)

        if (
            self.db.counts()["eval_runs"] == 0
            and Path(settings.golden_dataset_path).exists()
        ):
            dataset = load_golden_dataset(settings.golden_dataset_path)
            baseline = run_evaluation(
                self.pipeline,
                dataset,
                name="baseline-hybrid-v1",
                mode="hybrid",
                top_k=4,
                enable_rerank=True,
                enable_self_correction=True,
            )
            self.db.save_eval_run(baseline)


state = AppState()
