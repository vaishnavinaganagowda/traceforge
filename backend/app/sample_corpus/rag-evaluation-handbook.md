# RAG Evaluation Handbook

## Why Retrieval-Augmented Generation Fails
Most RAG outages stem from one of three failure modes:
1. **Retrieval failure**: Relevant chunks never enter the top-k context window due to vocabulary mismatch, poor chunk boundaries, or missing metadata filters.
2. **Faithfulness (hallucination) failure**: The generator fabricates claims that are unsupported by or contradict the retrieved context.
3. **Refusal / over-confidence failure**: When the knowledge base lacks an answer, the model guesses instead of abstaining cleanly.

## Hybrid Retrieval and Reciprocal Rank Fusion
Dense vector search captures semantic similarity (paraphrases and concepts) but often misses exact identifiers, error codes, and acronyms. Sparse lexical search such as BM25 excels at exact keyword matching (`HTTP 429`, `scaleDown`, `PKCE`) but misses synonyms.

Reciprocal Rank Fusion (RRF) merges ranked lists from multiple retrievers without requiring score calibration. For a document `d`, its RRF score is:
`score(d) = sum(1 / (k + rank_i(d)))`
where `k` is a smoothing constant typically set to `60`. Empirically, combining BM25 and dense vectors via RRF consistently outperforms either retriever alone on recall@5 and MRR.

## Core Evaluation Metrics
- **Context Recall**: Fraction of ground-truth facts or expected source documents retrieved inside the top-k context.
- **Mean Reciprocal Rank (MRR)**: Average of `1 / rank` of the first relevant chunk across all queries.
- **Faithfulness**: Fraction of generated claims directly supported by cited context chunks.
- **Answer Relevance**: Lexical and semantic alignment between the generated answer and the user question.
- **Citation Accuracy**: Whether inline `[S1]`-style citations point to chunks that genuinely support the surrounding sentence.

## CI Regression Gates
Treat RAG prompts, chunk sizes, and retriever weights like production code. Run a versioned golden dataset on every pull request and fail CI if faithfulness, context recall, or MRR drops below a configured threshold relative to the baseline run.
