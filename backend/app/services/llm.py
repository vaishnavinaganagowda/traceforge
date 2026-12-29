"""Unified LLM synthesis layer with local grounded fallback + OpenAI/Gemini/Ollama."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from app.config import Settings
from app.services.retrieval import tokenize


SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n+")


def _extract_best_sentences(
    query: str, chunks: List[Dict[str, Any]], max_sentences: int = 4
) -> List[Tuple[str, str, float]]:
    """Extractive, citation-grounded sentence selector for zero-key demo mode."""
    q_terms = set(tokenize(query, remove_stopwords=True))
    scored: List[Tuple[float, str, str]] = []
    seen = set()

    for idx, chunk in enumerate(chunks, start=1):
        label = f"S{idx}"
        raw_sentences = SENTENCE_SPLIT_RE.split(chunk["content"])
        for sent in raw_sentences:
            cleaned = re.sub(r"^[-*]\s*", "", sent.strip()).strip()
            if len(cleaned) < 28 or cleaned.endswith(":") or cleaned in seen:
                continue
            s_terms = set(tokenize(cleaned, remove_stopwords=True))
            if not s_terms:
                continue
            overlap = len(q_terms & s_terms)
            if overlap == 0 and len(q_terms) > 0:
                continue
            precision = overlap / max(1, len(q_terms))
            density = overlap / max(3, min(18, len(s_terms)))
            # Slightly reward substantive technical sentences containing identifiers/numbers.
            detail_bonus = 0.06 if re.search(r"(`[^`]+`|\d)", cleaned) else 0.0
            score = 0.62 * precision + 0.18 * density + 0.14 * float(chunk["score"]) + detail_bonus
            scored.append((score, cleaned, label))
            seen.add(cleaned)

    scored.sort(key=lambda item: item[0], reverse=True)
    if not scored and chunks:
        # Fallback to first informative sentence of the top-ranked chunk.
        first_line = chunks[0]["content"].strip().split("\n")[0][:240]
        return [(first_line, "S1", float(chunks[0]["score"]))]

    # Encourage diversity across cited chunks while letting the top chunk contribute up to 3 facts.
    chosen: List[Tuple[str, str, float]] = []
    per_label: Dict[str, int] = {}
    for score, sent, label in scored:
        cap = 3 if label == "S1" else 2
        if per_label.get(label, 0) >= cap:
            continue
        chosen.append((sent, label, score))
        per_label[label] = per_label.get(label, 0) + 1
        if len(chosen) >= max_sentences:
            break
    return chosen


def _synthesize_local(query: str, chunks: List[Dict[str, Any]]) -> str:
    selected = _extract_best_sentences(query, chunks, max_sentences=4)
    if not selected:
        return (
            "I could not find sufficient supporting evidence in the indexed corpus "
            "to answer this question reliably."
        )
    lines = [f"- {sent} [{label}]" for sent, label, _ in selected]
    lead = f"Based on the indexed documentation ({len(chunks)} retrieved source(s)):"
    return lead + "\n" + "\n".join(lines)


def _build_prompt(query: str, chunks: List[Dict[str, Any]]) -> str:
    context_blocks = []
    for i, c in enumerate(chunks, start=1):
        context_blocks.append(
            f"[S{i}] ({c['document_title']} — {c['section']})\n{c['content']}"
        )
    context = "\n\n".join(context_blocks)
    return (
        "You are TraceForge, a strictly grounded engineering assistant.\n"
        "Answer the user question ONLY using the provided sources.\n"
        "Cite every factual sentence inline with [S1], [S2], etc.\n"
        "If the sources do not contain enough evidence, say clearly that the corpus "
        "does not contain enough information.\n\n"
        f"Sources:\n{context}\n\n"
        f"Question: {query}\nAnswer:"
    )


def _call_openai(cfg: Settings, prompt: str) -> Optional[str]:
    try:
        import httpx

        with httpx.Client(timeout=20.0) as client:
            resp = client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {cfg.openai_api_key}"},
                json={
                    "model": cfg.openai_model,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.1,
                },
            )
            resp.raise_for_status()
            return resp.json()["choices"][0]["message"]["content"].strip()
    except Exception:
        return None


def _call_gemini(cfg: Settings, prompt: str) -> Optional[str]:
    try:
        import httpx

        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{cfg.gemini_model}:generateContent"
        )
        with httpx.Client(timeout=20.0) as client:
            resp = client.post(
                url,
                params={"key": cfg.gemini_api_key},
                json={"contents": [{"parts": [{"text": prompt}]}]},
            )
            resp.raise_for_status()
            data = resp.json()
            return data["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception:
        return None


def _call_ollama(cfg: Settings, prompt: str) -> Optional[str]:
    try:
        import httpx

        with httpx.Client(timeout=25.0) as client:
            resp = client.post(
                f"{cfg.ollama_base_url.rstrip('/')}/api/generate",
                json={"model": cfg.ollama_model, "prompt": prompt, "stream": False},
            )
            resp.raise_for_status()
            return resp.json().get("response", "").strip() or None
    except Exception:
        return None


def synthesize_answer(
    query: str, chunks: List[Dict[str, Any]], cfg: Settings
) -> Tuple[str, str]:
    """Return (answer, provider_used). Falls back gracefully to grounded local mode."""
    if not chunks:
        return (
            "I could not find sufficient evidence in the indexed corpus to answer "
            "this question. Try uploading relevant documentation or rephrasing your query.",
            "local",
        )

    provider = cfg.active_provider
    if provider != "local":
        prompt = _build_prompt(query, chunks)
        result: Optional[str] = None
        if provider == "openai":
            result = _call_openai(cfg, prompt)
        elif provider == "gemini":
            result = _call_gemini(cfg, prompt)
        elif provider == "ollama":
            result = _call_ollama(cfg, prompt)
        if result:
            return result, provider

    return _synthesize_local(query, chunks), "local"
