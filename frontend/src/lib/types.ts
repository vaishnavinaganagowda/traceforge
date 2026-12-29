export type RetrievalMode = "bm25" | "dense" | "hybrid";

export interface HealthResponse {
  status: string;
  version: string;
  provider: string;
  documents: number;
  chunks: number;
  traces: number;
  eval_runs: number;
}

export interface DocumentSummary {
  id: string;
  title: string;
  filename: string;
  tags: string[];
  char_count: number;
  chunk_count: number;
  created_at: string;
}

export interface ChunkItem {
  id: string;
  document_id: string;
  document_title: string;
  section: string;
  chunk_index: number;
  content: string;
  token_estimate: number;
}

export interface RetrievedChunk {
  chunk_id: string;
  document_id: string;
  document_title: string;
  section: string;
  content: string;
  rank: number;
  score: number;
  bm25_score: number;
  dense_score: number;
  rrf_score: number;
  rerank_score: number;
  bm25_rank?: number | null;
  dense_rank?: number | null;
}

export interface CitationItem {
  label: string;
  chunk_id: string;
  document_title: string;
  section: string;
  snippet: string;
  score: number;
}

export interface SpanItem {
  span_id: string;
  parent_span_id?: string | null;
  name: string;
  kind: "agent" | "retriever" | "reranker" | "llm" | "guardrail" | "tool";
  start_ms: number;
  duration_ms: number;
  status: "ok" | "warn" | "error";
  attributes: Record<string, unknown>;
}

export interface VerificationReport {
  faithfulness: number;
  citation_coverage: number;
  evidence_strength: number;
  supported_claims: number;
  total_claims: number;
  abstained: boolean;
  retried: boolean;
  notes: string[];
}

export interface QueryResponse {
  trace_id: string;
  query: string;
  mode: RetrievalMode;
  provider: string;
  answer: string;
  citations: CitationItem[];
  retrieved_chunks: RetrievedChunk[];
  verification: VerificationReport;
  subqueries: string[];
  latency_ms: number;
  token_estimate: number;
  spans: SpanItem[];
  created_at: string;
}

export interface RetrievalCompareResponse {
  query: string;
  top_k: number;
  bm25: RetrievedChunk[];
  dense: RetrievedChunk[];
  hybrid: RetrievedChunk[];
  overlap_bm25_dense: number;
  unique_hybrid_promotions: number;
  latencies_ms: Record<string, number>;
}

export interface TraceSummary {
  trace_id: string;
  query: string;
  mode: RetrievalMode;
  provider: string;
  latency_ms: number;
  token_estimate: number;
  faithfulness: number;
  evidence_strength: number;
  abstained: boolean;
  retried: boolean;
  span_count: number;
  created_at: string;
}

export interface TraceDetail extends TraceSummary {
  answer: string;
  citations: CitationItem[];
  retrieved_chunks: RetrievedChunk[];
  subqueries: string[];
  spans: SpanItem[];
}

export interface EvalMetrics {
  context_recall: number;
  mrr: number;
  faithfulness: number;
  relevance: number;
  citation_accuracy: number;
  refusal_accuracy: number;
  pass_rate: number;
  latency_p50_ms: number;
  latency_p95_ms: number;
  overall_score: number;
}

export interface EvalCaseResult {
  case_id: string;
  category: string;
  question: string;
  expected_sources: string[];
  should_abstain: boolean;
  abstained: boolean;
  context_recall: number;
  mrr: number;
  faithfulness: number;
  relevance: number;
  citation_accuracy: number;
  refusal_accuracy: number;
  latency_ms: number;
  passed: boolean;
  answer_preview: string;
  retrieved_sources: string[];
}

export interface EvalDiff {
  baseline_run_id: string;
  deltas: Record<string, number>;
  regressed: boolean;
  regression_reasons: string[];
}

export interface EvalRunSummary {
  run_id: string;
  name: string;
  mode: RetrievalMode;
  top_k: number;
  dataset_size: number;
  metrics: EvalMetrics;
  created_at: string;
}

export interface EvalRunResponse extends EvalRunSummary {
  enable_rerank: boolean;
  enable_self_correction: boolean;
  diff?: EvalDiff | null;
  cases: EvalCaseResult[];
}
