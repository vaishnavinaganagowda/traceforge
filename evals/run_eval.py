#!/usr/bin/env python3
"""CLI evaluation harness for TraceForge CI regression gates.

Usage:
    python3 evals/run_eval.py --mode all --min-overall 0.70
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List

ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import SAMPLE_CORPUS_DIR, settings  # noqa: E402
from app.services.agent import AgenticRAGPipeline  # noqa: E402
from app.services.chunking import chunk_markdown  # noqa: E402
from app.services.evaluator import load_golden_dataset, run_evaluation  # noqa: E402
from app.services.retrieval import HybridRetriever  # noqa: E402


def build_pipeline() -> AgenticRAGPipeline:
    chunks: List[Dict] = []
    for path in sorted(SAMPLE_CORPUS_DIR.glob("*.md")):
        doc_id = path.stem
        content = path.read_text(encoding="utf-8")
        title = path.stem.replace("-", " ").title()
        for line in content.splitlines():
            if line.startswith("# "):
                title = line[2:].strip()
                break
        for c in chunk_markdown(doc_id, content, settings.chunk_size, settings.chunk_overlap):
            c["document_id"] = doc_id
            c["document_title"] = title
            chunks.append(c)

    retriever = HybridRetriever(rrf_k=settings.rrf_k)
    retriever.index_chunks(chunks)
    return AgenticRAGPipeline(retriever, settings)


def format_markdown_table(results: List[Dict]) -> str:
    lines = [
        "| Mode | Overall | Recall@4 | MRR | Faithfulness | Relevance | Citation Acc | Refusal Acc | Pass Rate | P95 Latency |",
        "|------|---------|----------|-----|--------------|-----------|--------------|-------------|-----------|-------------|",
    ]
    for r in results:
        m = r["metrics"]
        lines.append(
            f"| `{r['mode']}` | **{m['overall_score']:.3f}** | {m['context_recall']:.3f} | "
            f"{m['mrr']:.3f} | {m['faithfulness']:.3f} | {m['relevance']:.3f} | "
            f"{m['citation_accuracy']:.3f} | {m['refusal_accuracy']:.3f} | "
            f"{m['pass_rate'] * 100:.0f}% | {m['latency_p95_ms']:.2f} ms |"
        )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run TraceForge RAG evaluation benchmark.")
    parser.add_argument(
        "--mode", choices=["bm25", "dense", "hybrid", "all"], default="all"
    )
    parser.add_argument("--top-k", type=int, default=4)
    parser.add_argument("--dataset", default=str(ROOT / "evals" / "golden_dataset.json"))
    parser.add_argument("--min-overall", type=float, default=0.70)
    parser.add_argument("--out", default="")
    args = parser.parse_args()

    dataset = load_golden_dataset(args.dataset)
    pipeline = build_pipeline()
    modes = ["bm25", "dense", "hybrid"] if args.mode == "all" else [args.mode]

    results = []
    for mode in modes:
        res = run_evaluation(
            pipeline=pipeline,
            dataset=dataset,
            name=f"ci-{mode}",
            mode=mode,
            top_k=args.top_k,
            enable_rerank=(mode == "hybrid"),
            enable_self_correction=True,
        )
        results.append(res)

    print(f"\nTraceForge Golden Eval Benchmark ({len(dataset)} cases, top_k={args.top_k})\n")
    print(format_markdown_table(results))
    print()

    if args.out:
        Path(args.out).write_text(json.dumps(results, indent=2), encoding="utf-8")
        print(f"Saved JSON report to {args.out}")

    target = next((r for r in results if r["mode"] == "hybrid"), results[-1])
    score = target["metrics"]["overall_score"]
    if score < args.min_overall:
        print(
            f"FAIL: {target['mode']} overall score {score:.3f} < threshold {args.min_overall:.3f}",
            file=sys.stderr,
        )
        return 1
    print(f"PASS: {target['mode']} overall score {score:.3f} >= threshold {args.min_overall:.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
