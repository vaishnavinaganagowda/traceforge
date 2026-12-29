"""SQLite storage layer for documents, chunks, traces, spans, and eval runs."""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class Database:
    """Thread-safe lightweight SQLite wrapper with JSON columns."""

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        self._lock = threading.Lock()
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self.init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def init_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS documents (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    content TEXT NOT NULL,
                    tags_json TEXT NOT NULL,
                    char_count INTEGER NOT NULL,
                    chunk_count INTEGER NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS chunks (
                    id TEXT PRIMARY KEY,
                    document_id TEXT NOT NULL,
                    document_title TEXT NOT NULL,
                    section TEXT NOT NULL,
                    chunk_index INTEGER NOT NULL,
                    content TEXT NOT NULL,
                    token_estimate INTEGER NOT NULL,
                    FOREIGN KEY (document_id) REFERENCES documents (id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS traces (
                    trace_id TEXT PRIMARY KEY,
                    query TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    answer TEXT NOT NULL,
                    citations_json TEXT NOT NULL,
                    retrieved_json TEXT NOT NULL,
                    subqueries_json TEXT NOT NULL,
                    spans_json TEXT NOT NULL,
                    faithfulness REAL NOT NULL,
                    evidence_strength REAL NOT NULL,
                    abstained INTEGER NOT NULL,
                    retried INTEGER NOT NULL,
                    latency_ms REAL NOT NULL,
                    token_estimate INTEGER NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS eval_runs (
                    run_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    top_k INTEGER NOT NULL,
                    enable_rerank INTEGER NOT NULL,
                    enable_self_correction INTEGER NOT NULL,
                    dataset_size INTEGER NOT NULL,
                    metrics_json TEXT NOT NULL,
                    cases_json TEXT NOT NULL,
                    diff_json TEXT,
                    created_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_chunks_document ON chunks (document_id);
                CREATE INDEX IF NOT EXISTS idx_traces_created ON traces (created_at DESC);
                CREATE INDEX IF NOT EXISTS idx_eval_runs_created ON eval_runs (created_at DESC);
                """
            )

    def upsert_document(
        self,
        doc_id: str,
        title: str,
        filename: str,
        content: str,
        tags: List[str],
        chunks: List[Dict[str, Any]],
        created_at: Optional[str] = None,
    ) -> Dict[str, Any]:
        ts = created_at or utc_now_iso()
        with self._lock, self._connect() as conn:
            conn.execute("DELETE FROM chunks WHERE document_id = ?", (doc_id,))
            conn.execute(
                """
                INSERT OR REPLACE INTO documents
                (id, title, filename, content, tags_json, char_count, chunk_count, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    doc_id,
                    title,
                    filename,
                    content,
                    json.dumps(tags),
                    len(content),
                    len(chunks),
                    ts,
                ),
            )
            conn.executemany(
                """
                INSERT INTO chunks
                (id, document_id, document_title, section, chunk_index, content, token_estimate)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        c["id"],
                        doc_id,
                        title,
                        c["section"],
                        c["chunk_index"],
                        c["content"],
                        c["token_estimate"],
                    )
                    for c in chunks
                ],
            )
        return {
            "id": doc_id,
            "title": title,
            "filename": filename,
            "tags": tags,
            "char_count": len(content),
            "chunk_count": len(chunks),
            "created_at": ts,
        }

    def list_documents(self) -> List[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT id, title, filename, tags_json, char_count, chunk_count, created_at "
                "FROM documents ORDER BY created_at DESC"
            ).fetchall()
        return [
            {
                "id": r["id"],
                "title": r["title"],
                "filename": r["filename"],
                "tags": json.loads(r["tags_json"]),
                "char_count": r["char_count"],
                "chunk_count": r["chunk_count"],
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    def delete_document(self, doc_id: str) -> bool:
        with self._lock, self._connect() as conn:
            cur = conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
            return cur.rowcount > 0

    def get_all_chunks(self) -> List[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT id, document_id, document_title, section, chunk_index, content, token_estimate "
                "FROM chunks ORDER BY document_id, chunk_index"
            ).fetchall()
        return [dict(r) for r in rows]

    def get_document_chunks(self, doc_id: str) -> List[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT id, document_id, document_title, section, chunk_index, content, token_estimate "
                "FROM chunks WHERE document_id = ? ORDER BY chunk_index",
                (doc_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def save_trace(self, trace: Dict[str, Any]) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO traces
                (trace_id, query, mode, provider, answer, citations_json, retrieved_json,
                 subqueries_json, spans_json, faithfulness, evidence_strength,
                 abstained, retried, latency_ms, token_estimate, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    trace["trace_id"],
                    trace["query"],
                    trace["mode"],
                    trace["provider"],
                    trace["answer"],
                    json.dumps(trace["citations"]),
                    json.dumps(trace["retrieved_chunks"]),
                    json.dumps(trace["subqueries"]),
                    json.dumps(trace["spans"]),
                    trace["verification"]["faithfulness"],
                    trace["verification"]["evidence_strength"],
                    1 if trace["verification"]["abstained"] else 0,
                    1 if trace["verification"]["retried"] else 0,
                    trace["latency_ms"],
                    trace["token_estimate"],
                    trace["created_at"],
                ),
            )

    def list_traces(self, limit: int = 40) -> List[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                """
                SELECT trace_id, query, mode, provider, latency_ms, token_estimate,
                       faithfulness, evidence_strength, abstained, retried, spans_json, created_at
                FROM traces ORDER BY created_at DESC LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [
            {
                "trace_id": r["trace_id"],
                "query": r["query"],
                "mode": r["mode"],
                "provider": r["provider"],
                "latency_ms": r["latency_ms"],
                "token_estimate": r["token_estimate"],
                "faithfulness": r["faithfulness"],
                "evidence_strength": r["evidence_strength"],
                "abstained": bool(r["abstained"]),
                "retried": bool(r["retried"]),
                "span_count": len(json.loads(r["spans_json"])),
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    def get_trace(self, trace_id: str) -> Optional[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            r = conn.execute(
                "SELECT * FROM traces WHERE trace_id = ?", (trace_id,)
            ).fetchone()
        if r is None:
            return None
        spans = json.loads(r["spans_json"])
        return {
            "trace_id": r["trace_id"],
            "query": r["query"],
            "mode": r["mode"],
            "provider": r["provider"],
            "answer": r["answer"],
            "citations": json.loads(r["citations_json"]),
            "retrieved_chunks": json.loads(r["retrieved_json"]),
            "subqueries": json.loads(r["subqueries_json"]),
            "spans": spans,
            "span_count": len(spans),
            "faithfulness": r["faithfulness"],
            "evidence_strength": r["evidence_strength"],
            "abstained": bool(r["abstained"]),
            "retried": bool(r["retried"]),
            "latency_ms": r["latency_ms"],
            "token_estimate": r["token_estimate"],
            "created_at": r["created_at"],
        }

    def save_eval_run(self, run: Dict[str, Any]) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO eval_runs
                (run_id, name, mode, top_k, enable_rerank, enable_self_correction,
                 dataset_size, metrics_json, cases_json, diff_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run["run_id"],
                    run["name"],
                    run["mode"],
                    run["top_k"],
                    1 if run["enable_rerank"] else 0,
                    1 if run["enable_self_correction"] else 0,
                    run["dataset_size"],
                    json.dumps(run["metrics"]),
                    json.dumps(run["cases"]),
                    json.dumps(run["diff"]) if run.get("diff") else None,
                    run["created_at"],
                ),
            )

    def list_eval_runs(self, limit: int = 30) -> List[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                """
                SELECT run_id, name, mode, top_k, dataset_size, metrics_json, created_at
                FROM eval_runs ORDER BY created_at DESC LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [
            {
                "run_id": r["run_id"],
                "name": r["name"],
                "mode": r["mode"],
                "top_k": r["top_k"],
                "dataset_size": r["dataset_size"],
                "metrics": json.loads(r["metrics_json"]),
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    def get_eval_run(self, run_id: str) -> Optional[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            r = conn.execute(
                "SELECT * FROM eval_runs WHERE run_id = ?", (run_id,)
            ).fetchone()
        if r is None:
            return None
        return {
            "run_id": r["run_id"],
            "name": r["name"],
            "mode": r["mode"],
            "top_k": r["top_k"],
            "enable_rerank": bool(r["enable_rerank"]),
            "enable_self_correction": bool(r["enable_self_correction"]),
            "dataset_size": r["dataset_size"],
            "metrics": json.loads(r["metrics_json"]),
            "cases": json.loads(r["cases_json"]),
            "diff": json.loads(r["diff_json"]) if r["diff_json"] else None,
            "created_at": r["created_at"],
        }

    def counts(self) -> Dict[str, int]:
        with self._lock, self._connect() as conn:
            return {
                "documents": conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0],
                "chunks": conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0],
                "traces": conn.execute("SELECT COUNT(*) FROM traces").fetchone()[0],
                "eval_runs": conn.execute("SELECT COUNT(*) FROM eval_runs").fetchone()[0],
            }
