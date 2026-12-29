"""Hybrid retrieval engine: Okapi BM25 + dense n-gram embeddings + RRF + reranker.

Implemented in pure Python so TraceForge runs deterministically offline with zero
heavy native dependencies while remaining cleanly swappable with pgvector/Qdrant.
"""

from __future__ import annotations

import hashlib
import math
import re
import time
from collections import Counter
from typing import Any, Dict, List, Optional, Tuple


STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "but", "by", "can", "do", "does",
    "for", "from", "has", "have", "how", "in", "into", "is", "it", "its", "of",
    "on", "or", "should", "that", "the", "their", "then", "there", "these", "this",
    "to", "using", "was", "were", "what", "when", "where", "which", "who", "why",
    "will", "with", "would", "you", "your",
}

# Lightweight domain synonym map helps dense semantic similarity on paraphrases.
SYNONYM_GROUPS = [
    ("scale", "scaling", "autoscale", "autoscaling", "replica", "replicas", "elastic"),
    ("rate", "limit", "limiting", "throttle", "throttling", "quota", "burst"),
    ("auth", "oauth", "login", "token", "jwt", "pkce", "csrf", "security"),
    ("database", "postgres", "postgresql", "sql", "index", "indexing", "query", "btree"),
    ("rag", "retrieval", "search", "chunk", "chunks", "context", "embedding", "embeddings"),
    ("eval", "evaluation", "metric", "metrics", "benchmark", "regression", "hallucination"),
    ("mcp", "protocol", "tool", "tools", "jsonrpc", "stdio", "server", "transport"),
    ("redis", "cache", "atomic", "lua", "shard", "sharding", "latency"),
    ("fail", "failure", "outage", "fallback", "degradation", "resilience", "refusal"),
]

SYNONYM_TO_CANON: Dict[str, str] = {}
for group_idx, group in enumerate(SYNONYM_GROUPS):
    canon = f"__syn_{group_idx}"
    for word in group:
        SYNONYM_TO_CANON[word] = canon


TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9_./-]*")
EMBED_DIM = 384


def tokenize(text: str, remove_stopwords: bool = True) -> List[str]:
    raw = TOKEN_RE.findall(text.lower())
    out: List[str] = []
    for tok in raw:
        cleaned = tok.strip("._/-")
        if not cleaned or len(cleaned) < 2:
            continue
        if remove_stopwords and cleaned in STOPWORDS:
            continue
        out.append(cleaned)
    return out


def _hash_bucket(feature: str, dim: int = EMBED_DIM) -> Tuple[int, float]:
    digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
    val = int.from_bytes(digest, "big")
    bucket = val % dim
    sign = 1.0 if (val >> 63) == 0 else -1.0
    return bucket, sign


def embed_text(text: str, dim: int = EMBED_DIM) -> List[float]:
    """Compute a normalized dense embedding combining words, bigrams, char n-grams, and concept axes."""
    vec = [0.0] * dim
    tokens = tokenize(text, remove_stopwords=True)
    if not tokens:
        return vec

    # Word features + concept synonym expansion for semantic recall.
    for tok in tokens:
        idx, sign = _hash_bucket(f"w:{tok}", dim)
        vec[idx] += 1.2 * sign
        canon = SYNONYM_TO_CANON.get(tok)
        if canon:
            c_idx, c_sign = _hash_bucket(f"s:{canon}", dim)
            vec[c_idx] += 0.9 * c_sign
        # Subword char 4-grams capture morphology and technical identifiers.
        padded = f"<{tok}>"
        if len(padded) >= 4:
            for i in range(len(padded) - 3):
                ng = padded[i : i + 4]
                n_idx, n_sign = _hash_bucket(f"c:{ng}", dim)
                vec[n_idx] += 0.35 * n_sign

    # Adjacent word bigrams capture multi-word technical terms (e.g. token bucket).
    for i in range(len(tokens) - 1):
        bg = f"{tokens[i]}_{tokens[i + 1]}"
        b_idx, b_sign = _hash_bucket(f"b:{bg}", dim)
        vec[b_idx] += 0.75 * b_sign

    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0.0:
        inv = 1.0 / norm
        vec = [v * inv for v in vec]
    return vec


