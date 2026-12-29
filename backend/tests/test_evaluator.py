"""Unit tests for the automated RAG evaluation engine and MCP protocol handler."""

from pathlib import Path

from app.config import SAMPLE_CORPUS_DIR, settings
from app.mcp_server import handle_message
from app.services.agent import AgenticRAGPipeline
from app.services.chunking import chunk_markdown
from app.services.evaluator import compute_diff, load_golden_dataset, run_evaluation
from app.services.retrieval import HybridRetriever


def _make_pipeline() -> AgenticRAGPipeline:
    chunks = []
    for path in sorted(SAMPLE_CORPUS_DIR.glob("*.md")):
        doc_id = path.stem
        content = path.read_text(encoding="utf-8")
        title = next(
            (line[2:].strip() for line in content.splitlines() if line.startswith("# ")),
            doc_id,
        )
        for c in chunk_markdown(doc_id, content, settings.chunk_size, settings.chunk_overlap):
            c["document_id"] = doc_id
            c["document_title"] = title
            chunks.append(c)
    retriever = HybridRetriever()
    retriever.index_chunks(chunks)
    return AgenticRAGPipeline(retriever, settings)


def test_golden_eval_passes_quality_bar():
    dataset_path = Path(__file__).resolve().parents[2] / "evals" / "golden_dataset.json"
    dataset = load_golden_dataset(str(dataset_path))
    pipeline = _make_pipeline()
    run = run_evaluation(pipeline, dataset, name="pytest-hybrid", mode="hybrid", top_k=4)
    assert run["dataset_size"] == len(dataset)
    assert run["metrics"]["context_recall"] >= 0.85
    assert run["metrics"]["faithfulness"] >= 0.80
    assert run["metrics"]["refusal_accuracy"] >= 0.80
    assert run["metrics"]["overall_score"] >= 0.75


def test_compute_diff_detects_regression():
    baseline = {
        "context_recall": 0.95,
        "mrr": 0.90,
        "faithfulness": 0.92,
        "relevance": 0.85,
        "citation_accuracy": 0.95,
        "refusal_accuracy": 1.0,
        "overall_score": 0.92,
    }
    degraded = dict(baseline, context_recall=0.75, overall_score=0.80)
    diff = compute_diff(degraded, "ev_base", baseline, tolerance=0.03)
    assert diff["regressed"] is True
    assert any("context_recall" in r for r in diff["regression_reasons"])


def test_mcp_initialize_and_tools_list():
    init = handle_message({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert init["result"]["serverInfo"]["name"] == "traceforge-mcp"
    listing = handle_message({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    names = {t["name"] for t in listing["result"]["tools"]}
    assert {"list_documents", "search_docs", "ask_verified", "compare_retrieval"} <= names
