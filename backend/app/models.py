"""Pydantic schemas for the TraceForge REST API."""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


RetrievalMode = Literal["bm25", "dense", "hybrid"]


class HealthResponse(BaseModel):
    status: str
    version: str
    provider: str
    documents: int
    chunks: int
    traces: int
    eval_runs: int


class DocumentCreateRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=160)
    filename: Optional[str] = Field(default=None, max_length=160)
    content: str = Field(..., min_length=20, max_length=200000)
    tags: List[str] = Field(default_factory=list)


class DocumentSummary(BaseModel):
    id: str
    title: str
    filename: str
    tags: List[str]
    char_count: int
    chunk_count: int
    created_at: str


class ChunkItem(BaseModel):
    id: str
    document_id: str
    document_title: str
    section: str
    chunk_index: int
    content: str
    token_estimate: int


class RetrievedChunk(BaseModel):
    chunk_id: str
    document_id: str
    document_title: str
    section: str
    content: str
    rank: int
    score: float
    bm25_score: float = 0.0
    dense_score: float = 0.0
    rrf_score: float = 0.0
    rerank_score: float = 0.0
    bm25_rank: Optional[int] = None
    dense_rank: Optional[int] = None


class CitationItem(BaseModel):
    label: str
    chunk_id: str
    document_title: str
    section: str
    snippet: str
    score: float


class SpanItem(BaseModel):
    span_id: str
    parent_span_id: Optional[str] = None
    name: str
    kind: Literal["agent", "retriever", "reranker", "llm", "guardrail", "tool"]
    start_ms: float
    duration_ms: float
    status: Literal["ok", "warn", "error"] = "ok"
    attributes: Dict[str, Any] = Field(default_factory=dict)


class QueryRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=1000)
    mode: RetrievalMode = "hybrid"
    top_k: int = Field(default=4, ge=1, le=12)
    enable_self_correction: bool = True
    enable_rerank: bool = True


class VerificationReport(BaseModel):
    faithfulness: float
    citation_coverage: float
    evidence_strength: float
    supported_claims: int
    total_claims: int
    abstained: bool
    retried: bool
    notes: List[str]


class QueryResponse(BaseModel):
    trace_id: str
    query: str
    mode: RetrievalMode
    provider: str
    answer: str
    citations: List[CitationItem]
    retrieved_chunks: List[RetrievedChunk]
    verification: VerificationReport
    subqueries: List[str]
    latency_ms: float
    token_estimate: int
    spans: List[SpanItem]
    created_at: str


class RetrievalCompareRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=1000)
    top_k: int = Field(default=5, ge=1, le=12)


class RetrievalCompareResponse(BaseModel):
    query: str
    top_k: int
    bm25: List[RetrievedChunk]
    dense: List[RetrievedChunk]
    hybrid: List[RetrievedChunk]
    overlap_bm25_dense: int
    unique_hybrid_promotions: int
    latencies_ms: Dict[str, float]


class TraceSummary(BaseModel):
    trace_id: str
    query: str
    mode: RetrievalMode
    provider: str
    latency_ms: float
    token_estimate: int
    faithfulness: float
    evidence_strength: float
    abstained: bool
    retried: bool
    span_count: int
    created_at: str


class TraceDetail(TraceSummary):
    answer: str
    citations: List[CitationItem]
    retrieved_chunks: List[RetrievedChunk]
    subqueries: List[str]
    spans: List[SpanItem]


class EvalRunRequest(BaseModel):
    name: str = Field(default="manual-eval", min_length=1, max_length=120)
    mode: RetrievalMode = "hybrid"
    top_k: int = Field(default=4, ge=1, le=10)
    enable_rerank: bool = True
    enable_self_correction: bool = True
    baseline_run_id: Optional[str] = None


class EvalCaseResult(BaseModel):
    case_id: str
    category: str
    question: str
    expected_sources: List[str]
    should_abstain: bool
    abstained: bool
    context_recall: float
    mrr: float
    faithfulness: float
    relevance: float
    citation_accuracy: float
    refusal_accuracy: float
    latency_ms: float
    passed: bool
    answer_preview: str
    retrieved_sources: List[str]


class EvalMetrics(BaseModel):
    context_recall: float
    mrr: float
    faithfulness: float
    relevance: float
    citation_accuracy: float
    refusal_accuracy: float
    pass_rate: float
    latency_p50_ms: float
    latency_p95_ms: float
    overall_score: float


class EvalDiff(BaseModel):
    baseline_run_id: str
    deltas: Dict[str, float]
    regressed: bool
    regression_reasons: List[str]


class EvalRunResponse(BaseModel):
    run_id: str
    name: str
    mode: RetrievalMode
    top_k: int
    enable_rerank: bool
    enable_self_correction: bool
    dataset_size: int
    metrics: EvalMetrics
    diff: Optional[EvalDiff] = None
    cases: List[EvalCaseResult]
    created_at: str


class EvalRunSummary(BaseModel):
    run_id: str
    name: str
    mode: RetrievalMode
    top_k: int
    dataset_size: int
    metrics: EvalMetrics
    created_at: str