def cosine_similarity(a: List[float], b: List[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


class HybridRetriever:
    """In-memory BM25 + dense vector index backed by SQLite chunks."""

    def __init__(self, rrf_k: int = 60, bm25_k1: float = 1.5, bm25_b: float = 0.75) -> None:
        self.rrf_k = rrf_k
        self.bm25_k1 = bm25_k1
        self.bm25_b = bm25_b
        self.chunks: List[Dict[str, Any]] = []
        self._chunk_tokens: List[List[str]] = []
        self._chunk_tf: List[Counter] = []
        self._doc_freqs: Counter = Counter()
        self._avg_dl: float = 1.0
        self._vectors: List[List[float]] = []

    def index_chunks(self, chunks: List[Dict[str, Any]]) -> None:
        """Rebuild BM25 inverted statistics and dense embedding vectors."""
        self.chunks = list(chunks)
        self._chunk_tokens = []
        self._chunk_tf = []
        self._doc_freqs = Counter()
        self._vectors = []

        total_len = 0
        for chunk in self.chunks:
            # Weight title and section header once more so header-matched queries rank crisply.
            composite = f"{chunk['document_title']} {chunk['section']} {chunk['content']}"
            toks = tokenize(composite, remove_stopwords=True)
            tf = Counter(toks)
            self._chunk_tokens.append(toks)
            self._chunk_tf.append(tf)
            total_len += len(toks)
            for term in tf.keys():
                self._doc_freqs[term] += 1
            self._vectors.append(embed_text(composite))

        self._avg_dl = (total_len / len(self.chunks)) if self.chunks else 1.0

    def _bm25_scores(self, query: str) -> List[float]:
        n = len(self.chunks)
        if n == 0:
            return []
        q_tokens = tokenize(query, remove_stopwords=True)
        if not q_tokens:
            return [0.0] * n
        scores = [0.0] * n
        for term in q_tokens:
            df = self._doc_freqs.get(term, 0)
            if df == 0:
                continue
            idf = math.log(1.0 + (n - df + 0.5) / (df + 0.5))
            for i, tf_counter in enumerate(self._chunk_tf):
                tf = tf_counter.get(term, 0)
                if tf == 0:
                    continue
                dl = len(self._chunk_tokens[i])
                denom = tf + self.bm25_k1 * (
                    1.0 - self.bm25_b + self.bm25_b * (dl / self._avg_dl)
                )
                scores[i] += idf * ((tf * (self.bm25_k1 + 1.0)) / denom)
        return scores

    def _dense_scores(self, query: str) -> List[float]:
        if not self.chunks:
            return []
        q_vec = embed_text(query)
        return [max(0.0, cosine_similarity(q_vec, v)) for v in self._vectors]

    def _rerank_score(
        self, query: str, chunk: Dict[str, Any], dense_s: float, bm25_norm: float
    ) -> float:
        """Cross-signal reranker scoring exact phrase, header overlap, and density."""
        q_low = query.lower()
        q_terms = set(tokenize(query, remove_stopwords=True))
        if not q_terms:
            return 0.0
        header_terms = set(tokenize(f"{chunk['document_title']} {chunk['section']}", True))
        content_terms = set(tokenize(chunk["content"], True))

        term_coverage = len(q_terms & (header_terms | content_terms)) / len(q_terms)
        header_bonus = len(q_terms & header_terms) / len(q_terms)
        phrase_bonus = 0.0
        q_words = [w for w in tokenize(q_low, True) if len(w) >= 3]
        content_low = chunk["content"].lower()
        for i in range(len(q_words) - 1):
            if f"{q_words[i]} {q_words[i + 1]}" in content_low:
                phrase_bonus = min(0.25, phrase_bonus + 0.12)

        return min(
            1.0,
            0.35 * dense_s
            + 0.30 * bm25_norm
            + 0.20 * term_coverage
            + 0.15 * header_bonus
            + phrase_bonus,
        )

    def retrieve(
        self,
        query: str,
        mode: str = "hybrid",
        top_k: int = 4,
        enable_rerank: bool = True,
    ) -> List[Dict[str, Any]]:
        if not self.chunks:
            return []

        bm25_raw = self._bm25_scores(query)
        dense_raw = self._dense_scores(query)
        max_bm25 = max(bm25_raw) if bm25_raw else 0.0
        bm25_norm = [(s / max_bm25) if max_bm25 > 0 else 0.0 for s in bm25_raw]

        bm25_order = sorted(
            range(len(self.chunks)), key=lambda i: bm25_raw[i], reverse=True
        )
        dense_order = sorted(
            range(len(self.chunks)), key=lambda i: dense_raw[i], reverse=True
        )

        bm25_rank = {idx: r + 1 for r, idx in enumerate(bm25_order)}
        dense_rank = {idx: r + 1 for r, idx in enumerate(dense_order)}

        rrf_scores = [
            (1.0 / (self.rrf_k + bm25_rank[i])) + (1.0 / (self.rrf_k + dense_rank[i]))
            for i in range(len(self.chunks))
        ]
        max_rrf = 2.0 / (self.rrf_k + 1)

        if mode == "bm25":
            candidate_order = bm25_order
            primary = bm25_norm
        elif mode == "dense":
            candidate_order = dense_order
            primary = dense_raw
        else:
            candidate_order = sorted(
                range(len(self.chunks)), key=lambda i: rrf_scores[i], reverse=True
            )
            primary = [s / max_rrf for s in rrf_scores]

        pool_size = min(len(self.chunks), max(top_k * 2, 8))
        candidates = candidate_order[:pool_size]

        results: List[Dict[str, Any]] = []
        for idx in candidates:
            chunk = self.chunks[idx]
            rr_score = self._rerank_score(query, chunk, dense_raw[idx], bm25_norm[idx])
            final_score = (
                0.45 * primary[idx] + 0.55 * rr_score
                if (enable_rerank and mode == "hybrid")
                else (
                    0.70 * primary[idx] + 0.30 * rr_score
                    if enable_rerank
                    else primary[idx]
                )
            )
            results.append(
                {
                    "chunk_id": chunk["id"],
                    "document_id": chunk["document_id"],
                    "document_title": chunk["document_title"],
                    "section": chunk["section"],
                    "content": chunk["content"],
                    "score": round(final_score, 4),
                    "bm25_score": round(bm25_raw[idx], 4),
                    "dense_score": round(dense_raw[idx], 4),
                    "rrf_score": round(rrf_scores[idx], 5),
                    "rerank_score": round(rr_score, 4),
                    "bm25_rank": bm25_rank[idx],
                    "dense_rank": dense_rank[idx],
                }
            )

        if enable_rerank:
            results.sort(key=lambda item: item["score"], reverse=True)

        trimmed = results[:top_k]
        for rank, item in enumerate(trimmed, start=1):
            item["rank"] = rank
        return trimmed

    def compare(self, query: str, top_k: int = 5) -> Dict[str, Any]:
        """Run BM25, dense, and hybrid side-by-side with timing diagnostics."""
        latencies: Dict[str, float] = {}
        out: Dict[str, List[Dict[str, Any]]] = {}

        for mode in ("bm25", "dense", "hybrid"):
            t0 = time.perf_counter()
            out[mode] = self.retrieve(
                query, mode=mode, top_k=top_k, enable_rerank=(mode == "hybrid")
            )
            latencies[mode] = round((time.perf_counter() - t0) * 1000.0, 2)

        bm25_ids = {c["chunk_id"] for c in out["bm25"]}
        dense_ids = {c["chunk_id"] for c in out["dense"]}
        hybrid_ids = {c["chunk_id"] for c in out["hybrid"]}
        overlap = len(bm25_ids & dense_ids)
        unique_promotions = len(
            [
                c
                for c in out["hybrid"]
                if c["chunk_id"] in (bm25_ids ^ dense_ids) and c["rank"] <= 3
            ]
        )

        return {
            "query": query,
            "top_k": top_k,
            "bm25": out["bm25"],
            "dense": out["dense"],
            "hybrid": out["hybrid"],
            "overlap_bm25_dense": overlap,
            "unique_hybrid_promotions": unique_promotions,
            "latencies_ms": latencies,
            "hybrid_coverage": len(hybrid_ids),
        }
