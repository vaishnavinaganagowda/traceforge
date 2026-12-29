"""TraceForge FastAPI application entry point."""

from __future__ import annotations

import json
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator, List, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from app.config import settings
from app.models import (
    ChunkItem,
    DocumentCreateRequest,
    DocumentSummary,
    EvalRunRequest,
    EvalRunResponse,
    EvalRunSummary,
    HealthResponse,
    QueryRequest,
    QueryResponse,
    RetrievalCompareRequest,
    RetrievalCompareResponse,
    TraceDetail,
    TraceSummary,
)
from app.runtime import slugify, state
from app.services.chunking import chunk_markdown
from app.services.evaluator import load_golden_dataset, run_evaluation


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    state.seed_if_empty()
    yield


app = FastAPI(
    title="TraceForge API",
    version=settings.app_version,
    description=(
        "Agentic RAG, Hybrid Retrieval, OpenTelemetry-style Trace Observability, "
        "MCP Server, and Automated Evaluation Studio."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health", response_model=HealthResponse, tags=["system"])
def health() -> HealthResponse:
    c = state.db.counts()
    return HealthResponse(
        status="ok",
        version=settings.app_version,
        provider=settings.active_provider,
        documents=c["documents"],
        chunks=c["chunks"],
        traces=c["traces"],
        eval_runs=c["eval_runs"],
    )


@app.get("/api/documents", response_model=List[DocumentSummary], tags=["corpus"])
def list_documents() -> List[DocumentSummary]:
    return [DocumentSummary(**doc) for doc in state.db.list_documents()]


@app.post("/api/documents", response_model=DocumentSummary, status_code=201, tags=["corpus"])
def create_document(payload: DocumentCreateRequest) -> DocumentSummary:
    doc_id = slugify(payload.title)
    existing_ids = {d["id"] for d in state.db.list_documents()}
    if doc_id in existing_ids:
        doc_id = f"{doc_id}-{uuid.uuid4().hex[:4]}"
    filename = payload.filename or f"{doc_id}.md"
    chunks = chunk_markdown(
        doc_id, payload.content, settings.chunk_size, settings.chunk_overlap
    )
    saved = state.db.upsert_document(
        doc_id=doc_id,
        title=payload.title.strip(),
        filename=filename,
        content=payload.content,
        tags=[t.strip().lower() for t in payload.tags if t.strip()][:6],
        chunks=chunks,
    )
    state.refresh_index()
    return DocumentSummary(**saved)


@app.get("/api/documents/{doc_id}/chunks", response_model=List[ChunkItem], tags=["corpus"])
def get_document_chunks(doc_id: str) -> List[ChunkItem]:
    chunks = state.db.get_document_chunks(doc_id)
    if not chunks:
        raise HTTPException(status_code=404, detail=f"Document '{doc_id}' not found.")
    return [ChunkItem(**c) for c in chunks]


@app.delete("/api/documents/{doc_id}", tags=["corpus"])
def delete_document(doc_id: str) -> dict:
    deleted = state.db.delete_document(doc_id)
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Document '{doc_id}' not found.")
    state.refresh_index()
    return {"deleted": True, "id": doc_id}


@app.post("/api/query", response_model=QueryResponse, tags=["agent"])
def run_query(payload: QueryRequest) -> QueryResponse:
    result = state.pipeline.run(
        query=payload.query,
        mode=payload.mode,
        top_k=payload.top_k,
        enable_self_correction=payload.enable_self_correction,
        enable_rerank=payload.enable_rerank,
    )
    state.db.save_trace(result)
    return QueryResponse(**result)


@app.post("/api/query/stream", tags=["agent"])
def stream_query(payload: QueryRequest) -> StreamingResponse:
    """Emit pipeline spans followed by the final answer over Server-Sent Events."""

    def event_stream() -> AsyncIterator[str]:
        result = state.pipeline.run(
            query=payload.query,
            mode=payload.mode,
            top_k=payload.top_k,
            enable_self_correction=payload.enable_self_correction,
            enable_rerank=payload.enable_rerank,
        )
        state.db.save_trace(result)
        for span in result["spans"]:
            yield f"event: span\ndata: {json.dumps(span)}\n\n"
        yield f"event: result\ndata: {json.dumps(result)}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@app.post("/api/retrieve/compare", response_model=RetrievalCompareResponse, tags=["retrieval"])
def compare_retrieval(payload: RetrievalCompareRequest) -> RetrievalCompareResponse:
    result = state.retriever.compare(payload.query, top_k=payload.top_k)
    return RetrievalCompareResponse(
        query=result["query"],
        top_k=result["top_k"],
        bm25=result["bm25"],
        dense=result["dense"],
        hybrid=result["hybrid"],
        overlap_bm25_dense=result["overlap_bm25_dense"],
        unique_hybrid_promotions=result["unique_hybrid_promotions"],
        latencies_ms=result["latencies_ms"],
    )


@app.get("/api/traces", response_model=List[TraceSummary], tags=["observability"])
def list_traces(limit: int = Query(default=40, ge=1, le=200)) -> List[TraceSummary]:
    return [TraceSummary(**t) for t in state.db.list_traces(limit=limit)]


@app.get("/api/traces/{trace_id}", response_model=TraceDetail, tags=["observability"])
def get_trace(trace_id: str) -> TraceDetail:
    trace = state.db.get_trace(trace_id)
    if trace is None:
        raise HTTPException(status_code=404, detail=f"Trace '{trace_id}' not found.")
    return TraceDetail(**trace)


@app.get("/api/evals/dataset", tags=["evals"])
def get_golden_dataset() -> dict:
    if not Path(settings.golden_dataset_path).exists():
        return {"count": 0, "cases": []}
    cases = load_golden_dataset(settings.golden_dataset_path)
    return {"count": len(cases), "cases": cases}


@app.get("/api/evals/runs", response_model=List[EvalRunSummary], tags=["evals"])
def list_eval_runs(limit: int = Query(default=30, ge=1, le=100)) -> List[EvalRunSummary]:
    return [EvalRunSummary(**r) for r in state.db.list_eval_runs(limit=limit)]


@app.get("/api/evals/runs/{run_id}", response_model=EvalRunResponse, tags=["evals"])
def get_eval_run(run_id: str) -> EvalRunResponse:
    run = state.db.get_eval_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail=f"Eval run '{run_id}' not found.")
    return EvalRunResponse(**run)


@app.post("/api/evals/run", response_model=EvalRunResponse, tags=["evals"])
def trigger_eval_run(payload: EvalRunRequest) -> EvalRunResponse:
    if not Path(settings.golden_dataset_path).exists():
        raise HTTPException(status_code=404, detail="Golden dataset file not found.")
    dataset = load_golden_dataset(settings.golden_dataset_path)
    baseline: Optional[dict] = None
    if payload.baseline_run_id:
        baseline = state.db.get_eval_run(payload.baseline_run_id)
        if baseline is None:
            raise HTTPException(
                status_code=404,
                detail=f"Baseline run '{payload.baseline_run_id}' not found.",
            )
    else:
        existing = state.db.list_eval_runs(limit=1)
        if existing:
            baseline = state.db.get_eval_run(existing[0]["run_id"])

    run = run_evaluation(
        pipeline=state.pipeline,
        dataset=dataset,
        name=payload.name,
        mode=payload.mode,
        top_k=payload.top_k,
        enable_rerank=payload.enable_rerank,
        enable_self_correction=payload.enable_self_correction,
        baseline_run=baseline,
    )
    state.db.save_eval_run(run)
    return EvalRunResponse(**run)
