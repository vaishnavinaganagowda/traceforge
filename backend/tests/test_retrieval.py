"""Unit tests for BM25, dense, and hybrid RRF retrieval."""

from app.services.retrieval import HybridRetriever


SAMPLE_CHUNKS = [
    {
        "id": "k8s::c000",
        "document_id": "kubernetes-autoscaling",
        "document_title": "Kubernetes Autoscaling Internals",
        "section": "HPA",
        "content": "Horizontal Pod Autoscaler defaults to a 15 second sync period and 300s scaleDown stabilization window.",
    },
    {
        "id": "pg::c000",
        "document_id": "postgresql-indexing-internals",
        "document_title": "PostgreSQL Indexing Internals",
        "section": "GIN vs BRIN",
        "content": "GIN indexes accelerate JSONB and full-text tsvector queries while BRIN is compact for time-series tables.",
    },
    {
        "id": "sec::c000",
        "document_id": "oauth2-pkce-security",
        "document_title": "OAuth 2.0 and PKCE Security Guide",
        "section": "PKCE",
        "content": "Clients generate code_verifier and derive code_challenge using BASE64URL SHA256 for public SPA apps.",
    },
]


def test_hybrid_retriever_finds_exact_identifier():
    retriever = HybridRetriever()
    retriever.index_chunks(SAMPLE_CHUNKS)
    res = retriever.retrieve("code_verifier SHA256", mode="hybrid", top_k=2)
    assert len(res) == 2
    assert res[0]["document_id"] == "oauth2-pkce-security"
    assert res[0]["rank"] == 1
    assert res[0]["rrf_score"] > 0


def test_compare_returns_all_three_modes():
    retriever = HybridRetriever()
    retriever.index_chunks(SAMPLE_CHUNKS)
    comp = retriever.compare("JSONB index postgres", top_k=3)
    assert comp["bm25"][0]["document_id"] == "postgresql-indexing-internals"
    assert comp["dense"][0]["document_id"] == "postgresql-indexing-internals"
    assert comp["hybrid"][0]["document_id"] == "postgresql-indexing-internals"
    assert set(comp["latencies_ms"].keys()) == {"bm25", "dense", "hybrid"}


def test_empty_corpus_returns_empty_list():
    retriever = HybridRetriever()
    retriever.index_chunks([])
    assert retriever.retrieve("anything") == []
