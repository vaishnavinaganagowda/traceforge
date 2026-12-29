"""Markdown-aware semantic chunker preserving section headers and overlap."""

from __future__ import annotations

import re
from typing import Any, Dict, List


HEADING_RE = re.compile(r"^(#{1,4})\s+(.+?)\s*$")


def estimate_tokens(text: str) -> int:
    """Fast heuristic token estimate (~4 chars/token for English technical prose)."""
    return max(1, (len(text.strip()) + 3) // 4)


def _split_oversized_paragraph(text: str, max_chars: int, overlap_chars: int) -> List[str]:
    if len(text) <= max_chars:
        return [text.strip()]
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    chunks: List[str] = []
    current = ""
    for sentence in sentences:
        if not current:
            current = sentence
        elif len(current) + 1 + len(sentence) <= max_chars:
            current = f"{current} {sentence}"
        else:
            chunks.append(current.strip())
            tail = current[-overlap_chars:].strip() if overlap_chars > 0 else ""
            # Snap overlap forward to word boundary so chunks read cleanly.
            if " " in tail:
                tail = tail.split(" ", 1)[1]
            current = f"{tail} {sentence}".strip() if tail else sentence
    if current.strip():
        chunks.append(current.strip())
    return chunks


def chunk_markdown(
    doc_id: str,
    content: str,
    chunk_size: int = 520,
    chunk_overlap: int = 90,
) -> List[Dict[str, Any]]:
    """Split a Markdown/text document into overlapping, section-tagged chunks."""
    lines = content.replace("\r\n", "\n").splitlines()
    sections: List[Dict[str, str]] = []
    current_section = "Overview"
    buffer: List[str] = []

    for line in lines:
        match = HEADING_RE.match(line)
        if match:
            if buffer:
                text = "\n".join(buffer).strip()
                if text:
                    sections.append({"section": current_section, "text": text})
                buffer = []
            current_section = match.group(2).strip()
        else:
            buffer.append(line)

    if buffer:
        text = "\n".join(buffer).strip()
        if text:
            sections.append({"section": current_section, "text": text})

    if not sections and content.strip():
        sections.append({"section": "Overview", "text": content.strip()})

    chunks: List[Dict[str, Any]] = []
    idx = 0
    for sec in sections:
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", sec["text"]) if p.strip()]
        assembled = ""
        for para in paragraphs:
            pieces = _split_oversized_paragraph(para, chunk_size, chunk_overlap)
            for piece in pieces:
                if not assembled:
                    assembled = piece
                elif len(assembled) + 2 + len(piece) <= chunk_size:
                    assembled = f"{assembled}\n\n{piece}"
                else:
                    chunks.append(
                        {
                            "id": f"{doc_id}::c{idx:03d}",
                            "section": sec["section"],
                            "chunk_index": idx,
                            "content": assembled.strip(),
                            "token_estimate": estimate_tokens(assembled),
                        }
                    )
                    idx += 1
                    overlap = assembled[-chunk_overlap:].strip() if chunk_overlap > 0 else ""
                    if " " in overlap:
                        overlap = overlap.split(" ", 1)[1]
                    assembled = f"{overlap}\n\n{piece}".strip() if overlap else piece
        if assembled.strip():
            chunks.append(
                {
                    "id": f"{doc_id}::c{idx:03d}",
                    "section": sec["section"],
                    "chunk_index": idx,
                    "content": assembled.strip(),
                    "token_estimate": estimate_tokens(assembled),
                }
            )
            idx += 1

    return chunks
