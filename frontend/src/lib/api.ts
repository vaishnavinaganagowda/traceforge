import type {
  ChunkItem,
  DocumentSummary,
  EvalRunResponse,
  EvalRunSummary,
  HealthResponse,
  QueryResponse,
  RetrievalCompareResponse,
  RetrievalMode,
  TraceDetail,
  TraceSummary,
} from "./types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers || {}),
    },
    cache: "no-store",
  });
  if (!resp.ok) {
    let detail = `${resp.status} ${resp.statusText}`;
    try {
      const body = (await resp.json()) as { detail?: string };
      if (body.detail) detail = body.detail;
    } catch {
      // Keep HTTP status message.
    }
    throw new Error(detail);
  }
  return (await resp.json()) as T;
}

export const api = {
  health: () => request<HealthResponse>("/api/health"),
  listDocuments: () => request<DocumentSummary[]>("/api/documents"),
  createDocument: (payload: { title: string; content: string; tags: string[] }) =>
    request<DocumentSummary>("/api/documents", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  deleteDocument: (docId: string) =>
    request<{ deleted: boolean; id: string }>(`/api/documents/${docId}`, {
      method: "DELETE",
    }),
  getDocumentChunks: (docId: string) =>
    request<ChunkItem[]>(`/api/documents/${docId}/chunks`),
  runQuery: (payload: {
    query: string;
    mode: RetrievalMode;
    top_k: number;
    enable_rerank: boolean;
    enable_self_correction: boolean;
  }) =>
    request<QueryResponse>("/api/query", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  compareRetrieval: (query: string, top_k = 5) =>
    request<RetrievalCompareResponse>("/api/retrieve/compare", {
      method: "POST",
      body: JSON.stringify({ query, top_k }),
    }),
  listTraces: (limit = 40) => request<TraceSummary[]>(`/api/traces?limit=${limit}`),
  getTrace: (traceId: string) => request<TraceDetail>(`/api/traces/${traceId}`),
  listEvalRuns: () => request<EvalRunSummary[]>("/api/evals/runs"),
  getEvalRun: (runId: string) => request<EvalRunResponse>(`/api/evals/runs/${runId}`),
  triggerEvalRun: (payload: {
    name: string;
    mode: RetrievalMode;
    top_k: number;
    enable_rerank: boolean;
    enable_self_correction: boolean;
    baseline_run_id?: string;
  }) =>
    request<EvalRunResponse>("/api/evals/run", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};
