"""Integration tests for FastAPI routes and agentic pipeline guardrails."""

from fastapi.testclient import TestClient

from app.main import app


def test_health_and_seeded_corpus():
    with TestClient(app) as client:
        health = client.get("/api/health")
        assert health.status_code == 200
        body = health.json()
        assert body["status"] == "ok"
        assert body["documents"] >= 6
        assert body["chunks"] >= 10

        docs = client.get("/api/documents")
        assert docs.status_code == 200
        assert len(docs.json()) >= 6


def test_query_returns_citations_and_trace_spans():
    with TestClient(app) as client:
        resp = client.post(
            "/api/query",
            json={
                "query": "How does Reciprocal Rank Fusion combine BM25 and dense vectors?",
                "mode": "hybrid",
                "top_k": 4,
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["verification"]["abstained"] is False
        assert data["verification"]["faithfulness"] >= 0.75
        assert len(data["citations"]) >= 1
        assert len(data["spans"]) >= 4
        assert data["spans"][0]["name"] == "traceforge.agent_run"

        trace_resp = client.get(f"/api/traces/{data['trace_id']}")
        assert trace_resp.status_code == 200
        assert trace_resp.json()["trace_id"] == data["trace_id"]


def test_unanswerable_query_triggers_refusal_guardrail():
    with TestClient(app) as client:
        resp = client.post(
            "/api/query",
            json={
                "query": "What is the boiling point of titanium in Kelvin on Mars?",
                "mode": "hybrid",
                "top_k": 4,
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["verification"]["abstained"] is True
        assert data["citations"] == []


def test_document_upload_and_delete_lifecycle():
    with TestClient(app) as client:
        create = client.post(
            "/api/documents",
            json={
                "title": "Consistent Hashing Notes",
                "content": (
                    "# Consistent Hashing\n\n"
                    "Consistent hashing maps nodes and keys onto a circular ring using virtual nodes "
                    "to minimize key redistribution when servers join or leave a cluster."
                ),
                "tags": ["distributed-systems"],
            },
        )
        assert create.status_code == 201
        doc_id = create.json()["id"]

        chunks = client.get(f"/api/documents/{doc_id}/chunks")
        assert chunks.status_code == 200
        assert len(chunks.json()) >= 1

        delete = client.delete(f"/api/documents/{doc_id}")
        assert delete.status_code == 200
        assert delete.json()["deleted"] is True
