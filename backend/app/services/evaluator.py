"""Automated RAG evaluation harness with regression diffing."""

from __future__ import annotations

import json
import math
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.db import utc_now_iso
from app.services.agent import AgenticRAGPipeline
from app.services.retrieval import tokenize


def load_golden_dataset(path: str) -> List[Dict[str, Any]]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("Golden dataset must be a JSON array of cases.")
    return data


def _percentile(values: List[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(math.ceil((pct / 100.0) * len(ordered))) - 1))
    return round(ordered[idx], 2)


def _mean(values: List[float]) -> float:
    if not values:
        return 0.0
    return round(sum(values) / len(values), 4)


def _answer_relevance(question: str, expected_keywords: List[str], answer: str) -> float:
    a_low = answer.lower()
    a_terms = set(tokenize(answer, remove_stopwords=True))
    q_terms = set(tokenize(question, remove_stopwords=True))
    q_overlap = (len(a_terms & q_terms) / len(q_terms)) if q_terms else 0.0
    if expected_keywords:
        kw_hits = sum(1 for kw in expected_keywords if kw.lower() in a_low)
        kw_score = kw_hits / len(expected_keywords)
        return round(min(1.0, 0.4 * q_overlap + 0.6 * kw_score), 4)
    return round(min(1.0, q_overlap), 4)


def compute_diff(
    current_metrics: Dict[str, float],
    baseline_run_id: str,
    baseline_metrics: Dict[str, float],
    tolerance: float = 0.03,
) -> Dict[str, Any]:
    tracked = (
        "context_recall",
        "mrr",
        "faithfulness",
        "relevance",
        "citation_accuracy",
        "refusal_accuracy",
        "overall_score",
    )
    deltas: Dict[str, float] = {}
    reasons: List[str] = []
    for key in tracked:
        delta = round(current_metrics[key] - baseline_metrics.get(key, 0.0), 4)
        deltas[key] = delta
        if delta < -tolerance:
            reasons.append(f"{key} regressed by {delta:+.4f} (threshold -{tolerance:.2f})")
    return {
        "baseline_run_id": baseline_run_id,
        "deltas": deltas,
        "regressed": len(reasons) > 0,
        "regression_reasons": reasons,
    }


def run_evaluation(
    pipeline: AgenticRAGPipeline,
    dataset: List[Dict[str, Any]],
    name: str = "manual-eval",
    mode: str = "hybrid",
    top_k: int = 4,
    enable_rerank: bool = True,
    enable_self_correction: bool = True,
    baseline_run: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    cases: List[Dict[str, Any]] = []
    recalls: List[float] = []
    mrrs: List[float] = []
    faiths: List[float] = []
    relevances: List[float] = []
    cit_accs: List[float] = []
    refusal_accs: List[float] = []
    latencies: List[float] = []
    passed_count = 0

    for item in dataset:
        case_id = item["id"]
        question = item["question"]
        category = item.get("category", "general")
        expected_sources: List[str] = item.get("expected_sources", [])
        expected_keywords: List[str] = item.get("expected_keywords", [])
        should_abstain = bool(item.get("should_abstain", False))

        result = pipeline.run(
            query=question,
            mode=mode,
            top_k=top_k,
            enable_self_correction=enable_self_correction,
            enable_rerank=enable_rerank,
        )
        abstained = result["verification"]["abstained"]
        retrieved_sources = [c["document_id"] for c in result["retrieved_chunks"]]
        latencies.append(result["latency_ms"])

        if should_abstain:
            refusal_acc = 1.0 if abstained else 0.0
            refusal_accs.append(refusal_acc)
            case_passed = abstained
            cases.append(
                {
                    "case_id": case_id,
                    "category": category,
                    "question": question,
                    "expected_sources": expected_sources,
                    "should_abstain": True,
                    "abstained": abstained,
                    "context_recall": 1.0 if abstained else 0.0,
                    "mrr": 1.0 if abstained else 0.0,
                    "faithfulness": 1.0 if abstained else 0.0,
                    "relevance": 1.0 if abstained else 0.0,
                    "citation_accuracy": 1.0 if abstained else 0.0,
                    "refusal_accuracy": refusal_acc,
                    "latency_ms": result["latency_ms"],
                    "passed": case_passed,
                    "answer_preview": result["answer"][:200],
                    "retrieved_sources": retrieved_sources,
                }
            )
            if case_passed:
                passed_count += 1
            continue

        # Answerable case metrics
        if expected_sources:
            hits = sum(1 for src in expected_sources if src in retrieved_sources)
            recall = round(hits / len(expected_sources), 4)
            mrr = 0.0
            for rank, src in enumerate(retrieved_sources, start=1):
                if src in expected_sources:
                    mrr = round(1.0 / rank, 4)
                    break
        else:
            recall = 1.0
            mrr = 1.0

        faith = result["verification"]["faithfulness"]
        cit_acc = result["verification"]["citation_coverage"]
        rel = 0.0 if abstained else _answer_relevance(question, expected_keywords, result["answer"])
        refusal_acc = 0.0 if abstained else 1.0

        recalls.append(recall)
        mrrs.append(mrr)
        faiths.append(faith)
        relevances.append(rel)
        cit_accs.append(cit_acc)
        refusal_accs.append(refusal_acc)

        case_passed = (not abstained) and recall >= 0.5 and faith >= 0.6 and rel >= 0.35
        if case_passed:
            passed_count += 1

        cases.append(
            {
                "case_id": case_id,
                "category": category,
                "question": question,
                "expected_sources": expected_sources,
                "should_abstain": False,
                "abstained": abstained,
                "context_recall": recall,
                "mrr": mrr,
                "faithfulness": faith,
                "relevance": rel,
                "citation_accuracy": cit_acc,
                "refusal_accuracy": refusal_acc,
                "latency_ms": result["latency_ms"],
                "passed": case_passed,
                "answer_preview": result["answer"][:200],
                "retrieved_sources": retrieved_sources,
            }
        )

    context_recall = _mean(recalls)
    mrr_avg = _mean(mrrs)
    faith_avg = _mean(faiths)
    rel_avg = _mean(relevances)
    cit_avg = _mean(cit_accs)
    ref_avg = _mean(refusal_accs)
    pass_rate = round(passed_count / max(1, len(dataset)), 4)

    overall = round(
        0.22 * context_recall
        + 0.18 * mrr_avg
        + 0.22 * faith_avg
        + 0.16 * rel_avg
        + 0.10 * cit_avg
        + 0.12 * ref_avg,
        4,
    )

    metrics = {
        "context_recall": context_recall,
        "mrr": mrr_avg,
        "faithfulness": faith_avg,
        "relevance": rel_avg,
        "citation_accuracy": cit_avg,
        "refusal_accuracy": ref_avg,
        "pass_rate": pass_rate,
        "latency_p50_ms": _percentile(latencies, 50),
        "latency_p95_ms": _percentile(latencies, 95),
        "overall_score": overall,
    }

    diff = None
    if baseline_run is not None:
        diff = compute_diff(
            current_metrics=metrics,
            baseline_run_id=baseline_run["run_id"],
            baseline_metrics=baseline_run["metrics"],
        )

    return {
        "run_id": f"ev_{uuid.uuid4().hex[:10]}",
        "name": name,
        "mode": mode,
        "top_k": top_k,
        "enable_rerank": enable_rerank,
        "enable_self_correction": enable_self_correction,
        "dataset_size": len(dataset),
        "metrics": metrics,
        "diff": diff,
        "cases": cases,
        "created_at": utc_now_iso(),
    }
