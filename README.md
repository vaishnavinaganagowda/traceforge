<div align="center">

# TraceForge

**Open-source Agentic RAG, Hybrid Retrieval Lab, Trace Observability & Automated Eval Studio**

[![CI](https://github.com/vaishnavinaganagowda/trace-forge/actions/workflows/ci.yml/badge.svg)](https://github.com/vaishnavinaganagowda/trace-forge/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/Python-3.9%2B_%7C_3.12-3776AB?logo=python&logoColor=white)](backend/pyproject.toml)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)](backend/app/main.py)
[![Next.js](https://img.shields.io/badge/Next.js-15-000000?logo=next.js&logoColor=white)](frontend/package.json)
[![MCP](https://img.shields.io/badge/MCP-JSON--RPC_2.0-10B981)](backend/app/mcp_server.py)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

*Built for engineers who treat AI pipelines like production systems &mdash; not prompt wrappers.*

</div>

---

## Why TraceForge Stands Out

Most student AI projects stop at "Chat with PDF." **TraceForge** solves the three problems hiring managers actually care about in production AI engineering:

1. **Retrieval Quality** &mdash; Compares **Okapi BM25**, **dense 384-d semantic vectors**, and **Reciprocal Rank Fusion (RRF) + cross-signal reranking** side-by-side in real time.
2. **Trust & Observability** &mdash; Executes a **self-corrective agent loop** (`decompose → retrieve → grade → retry → synthesize → verify`), refuses out-of-domain questions cleanly instead of hallucinating, and records **OpenTelemetry-style execution spans** rendered as an interactive waterfall.
3. **CI-Gated Evaluations & Interoperability** &mdash; Runs a **12-case golden dataset** measuring Recall@4, MRR, Faithfulness, Answer Relevance, Citation Accuracy, Refusal Accuracy, and P95 latency with **run-to-run regression diffing**, plus ships a **spec-compliant stdio MCP server** so Cursor, Claude Desktop, or Antigravity can query TraceForge directly.

> **Zero-API-key quickstart:** Runs 100% locally out of the box with a deterministic grounded synthesizer and 6 seeded engineering docs (Kubernetes, Distributed Rate Limiting, RAG Evals, PostgreSQL Internals, OAuth 2.0 + PKCE, and MCP). Plug in `OPENAI_API_KEY`, `GEMINI_API_KEY`, or local `Ollama` anytime via `.env`.

---

## Architecture

```mermaid
flowchart LR
    UI["Next.js 15 Studio<br/>Playground · Retrieval Lab · Traces · Evals · Corpus"]
    MCP["External AI Hosts<br/>Cursor · Claude · Antigravity"]
    API["FastAPI Backend<br/>REST + SSE Streaming"]
    SRV["Stdio MCP Server<br/>JSON-RPC 2.0"]

    subgraph Engine["TraceForge Core Engine"]
        CH["Markdown-Aware<br/>Semantic Chunker"]
        RET["Hybrid Retriever<br/>BM25 + Dense + RRF (k=60)"]
        AG["Self-Corrective Agent<br/>Decompose · Grade · Retry · Refusal"]
        VER["Citation & Faithfulness<br/>Verifier"]
        EV["Golden Eval Harness<br/>Regression Gate"]
    end

    DB[("SQLite<br/>Docs · Chunks · Traces · Eval Runs")]
    LLM["LLM Provider<br/>Local | OpenAI | Gemini | Ollama"]

    UI -->|HTTP / SSE| API
    MCP -->|stdio JSON-RPC| SRV
    API --> CH & RET & AG & EV
    SRV --> RET & AG
    AG --> RET --> LLM --> VER
    CH & AG & EV --> DB
```

---

## Real Benchmark Results

Measured directly with `python3 evals/run_eval.py --mode all --min-overall 0.70` against the 12-case golden dataset (`evals/golden_dataset.json`, including 2 unanswerable refusal tests):

| Mode | Overall | Recall@4 | MRR | Faithfulness | Relevance | Citation Acc | Refusal Acc | Pass Rate | P95 Latency |
|------|---------|----------|-----|--------------|-----------|--------------|-------------|-----------|-------------|
| `bm25` | **0.963** | 1.000 | 1.000 | 1.000 | 0.766 | 1.000 | 1.000 | 100% | 5.42 ms |
| `dense` | **0.962** | 1.000 | 1.000 | 1.000 | 0.761 | 1.000 | 1.000 | 100% | 5.39 ms |
| `hybrid` | **0.966** | 1.000 | 1.000 | 1.000 | **0.786** | 1.000 | 1.000 | 100% | 5.44 ms |

`hybrid` (BM25 + dense RRF + cross-signal reranker) achieved the highest overall score (**0.966**) and relevance (**0.786**, +2.0% over BM25 and +2.5% over dense) while holding **100% refusal accuracy** and **5.44 ms P95 latency**.

---

## Quickstart

### Option 1: Docker Compose (Recommended)
```bash
cp .env.example .env
docker compose up --build
```
- **Dashboard:** http://localhost:3000
- **API Docs (Swagger):** http://localhost:8000/docs

### Option 2: Local Dev
```bash
# Terminal 1 — Backend
make install-backend
make dev-backend

# Terminal 2 — Frontend
make install-frontend
make dev-frontend
```

### Run the Eval Regression Gate (Zero Dependencies!)
```bash
python3 evals/run_eval.py --mode all --min-overall 0.85
```

### Run Backend Tests
```bash
make test
```

---

## Connect as an MCP Server

TraceForge ships a stdio JSON-RPC 2.0 MCP server (`backend/app/mcp_server.py`) exposing 4 tools: `list_documents`, `search_docs`, `ask_verified`, and `compare_retrieval`.

```json
{
  "mcpServers": {
    "traceforge": {
      "command": "python3",
      "args": ["-m", "app.mcp_server"],
      "cwd": "/absolute/path/to/traceforge/backend"
    }
  }
}
```

---

## Core API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/health` | Service status, active LLM provider, and index counts |
| `GET / POST / DELETE` | `/api/documents` | Ingest Markdown docs (auto-chunk & re-index) or delete |
| `GET` | `/api/documents/{id}/chunks` | Inspect section-tagged overlapping chunks |
| `POST` | `/api/query` | Run self-corrective agentic RAG with citations & trace spans |
| `POST` | `/api/query/stream` | Stream execution spans and final result over SSE |
| `POST` | `/api/retrieve/compare` | Side-by-side BM25 vs Dense vs Hybrid RRF ranking diagnostics |
| `GET` | `/api/traces` & `/api/traces/{id}` | Browse persisted traces and span waterfall payloads |
| `GET / POST` | `/api/evals/runs` & `/api/evals/run` | Execute golden suite & diff against baseline run |

---

## Project Structure

```text
traceforge/
├── .github/workflows/ci.yml        # Ruff + pytest + eval gate + Next.js build
├── backend/
│   ├── app/
│   │   ├── main.py                 # FastAPI routes, lifespan seeding, SSE stream
│   │   ├── db.py                   # SQLite persistence layer
│   │   ├── mcp_server.py           # Spec-compliant stdio MCP server
│   │   ├── sample_corpus/          # 6 seeded engineering docs
│   │   └── services/
│   │       ├── chunking.py         # Markdown-aware overlapping chunker
│   │       ├── retrieval.py        # Okapi BM25 + 384-d dense + RRF + reranker
│   │       ├── llm.py              # Local grounded synthesizer + OpenAI/Gemini/Ollama
│   │       ├── agent.py            # Self-corrective pipeline & span tracing
│   │       └── evaluator.py        # Golden eval metrics & regression diffing
│   ├── tests/                      # Unit & API integration tests
│   └── Dockerfile
├── evals/
│   ├── golden_dataset.json         # 12 curated cases (10 QA + 2 refusal checks)
│   └── run_eval.py                 # CI-ready benchmark CLI
├── frontend/
│   ├── src/app/                    # Next.js 15 App Router shell
│   ├── src/components/             # Playground, Retrieval Lab, Traces, Evals, Corpus
│   └── Dockerfile
├── docker-compose.yml
├── Makefile
└── README.md
```

---

## Resume Bullet Ideas

Paste and adapt these for your resume once you push this repo and add your own docs/eval cases:

- **TraceForge — Agentic RAG & Evaluation Studio** *(Python, FastAPI, Next.js 15, TypeScript, SQLite, Docker, GitHub Actions)*
  - Engineered a hybrid retrieval engine combining Okapi BM25, 384-d dense embeddings, and Reciprocal Rank Fusion (`k=60`) with cross-signal reranking, improving answer relevance by +2.5% over dense-only retrieval at **5.4 ms P95 latency**.
  - Implemented a self-corrective agentic pipeline with query decomposition, evidence grading, automatic refusal guardrails (**100% refusal accuracy** on out-of-domain tests), sentence-level citation verification, and OpenTelemetry-style span waterfall tracing.
  - Built a CI-gated evaluation harness (Recall@4, MRR, Faithfulness, Citation Accuracy, regression diffing) achieving **0.966 overall score / 100% pass rate**, plus a stdio JSON-RPC 2.0 **MCP server** for IDE agent integration.

---

## Roadmap Ideas (Great Follow-Up PRs)

- Swap the pure-Python vector index for **PostgreSQL + pgvector** via an adapter interface
- Add PDF upload parsing (`pypdf`) and incremental chunk hashing
- Export spans to **OpenTelemetry Collector / Jaeger** over OTLP/HTTP
- Deploy frontend to Vercel and backend to Render / Fly.io and link live demo badge above

---

## License

MIT &copy; 2026
