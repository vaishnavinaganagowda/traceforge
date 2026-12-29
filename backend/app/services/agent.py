"""Self-corrective Agentic RAG pipeline with OpenTelemetry-style span tracing."""

from __future__ import annotations

import re
import time
import uuid
from typing import Any, Dict, List, Optional, Tuple

from app.config import Settings
from app.db import utc_now_iso
from app.services.chunking import estimate_tokens
from app.services.llm import synthesize_answer
from app.services.retrieval import HybridRetriever, tokenize


CITATION_RE = re.compile(r"\[S(\d+)\]")
CLAIM_SPLIT_RE = re.compile(r"\n+|(?<=[.!?])\s+")


def decompose_query(query: str) -> List[str]:
    """Split multi-part engineering questions into focused subqueries."""
    cleaned = query.strip()
    parts = re.split(r"\b(?:and how|and why|and what|vs\.?|versus|compared to)\b|;", cleaned, flags=re.I)
    subqueries = [p.strip(" ?.,") for p in parts if len(p.strip()) >= 8]
    if len(subqueries) >= 2:
        return [cleaned] + subqueries[:2]
    return [cleaned]


def evaluate_evidence_strength(query: str, chunks: List[Dict[str, Any]]) -> float:
    """Estimate whether retrieved chunks actually cover the query's concepts."""
    if not chunks:
        return 0.0
    q_terms = set(tokenize(query, remove_stopwords=True))
    if not q_terms:
        return 0.0

    best_chunk_score = max(float(c["score"]) for c in chunks)
    combined_text = " ".join(
        f"{c['document_title']} {c['section']} {c['content']}" for c in chunks[:3]
    )
    doc_terms = set(tokenize(combined_text, remove_stopwords=True))
    lexical_coverage = len(q_terms & doc_terms) / len(q_terms)
    top_chunk_terms = set(
        tokenize(f"{chunks[0]['document_title']} {chunks[0]['section']} {chunks[0]['content']}", True)
    )
    top_coverage = len(q_terms & top_chunk_terms) / len(q_terms)
    dense_peak = max(float(c.get("dense_score", 0.0)) for c in chunks[:3])
    bm25_peak = max(float(c.get("bm25_score", 0.0)) for c in chunks[:3])
    bm25_signal = min(1.0, bm25_peak / 4.5)
    # Require meaningful query-term overlap; otherwise out-of-domain queries
    # would pass purely due to RRF rank normalization (1/(k+1)).
    if lexical_coverage < 0.22 and top_coverage < 0.22 and dense_peak < 0.35:
        return round(min(0.16, 0.35 * lexical_coverage + 0.25 * dense_peak), 4)
    strength = (
        0.35 * lexical_coverage
        + 0.20 * top_coverage
        + 0.20 * bm25_signal
        + 0.15 * dense_peak
        + 0.10 * best_chunk_score
    )
    return round(min(1.0, strength), 4)


def verify_citations_and_faithfulness(
    answer: str, chunks: List[Dict[str, Any]]
) -> Tuple[float, float, int, int, List[str]]:
    """Measure sentence-level grounding and citation validity against retrieved chunks."""
    notes: List[str] = []
    if not chunks:
        return 1.0, 1.0, 0, 0, ["Abstained cleanly due to empty context."]

    chunk_term_sets = [
        set(tokenize(f"{c['document_title']} {c['section']} {c['content']}", True))
        for c in chunks
    ]
    all_chunk_terms = set().union(*chunk_term_sets)

    raw_lines = [line.strip() for line in answer.splitlines() if line.strip()]
    claims: List[str] = []
    for line in raw_lines:
        if line.lower().startswith("based on the indexed documentation"):
            continue
        stripped = re.sub(r"^[-*]\s*", "", line).strip()
        if len(stripped) >= 20:
            claims.append(stripped)

    if not claims:
        claims = [
            s.strip() for s in CLAIM_SPLIT_RE.split(answer) if len(s.strip()) >= 20
        ]

    if not claims:
        return 0.0, 0.0, 0, 0, ["No verifiable factual claims detected."]

    supported = 0
    cited_valid = 0
    for claim in claims:
        cited_idxs = [int(m) - 1 for m in CITATION_RE.findall(claim)]
        valid_idxs = [i for i in cited_idxs if 0 <= i < len(chunks)]
        claim_clean = CITATION_RE.sub("", claim)
        c_terms = set(tokenize(claim_clean, remove_stopwords=True))
        if not c_terms:
            continue

        if valid_idxs:
            support_pool = set().union(*(chunk_term_sets[i] for i in valid_idxs))
            cited_valid += 1
        else:
            support_pool = all_chunk_terms

        overlap = len(c_terms & support_pool) / len(c_terms)
        if overlap >= 0.45:
            supported += 1

    total = max(1, len(claims))
    faithfulness = round(min(1.0, supported / total), 4)
    citation_coverage = round(min(1.0, cited_valid / total), 4)
    if citation_coverage < 0.7:
        notes.append("Some claims lacked explicit [S#] source citations.")
    if faithfulness < 0.75:
        notes.append("Flagged low lexical grounding on one or more claims.")
    if not notes:
        notes.append("All claims verified against cited source chunks.")
    return faithfulness, citation_coverage, supported, total, notes


