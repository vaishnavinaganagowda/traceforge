"use client";

import { useState } from "react";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Loader2,
  Send,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { api } from "@/lib/api";
import type { QueryResponse, RetrievalMode } from "@/lib/types";

const QUICK_PROMPTS = [
  "How does Reciprocal Rank Fusion combine BM25 and dense retrieval?",
  "Compare Token Bucket vs Fixed Window Counter rate limiting.",
  "How does PKCE protect OAuth 2.0 authorization codes on public SPAs?",
  "What is the default HPA scaleDown stabilization window in Kubernetes?",
  "What is the boiling point of titanium in Kelvin on Mars?",
];

interface PlaygroundTabProps {
  onInspectTrace: (traceId: string) => void;
  onQueryComplete: () => void;
}

function Meter({ label, value, accent }: { label: string; value: number; accent: string }) {
  const pct = Math.round(Math.max(0, Math.min(1, value)) * 100);
  return (
    <div className="space-y-1.5">
      <div className="flex items-center justify-between text-xs">
        <span className="text-zinc-400">{label}</span>
        <span className="font-mono font-medium text-zinc-200">{pct}%</span>
      </div>
      <div className="h-1.5 overflow-hidden rounded-full bg-zinc-800">
        <div
          className={`h-full rounded-full transition-all duration-500 ${accent}`}
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}

export function PlaygroundTab({ onInspectTrace, onQueryComplete }: PlaygroundTabProps) {
  const [query, setQuery] = useState(QUICK_PROMPTS[0]);
  const [mode, setMode] = useState<RetrievalMode>("hybrid");
  const [topK, setTopK] = useState(4);
  const [enableRerank, setEnableRerank] = useState(true);
  const [enableSelfCorrection, setEnableSelfCorrection] = useState(true);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<QueryResponse | null>(null);
  const [activeCitation, setActiveCitation] = useState<string | null>(null);

  async function handleSubmit(e?: React.FormEvent, override?: string) {
    e?.preventDefault();
    const target = (override ?? query).trim();
    if (!target) return;
    if (override) setQuery(override);
    setLoading(true);
    setError(null);
    setActiveCitation(null);
    try {
      const res = await api.runQuery({
        query: target,
        mode,
        top_k: topK,
        enable_rerank: enableRerank,
        enable_self_correction: enableSelfCorrection,
      });
      setResult(res);
      onQueryComplete();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to run query");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      {/* Query Composer */}
      <form
        onSubmit={handleSubmit}
        className="rounded-2xl border border-zinc-800/90 bg-panel p-5 shadow-xl shadow-black/20"
      >
        <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2 text-xs font-medium text-zinc-300">
            <Sparkles className="h-3.5 w-3.5 text-emerald-400" />
            Ask the citation-verified engineering agent
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {(["hybrid", "bm25", "dense"] as RetrievalMode[]).map((m) => (
              <button
                key={m}
                type="button"
                onClick={() => setMode(m)}
                className={`rounded-lg border px-2.5 py-1 font-mono text-[11px] uppercase transition ${
                  mode === m
                    ? "border-emerald-500/40 bg-emerald-500/15 text-emerald-300"
                    : "border-zinc-800 bg-zinc-900/70 text-zinc-400 hover:text-zinc-200"
                }`}
              >
                {m}
              </button>
            ))}
            <select
              value={topK}
              onChange={(e) => setTopK(Number(e.target.value))}
              className="rounded-lg border border-zinc-800 bg-zinc-900 px-2 py-1 font-mono text-[11px] text-zinc-300 outline-none focus:border-emerald-500/50"
            >
              {[2, 3, 4, 6].map((k) => (
                <option key={k} value={k}>
                  top_k={k}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="flex flex-col gap-3 sm:flex-row">
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Ask a question about Kubernetes, Redis rate limiting, Postgres, OAuth2, RAG, or MCP..."
            className="flex-1 rounded-xl border border-zinc-800 bg-canvas px-4 py-3 text-sm text-zinc-100 placeholder:text-zinc-500 outline-none transition focus:border-emerald-500/50 focus:ring-2 focus:ring-emerald-500/10"
          />
          <button
            type="submit"
            disabled={loading}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-emerald-500 px-5 py-3 text-sm font-semibold text-zinc-950 transition hover:bg-emerald-400 disabled:opacity-60"
          >
            {loading ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Send className="h-4 w-4" />
            )}
            Run Agent
          </button>
        </div>

        <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap gap-1.5">
            {QUICK_PROMPTS.map((p, idx) => (
              <button
                key={p}
                type="button"
                onClick={() => handleSubmit(undefined, p)}
                className={`rounded-full border px-2.5 py-1 text-[11px] transition ${
                  idx === QUICK_PROMPTS.length - 1
                    ? "border-amber-500/30 bg-amber-500/10 text-amber-300 hover:bg-amber-500/20"
                    : "border-zinc-800 bg-zinc-900/60 text-zinc-400 hover:border-zinc-700 hover:text-zinc-200"
                }`}
              >
                {idx === QUICK_PROMPTS.length - 1 ? "Refusal test" : `Sample ${idx + 1}`}
              </button>
            ))}
          </div>

          <div className="flex items-center gap-4 text-[11px] text-zinc-400">
            <label className="flex cursor-pointer items-center gap-1.5">
              <input
                type="checkbox"
                checked={enableRerank}
                onChange={(e) => setEnableRerank(e.target.checked)}
                className="accent-emerald-500"
              />
              Rerank
            </label>
            <label className="flex cursor-pointer items-center gap-1.5">
              <input
                type="checkbox"
                checked={enableSelfCorrection}
                onChange={(e) => setEnableSelfCorrection(e.target.checked)}
                className="accent-emerald-500"
              />
              Self-correction
            </label>
          </div>
        </div>
      </form>

      {error && (
        <div className="flex items-center gap-2 rounded-xl border border-red-500/30 bg-red-500/10 px-4 py-3 text-xs text-red-200">
          <AlertTriangle className="h-4 w-4 shrink-0" />
          {error}
        </div>
      )}

      {result && (
        <div className="grid gap-5 lg:grid-cols-3">
          {/* Answer & Citations */}
          <div className="space-y-4 lg:col-span-2">
            <div className="rounded-2xl border border-zinc-800/90 bg-panel p-5">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  {result.verification.abstained ? (
                    <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-500/30 bg-amber-500/10 px-2.5 py-0.5 text-[11px] font-medium text-amber-300">
                      <AlertTriangle className="h-3 w-3" />
                      Guardrail Refusal
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 text-[11px] font-medium text-emerald-300">
                      <CheckCircle2 className="h-3 w-3" />
                      Grounded Response
                    </span>
                  )}
                  <span className="rounded-full border border-zinc-800 bg-zinc-900 px-2 py-0.5 font-mono text-[10px] text-zinc-400">
                    {result.mode} &middot; {result.provider}
                  </span>
                  {result.verification.retried && (
                    <span className="rounded-full border border-sky-500/30 bg-sky-500/10 px-2 py-0.5 font-mono text-[10px] text-sky-300">
                      self-corrected
                    </span>
                  )}
                </div>

                <button
                  type="button"
                  onClick={() => onInspectTrace(result.trace_id)}
                  className="inline-flex items-center gap-1 font-mono text-[11px] text-emerald-400 hover:text-emerald-300"
                >
                  Inspect trace {result.trace_id}
                  <ArrowRight className="h-3 w-3" />
                </button>
              </div>

              <div className="whitespace-pre-wrap text-sm leading-relaxed text-zinc-100">
                {result.answer}
              </div>

              {result.subqueries.length > 1 && (
                <div className="mt-4 rounded-xl border border-zinc-800/80 bg-canvas/60 p-3">
                  <p className="mb-1.5 font-mono text-[10px] uppercase tracking-wider text-zinc-500">
                    Query Decomposition
                  </p>
                  <div className="flex flex-wrap gap-1.5">
                    {result.subqueries.map((sq) => (
                      <span
                        key={sq}
                        className="rounded-lg border border-zinc-800 bg-zinc-900 px-2 py-1 text-xs text-zinc-300"
                      >
                        {sq}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>

            {result.citations.length > 0 && (
              <div className="rounded-2xl border border-zinc-800/90 bg-panel p-5">
                <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-zinc-400">
                  Cited Sources ({result.citations.length})
                </h3>
                <div className="grid gap-3 sm:grid-cols-2">
                  {result.citations.map((cit) => {
                    const selected = activeCitation === cit.label;
                    return (
                      <button
                        key={cit.label}
                        type="button"
                        onClick={() => setActiveCitation(selected ? null : cit.label)}
                        className={`rounded-xl border p-3.5 text-left transition ${
                          selected
                            ? "border-emerald-500/50 bg-emerald-500/5"
                            : "border-zinc-800 bg-canvas/70 hover:border-zinc-700"
                        }`}
                      >
                        <div className="mb-1.5 flex items-center justify-between gap-2">
                          <span className="rounded bg-emerald-500/15 px-1.5 py-0.5 font-mono text-[11px] font-semibold text-emerald-300">
                            [{cit.label}]
                          </span>
                          <span className="font-mono text-[10px] text-zinc-500">
                            score {cit.score.toFixed(3)}
                          </span>
                        </div>
                        <p className="text-xs font-medium text-zinc-200">
                          {cit.document_title}
                        </p>
                        <p className="mb-1.5 text-[11px] text-zinc-500">{cit.section}</p>
                        <p className="line-clamp-3 text-xs leading-relaxed text-zinc-400">
                          {cit.snippet}
                        </p>
                      </button>
                    );
                  })}
                </div>
              </div>
            )}
          </div>

          {/* Verification Scorecard & Mini Trace */}
          <div className="space-y-4">
            <div className="rounded-2xl border border-zinc-800/90 bg-panel p-5">
              <div className="mb-4 flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-zinc-400">
                <ShieldCheck className="h-4 w-4 text-emerald-400" />
                Verification Scorecard
              </div>
              <div className="space-y-3.5">
                <Meter
                  label="Faithfulness"
                  value={result.verification.faithfulness}
                  accent="bg-emerald-500"
                />
                <Meter
                  label="Citation Coverage"
                  value={result.verification.citation_coverage}
                  accent="bg-sky-400"
                />
                <Meter
                  label="Evidence Strength"
                  value={result.verification.evidence_strength}
                  accent={result.verification.abstained ? "bg-amber-400" : "bg-violet-400"}
                />
              </div>
              <div className="mt-4 grid grid-cols-2 gap-2.5 border-t border-zinc-800/80 pt-4 font-mono text-[11px]">
                <div className="rounded-lg bg-canvas px-3 py-2">
                  <div className="text-zinc-500">Latency</div>
                  <div className="text-sm font-semibold text-zinc-100">
                    {result.latency_ms.toFixed(2)} ms
                  </div>
                </div>
                <div className="rounded-lg bg-canvas px-3 py-2">
                  <div className="text-zinc-500">Est. Tokens</div>
                  <div className="text-sm font-semibold text-zinc-100">
                    {result.token_estimate}
                  </div>
                </div>
              </div>
              <ul className="mt-3 space-y-1 text-[11px] text-zinc-400">
                {result.verification.notes.map((n) => (
                  <li key={n}>&bull; {n}</li>
                ))}
              </ul>
            </div>

            <div className="rounded-2xl border border-zinc-800/90 bg-panel p-5">
              <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-zinc-400">
                Pipeline Spans ({result.spans.length})
              </h3>
              <div className="space-y-2">
                {result.spans.slice(1).map((sp) => {
                  const pct = Math.max(
                    6,
                    Math.min(100, (sp.duration_ms / Math.max(result.latency_ms, 0.1)) * 100)
                  );
                  return (
                    <div key={sp.span_id} className="space-y-1">
                      <div className="flex items-center justify-between font-mono text-[10px]">
                        <span className="truncate text-zinc-300">{sp.name}</span>
                        <span className="text-zinc-500">{sp.duration_ms.toFixed(2)} ms</span>
                      </div>
                      <div className="h-1.5 overflow-hidden rounded-full bg-zinc-800">
                        <div
                          className={`h-full rounded-full ${
                            sp.status === "warn" ? "bg-amber-400" : "bg-sky-400"
                          }`}
                          style={{ width: `${pct}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
