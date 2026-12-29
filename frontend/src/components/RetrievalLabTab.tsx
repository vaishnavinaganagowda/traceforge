"use client";

import { useState } from "react";
import { Loader2, Search } from "lucide-react";
import { api } from "@/lib/api";
import type { RetrievalCompareResponse, RetrievedChunk } from "@/lib/types";

const SAMPLE_QUERIES = [
  "event-driven consumers scaling down to zero pods",
  "HTTP 429 fail-closed Lua atomic Redis",
  "INCLUDE covering index visibility map heap fetches",
];

function Column({
  title,
  subtitle,
  latencyMs,
  accent,
  chunks,
}: {
  title: string;
  subtitle: string;
  latencyMs: number;
  accent: string;
  chunks: RetrievedChunk[];
}) {
  return (
    <div className="flex flex-col rounded-2xl border border-zinc-800/90 bg-panel p-4">
      <div className="mb-3 flex items-start justify-between gap-2 border-b border-zinc-800/80 pb-3">
        <div>
          <h3 className={`text-sm font-semibold ${accent}`}>{title}</h3>
          <p className="text-[11px] text-zinc-500">{subtitle}</p>
        </div>
        <span className="rounded-md bg-zinc-900 px-2 py-0.5 font-mono text-[10px] text-zinc-400">
          {latencyMs.toFixed(2)} ms
        </span>
      </div>

      <div className="space-y-2.5">
        {chunks.map((c) => (
          <div
            key={c.chunk_id}
            className="rounded-xl border border-zinc-800/80 bg-canvas/70 p-3"
          >
            <div className="mb-1 flex items-center justify-between gap-2">
              <span className="font-mono text-[11px] font-semibold text-zinc-200">
                #{c.rank} &middot; {c.document_id}
              </span>
              <span className="font-mono text-[10px] text-zinc-400">
                {c.score.toFixed(3)}
              </span>
            </div>
            <p className="mb-1.5 text-[11px] text-zinc-500">{c.section}</p>
            <p className="line-clamp-3 text-xs leading-relaxed text-zinc-300">
              {c.content}
            </p>
            <div className="mt-2 flex flex-wrap gap-1.5 font-mono text-[10px] text-zinc-500">
              <span className="rounded bg-zinc-900 px-1.5 py-0.5">
                bm25 #{c.bm25_rank ?? "-"}
              </span>
              <span className="rounded bg-zinc-900 px-1.5 py-0.5">
                dense #{c.dense_rank ?? "-"}
              </span>
              <span className="rounded bg-zinc-900 px-1.5 py-0.5">
                rrf {c.rrf_score.toFixed(4)}
              </span>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export function RetrievalLabTab() {
  const [query, setQuery] = useState(SAMPLE_QUERIES[0]);
  const [topK, setTopK] = useState(5);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [data, setData] = useState<RetrievalCompareResponse | null>(null);

  async function runCompare(e?: React.FormEvent, override?: string) {
    e?.preventDefault();
    const target = (override ?? query).trim();
    if (!target) return;
    if (override) setQuery(override);
    setLoading(true);
    setError(null);
    try {
      setData(await api.compareRetrieval(target, topK));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Comparison failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      <form
        onSubmit={runCompare}
        className="rounded-2xl border border-zinc-800/90 bg-panel p-5"
      >
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-semibold text-white">
              Retrieval Lab &mdash; BM25 vs Dense vs Hybrid RRF
            </h2>
            <p className="text-xs text-zinc-400">
              Inspect exact lexical ranking, semantic cosine similarity, and Reciprocal Rank Fusion side-by-side.
            </p>
          </div>
          <select
            value={topK}
            onChange={(e) => setTopK(Number(e.target.value))}
            className="rounded-lg border border-zinc-800 bg-zinc-900 px-2.5 py-1.5 font-mono text-[11px] text-zinc-300 outline-none"
          >
            {[3, 5, 8].map((k) => (
              <option key={k} value={k}>
                top_k={k}
              </option>
            ))}
          </select>
        </div>

        <div className="flex flex-col gap-3 sm:flex-row">
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            className="flex-1 rounded-xl border border-zinc-800 bg-canvas px-4 py-2.5 text-sm text-zinc-100 outline-none focus:border-sky-500/50"
            placeholder="Compare lexical vs semantic recall..."
          />
          <button
            type="submit"
            disabled={loading}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-sky-500 px-5 py-2.5 text-sm font-semibold text-zinc-950 transition hover:bg-sky-400 disabled:opacity-60"
          >
            {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Search className="h-4 w-4" />}
            Compare
          </button>
        </div>

        <div className="mt-3 flex flex-wrap gap-1.5">
          {SAMPLE_QUERIES.map((sq) => (
            <button
              key={sq}
              type="button"
              onClick={() => runCompare(undefined, sq)}
              className="rounded-full border border-zinc-800 bg-zinc-900/70 px-2.5 py-1 text-[11px] text-zinc-400 hover:text-zinc-200"
            >
              {sq}
            </button>
          ))}
        </div>
      </form>

      {error && (
        <div className="rounded-xl border border-red-500/30 bg-red-500/10 px-4 py-3 text-xs text-red-200">
          {error}
        </div>
      )}

      {data && (
        <>
          <div className="grid gap-3 sm:grid-cols-3">
            <div className="rounded-xl border border-zinc-800 bg-panel px-4 py-3">
              <div className="text-[11px] text-zinc-500">BM25 &cap; Dense Overlap</div>
              <div className="font-mono text-xl font-semibold text-white">
                {data.overlap_bm25_dense} / {data.top_k}
              </div>
            </div>
            <div className="rounded-xl border border-zinc-800 bg-panel px-4 py-3">
              <div className="text-[11px] text-zinc-500">Hybrid Top-3 Promotions</div>
              <div className="font-mono text-xl font-semibold text-emerald-400">
                {data.unique_hybrid_promotions}
              </div>
            </div>
            <div className="rounded-xl border border-zinc-800 bg-panel px-4 py-3">
              <div className="text-[11px] text-zinc-500">Total Hybrid Latency</div>
              <div className="font-mono text-xl font-semibold text-sky-400">
                {data.latencies_ms.hybrid?.toFixed(2)} ms
              </div>
            </div>
          </div>

          <div className="grid gap-4 lg:grid-cols-3">
            <Column
              title="BM25 (Sparse)"
              subtitle="Okapi TF-IDF lexical match"
              latencyMs={data.latencies_ms.bm25 || 0}
              accent="text-amber-300"
              chunks={data.bm25}
            />
            <Column
              title="Dense (Semantic)"
              subtitle="Cosine similarity on 384-d vectors"
              latencyMs={data.latencies_ms.dense || 0}
              accent="text-sky-300"
              chunks={data.dense}
            />
            <Column
              title="Hybrid (RRF + Rerank)"
              subtitle="Reciprocal Rank Fusion (k=60)"
              latencyMs={data.latencies_ms.hybrid || 0}
              accent="text-emerald-300"
              chunks={data.hybrid}
            />
          </div>
        </>
      )}
    </div>
  );
}