def _merge_subquery_results(
    batches: List[List[Dict[str, Any]]], top_k: int
) -> List[Dict[str, Any]]:
    by_id: Dict[str, Dict[str, Any]] = {}
    for batch in batches:
        for item in batch:
            cid = item["chunk_id"]
            if cid not in by_id or item["score"] > by_id[cid]["score"]:
                by_id[cid] = dict(item)
    merged = sorted(by_id.values(), key=lambda c: c["score"], reverse=True)[:top_k]
    for rank, item in enumerate(merged, start=1):
        item["rank"] = rank
    return merged


class AgenticRAGPipeline:
    """Executes decompose -> retrieve -> grade -> (retry) -> synthesize -> verify."""

    def __init__(self, retriever: HybridRetriever, cfg: Settings) -> None:
        self.retriever = retriever
        self.cfg = cfg

    def run(
        self,
        query: str,
        mode: str = "hybrid",
        top_k: int = 4,
        enable_self_correction: bool = True,
        enable_rerank: bool = True,
    ) -> Dict[str, Any]:
        trace_id = f"tr_{uuid.uuid4().hex[:12]}"
        pipeline_t0 = time.perf_counter()
        spans: List[Dict[str, Any]] = []
        root_span_id = f"sp_{uuid.uuid4().hex[:8]}"

        def add_span(
            name: str,
            kind: str,
            t_start: float,
            t_end: float,
            status: str = "ok",
            attributes: Optional[Dict[str, Any]] = None,
            parent_id: Optional[str] = root_span_id,
        ) -> str:
            sid = f"sp_{uuid.uuid4().hex[:8]}"
            spans.append(
                {
                    "span_id": sid,
                    "parent_span_id": parent_id,
                    "name": name,
                    "kind": kind,
                    "start_ms": round((t_start - pipeline_t0) * 1000.0, 2),
                    "duration_ms": round(max(0.05, (t_end - t_start) * 1000.0), 2),
                    "status": status,
                    "attributes": attributes or {},
                }
            )
            return sid

        # 1. Query decomposition
        t0 = time.perf_counter()
        subqueries = decompose_query(query)
        t1 = time.perf_counter()
        add_span(
            "query.decompose",
            "agent",
            t0,
            t1,
            attributes={"subquery_count": len(subqueries), "subqueries": subqueries},
        )

        # 2. Primary retrieval
        t0 = time.perf_counter()
        batches = [
            self.retriever.retrieve(
                sq, mode=mode, top_k=top_k, enable_rerank=enable_rerank
            )
            for sq in subqueries
        ]
        retrieved = _merge_subquery_results(batches, top_k=top_k)
        t1 = time.perf_counter()
        add_span(
            f"retrieval.{mode}",
            "retriever",
            t0,
            t1,
            attributes={
                "mode": mode,
                "top_k": top_k,
                "rerank": enable_rerank,
                "returned": len(retrieved),
                "top_score": retrieved[0]["score"] if retrieved else 0.0,
            },
        )

        # 3. Evidence grading guardrail
        t0 = time.perf_counter()
        evidence_strength = evaluate_evidence_strength(query, retrieved)
        t1 = time.perf_counter()
        grade_status = "ok" if evidence_strength >= self.cfg.min_evidence_score else "warn"
        add_span(
            "guardrail.evidence_grade",
            "guardrail",
            t0,
            t1,
            status=grade_status,
            attributes={
                "evidence_strength": evidence_strength,
                "threshold": self.cfg.min_evidence_score,
            },
        )

        # 4. Self-corrective retry when initial evidence is weak
        retried = False
        if (
            enable_self_correction
            and evidence_strength < max(self.cfg.min_evidence_score + 0.14, 0.28)
            and len(self.retriever.chunks) > 0
        ):
            retried = True
            t0 = time.perf_counter()
            expanded_k = min(len(self.retriever.chunks), top_k + 3)
            retry_chunks = self.retriever.retrieve(
                query, mode="hybrid", top_k=expanded_k, enable_rerank=True
            )
            retry_strength = evaluate_evidence_strength(query, retry_chunks)
            t1 = time.perf_counter()
            if retry_strength > evidence_strength:
                retrieved = retry_chunks[:top_k]
                evidence_strength = retry_strength
                retry_status = "ok"
            else:
                retry_status = "warn"
            add_span(
                "agent.self_correct_retry",
                "reranker",
                t0,
                t1,
                status=retry_status,
                attributes={
                    "strategy": "expand_hybrid_rerank",
                    "expanded_k": expanded_k,
                    "new_evidence_strength": retry_strength,
                },
            )

        # 5. Refusal decision if still below grounded evidence floor
        abstained = evidence_strength < self.cfg.min_evidence_score or not retrieved
        t0 = time.perf_counter()
        if abstained:
            answer = (
                "Insufficient evidence in the indexed corpus to answer this question "
                "reliably. TraceForge abstained to avoid hallucination."
            )
            provider_used = "guardrail"
            citations: List[Dict[str, Any]] = []
        else:
            answer, provider_used = synthesize_answer(query, retrieved, self.cfg)
            citations = [
                {
                    "label": f"S{i}",
                    "chunk_id": c["chunk_id"],
                    "document_title": c["document_title"],
                    "section": c["section"],
                    "snippet": c["content"][:220].replace("\n", " ").strip(),
                    "score": c["score"],
                }
                for i, c in enumerate(retrieved, start=1)
            ]
        t1 = time.perf_counter()
        add_span(
            "llm.synthesize" if not abstained else "guardrail.abstain",
            "llm" if not abstained else "guardrail",
            t0,
            t1,
            status="warn" if abstained else "ok",
            attributes={
                "provider": provider_used,
                "abstained": abstained,
                "answer_tokens": estimate_tokens(answer),
            },
        )

        # 6. Post-generation faithfulness and citation verification
        t0 = time.perf_counter()
        if abstained:
            faithfulness, citation_cov, supported, total, notes = (
                1.0,
                1.0,
                0,
                0,
                ["Clean abstention triggered by low evidence score."],
            )
        else:
            faithfulness, citation_cov, supported, total, notes = (
                verify_citations_and_faithfulness(answer, retrieved)
            )
        t1 = time.perf_counter()
        add_span(
            "guardrail.verify_citations",
            "guardrail",
            t0,
            t1,
            status="ok" if faithfulness >= 0.75 else "warn",
            attributes={
                "faithfulness": faithfulness,
                "citation_coverage": citation_cov,
                "supported_claims": supported,
                "total_claims": total,
            },
        )

        pipeline_t1 = time.perf_counter()
        total_ms = round(max(0.2, (pipeline_t1 - pipeline_t0) * 1000.0), 2)
        context_tokens = sum(estimate_tokens(c["content"]) for c in retrieved)
        token_estimate = estimate_tokens(query) + context_tokens + estimate_tokens(answer)

        # Insert root span first so waterfall reads top-down cleanly.
        root_span = {
            "span_id": root_span_id,
            "parent_span_id": None,
            "name": "traceforge.agent_run",
            "kind": "agent",
            "start_ms": 0.0,
            "duration_ms": total_ms,
            "status": "warn" if (abstained or faithfulness < 0.75) else "ok",
            "attributes": {
                "mode": mode,
                "provider": provider_used,
                "token_estimate": token_estimate,
                "retried": retried,
            },
        }
        spans.insert(0, root_span)

        return {
            "trace_id": trace_id,
            "query": query,
            "mode": mode,
            "provider": provider_used,
            "answer": answer,
            "citations": citations,
            "retrieved_chunks": retrieved,
            "verification": {
                "faithfulness": faithfulness,
                "citation_coverage": citation_cov,
                "evidence_strength": evidence_strength,
                "supported_claims": supported,
                "total_claims": total,
                "abstained": abstained,
                "retried": retried,
                "notes": notes,
            },
            "subqueries": subqueries,
            "latency_ms": total_ms,
            "token_estimate": token_estimate,
            "spans": spans,
            "created_at": utc_now_iso(),
        }
