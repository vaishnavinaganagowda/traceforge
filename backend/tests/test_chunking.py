"""Unit tests for Markdown-aware chunking."""

from app.services.chunking import chunk_markdown, estimate_tokens


def test_chunk_markdown_preserves_section_headers():
    doc = (
        "# Main Title\n\nIntro paragraph about distributed systems.\n\n"
        "## Token Bucket\n\nTokens refill at a steady rate up to capacity."
    )
    chunks = chunk_markdown("doc-1", doc, chunk_size=220, chunk_overlap=40)
    assert len(chunks) >= 2
    sections = {c["section"] for c in chunks}
    assert "Main Title" in sections
    assert "Token Bucket" in sections
    assert all(c["id"].startswith("doc-1::c") for c in chunks)


def test_chunk_markdown_splits_oversized_paragraphs_with_overlap():
    sentence = "PostgreSQL B-Tree indexes optimize equality and range queries efficiently. "
    doc = "# Indexing\n\n" + (sentence * 12)
    chunks = chunk_markdown("pg-doc", doc, chunk_size=260, chunk_overlap=50)
    assert len(chunks) >= 3
    for chunk in chunks:
        assert chunk["token_estimate"] == estimate_tokens(chunk["content"])
        assert len(chunk["content"]) <= 360


def test_estimate_tokens_minimum_one():
    assert estimate_tokens("") == 1
    assert estimate_tokens("hello world") >= 2
