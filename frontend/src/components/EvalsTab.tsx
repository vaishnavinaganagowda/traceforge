"use client";

import { useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, Gauge, Loader2, Play } from "lucide-react";
import { api } from "@/lib/api";
import type { EvalRunResponse, EvalRunSummary, RetrievalMode } from "@/lib/types";

interface EvalsTabProps {
  onEvalComplete: () => void;
}

const METRIC_LABELS: Array<{ key: keyof EvalRunSummary["metrics"]; label: string; color: string }> = [
  { key: "context_recall", label: "Recall@4", color: "bg-sky-400" },
  { key: "mrr", label: "MRR", color: "bg-indigo-400" },
  { key: "faithfulness", label: "Faithfulness", color: "bg-emerald-400" },
  { key: "relevance", label: "Relevance", color: "bg-violet-400" },
  { key: "citation_accuracy", label: "Citation Acc", color: "bg-cyan-400" },
  { key: "refusal_accuracy", label: "Refusal Acc", color: "bg-amber-400" },
];

export function EvalsTab({ onEvalComplete }: EvalsTabProps) {
  const [runs, setRuns] = useState<EvalRunSummary[]>([]);
  const [selectedRun, setSelectedRun] = useState<EvalRunResponse | null>(null);
  const [mode, setMode] = useState<RetrievalMode>("hybrid");
  const [name, setName] = useState("experiment-hybrid");
  const [enableRerank, setEnableRerank] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function refreshRuns(selectId?: string) {
    try {
      const list = await api.listEvalRuns();
      setRuns(list);
      const target = selectId || selectedRun?.run_id || list[0]?.run_id;
      if (target) {
        setSelectedRun(await api.getEvalRun(target));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load eval runs");
    }
  }

  useEffect(() => {
    void refreshRuns();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function handleRunEval(e: React.FormEvent) {
    e.preventDefault();
    setRunning(true);
    setError(null);
    try {
      const res = await api.triggerEvalRun({
        name: name.trim() || `eval-${mode}`,
        mode,
        top_k: 4,
        enable_rerank: enableRerank,
        enable_self_correction: true,
        baseline_run_id: runs[0]?.run_id,
      });
      await refreshRuns(res.run_id);
      onEvalComplete();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Eval execution failed");
    } finally {
      setRunning(false);
    }
  }

  return (
    <div className="space-y-6">
      {/* Run composer */}
      <form
        onSubmit={handleRunEval}
        className="flex flex-col gap-3 rounded-2xl border border-zinc-800/90 bg-panel p-5 lg:flex-row lg:items-end lg:justify-between"
      >
        <div className="flex flex-1 flex-wrap items-end gap-3">
          <div className="min-w-[180px] flex-1">
            <label className="mb-1 block text-[11px] text-zinc-400">Run Name</label>
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="w-full rounded-xl border border-zinc-800 bg-canvas px-3 py-2 text-xs text-zinc-100 outline-none focus:border-emerald-500/50"
            />
          </div>
          <div>
            <label className="mb-1 block text-[11px] text-zinc-400">Retriever Mode</label>
            <select
              value={mode}
              onChange={(e) => {
                const next = e.target.value as RetrievalMode;
                setMode(next);
                setName(`experiment-${next}`);
              }}
              className="rounded-xl border border-zinc-800 bg-canvas px-3 py-2 font-mono text-xs text-zinc-200 outline-none"
            >
              <option value="hybrid">hybrid (RRF)</option>
              <option value="bm25">bm25 (sparse)</option>
              <option value="dense">dense (semantic)</option>
            </select>
          </div>
          <label className="flex cursor-pointer items-center gap-2 rounded-xl border border-zinc-800 bg-canvas px-3 py-2 text-xs text-zinc-300">
            <input
              type="checkbox"
              checked={enableRerank}
              onChange={(e) => setEnableRerank(e.target.checked)}
              className="accent-emerald-500"
            />
            Rerank
          </label>
        </div>

        <button
          type="submit"
          disabled={running}
          className="inline-flex items-center justify-center gap-2 rounded-xl bg-emerald-500 px-5 py-2 text-xs font-semibold text-zinc-950 transition hover:bg-emerald-400 disabled:opacity-60"
        >
          {running ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Play className="h-3.5 w-3.5" />}
          Run Golden Suite
        </button>
      </form>

      {error && (
        <div className="rounded-xl border border-red-500/30 bg-red-500/10 px-4 py-3 text-xs text-red-200">
          {error}
        </div>
      )}

      {selectedRun && (
        <>
          {/* Headline KPIs */}
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-2xl border border-zinc-800/90 bg-panel p-4">
              <div className="text-[11px] text-zinc-500">Overall Score</div>
              <div className="mt-1 font-mono text-2xl font-bold text-emerald-400">
                {(selectedRun.metrics.overall_score * 100).toFixed(1)}%
              </div>
              <div className="mt-1 font-mono text-[10px] text-zinc-500">
                {selectedRun.mode} &middot; top_k={selectedRun.top_k}
              </div>
            </div>
            <div className="rounded-2xl border border-zinc-800/90 bg-panel p-4">
              <div className="text-[11px] text-zinc-500">Pass Rate</div>
              <div className="mt-1 font-mono text-2xl font-bold text-white">
                {(selectedRun.metrics.pass_rate * 100).toFixed(0)}%
              </div>
              <div className="mt-1 font-mono text-[10px] text-zinc-500">
                {selectedRun.dataset_size} golden test cases
              </div>
            </div>
            <div className="rounded-2xl border border-zinc-800/90 bg-panel p-4">
              <div className="text-[11px] text-zinc-500">P50 / P95 Latency</div>
              <div className="mt-1 font-mono text-2xl font-bold text-sky-400">
                {selectedRun.metrics.latency_p95_ms.toFixed(2)} ms
              </div>
              <div className="mt-1 font-mono text-[10px] text-zinc-500">
                p50 {selectedRun.metrics.latency_p50_ms.toFixed(2)} ms
              </div>
            </div>
            <div className="rounded-2xl border border-zinc-800/90 bg-panel p-4">
              <div className="text-[11px] text-zinc-500">Regression Gate</div>
              <div className="mt-1.5 flex items-center gap-1.5">
                {selectedRun.diff?.regressed ? (
                  <>
                    <AlertTriangle className="h-5 w-5 text-red-400" />
                    <span className="font-mono text-lg font-bold text-red-400">REGRESSED</span>
                  </>
                ) : (
                  <>
                    <CheckCircle2 className="h-5 w-5 text-emerald-400" />
                    <span className="font-mono text-lg font-bold text-emerald-400">PASS</span>
                  </>
                )}
              </div>
              <div className="mt-1 font-mono text-[10px] text-zinc-500">
                {selectedRun.diff
                  ? `vs ${selectedRun.diff.baseline_run_id} (${(selectedRun.diff.deltas.overall_score >= 0 ? "+" : "")}${(selectedRun.diff.deltas.overall_score * 100).toFixed(1)}%)`
                  : "baseline run"}
              </div>
            </div>
          </div>

          <div className="grid gap-5 lg:grid-cols-12">
            {/* Run history */}
            <div className="rounded-2xl border border-zinc-800/90 bg-panel p-4 lg:col-span-4">
              <h3 className="mb-3 flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-zinc-400">
                <Gauge className="h-3.5 w-3.5 text-emerald-400" />
                Eval History ({runs.length})
              </h3>
              <div className="space-y-2">
                {runs.map((r) => {
                  const active = r.run_id === selectedRun.run_id;
                  return (
                    <button
                      key={r.run_id}
                      type="button"
                      onClick={() => void refreshRuns(r.run_id)}
                      className={`w-full rounded-xl border p-3 text-left transition ${
                        active
                          ? "border-emerald-500/50 bg-emerald-500/10"
                          : "border-zinc-800/80 bg-canvas/60 hover:border-zinc-700"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="truncate text-xs font-medium text-white">{r.name}</span>
                        <span className="font-mono text-xs font-semibold text-emerald-300">
                          {(r.metrics.overall_score * 100).toFixed(1)}%
                        </span>
                      </div>
                      <div className="mt-1 flex items-center justify-between font-mono text-[10px] text-zinc-500">
                        <span>{r.mode}</span>
                        <span>pass {(r.metrics.pass_rate * 100).toFixed(0)}%</span>
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Metric bars */}
            <div className="rounded-2xl border border-zinc-800/90 bg-panel p-5 lg:col-span-8">
              <h3 className="mb-4 text-xs font-semibold uppercase tracking-wider text-zinc-400">
                Metric Breakdown &mdash; {selectedRun.name}
              </h3>
              <div className="space-y-3.5">
                {METRIC_LABELS.map(({ key, label, color }) => {
                  const val = selectedRun.metrics[key];
                  const delta = selectedRun.diff?.deltas[key];
                  return (
                    <div key={key} className="space-y-1">
                      <div className="flex items-center justify-between text-xs">
                        <span className="text-zinc-300">{label}</span>
                        <div className="flex items-center gap-2 font-mono">
                          {typeof delta === "number" && delta !== 0 && (
                            <span
                              className={`text-[10px] ${
                                delta > 0 ? "text-emerald-400" : "text-red-400"
                              }`}
                            >
                              {delta > 0 ? "+" : ""}
                              {(delta * 100).toFixed(1)}%
                            </span>
                          )}
                          <span className="font-semibold text-white">
                            {(val * 100).toFixed(1)}%
                          </span>
                        </div>
                      </div>
                      <div className="h-2 overflow-hidden rounded-full bg-zinc-800">
                        <div
                          className={`h-full rounded-full transition-all duration-500 ${color}`}
                          style={{ width: `${Math.round(val * 100)}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          </div>

          {/* Per-case table */}
          <div className="overflow-hidden rounded-2xl border border-zinc-800/90 bg-panel">
            <div className="border-b border-zinc-800/80 px-5 py-3 text-xs font-semibold uppercase tracking-wider text-zinc-400">
              Golden Dataset Case Matrix
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-zinc-800 bg-canvas/60 font-mono text-[10px] uppercase text-zinc-500">
                  <tr>
                    <th className="px-4 py-2.5">ID</th>
                    <th className="px-4 py-2.5">Category</th>
                    <th className="px-4 py-2.5">Question</th>
                    <th className="px-4 py-2.5">Recall</th>
                    <th className="px-4 py-2.5">Faith</th>
                    <th className="px-4 py-2.5">Rel</th>
                    <th className="px-4 py-2.5">Latency</th>
                    <th className="px-4 py-2.5">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-zinc-800/60">
                  {selectedRun.cases.map((c) => (
                    <tr key={c.case_id} className="hover:bg-zinc-900/40">
                      <td className="whitespace-nowrap px-4 py-2.5 font-mono text-zinc-300">
                        {c.case_id}
                      </td>
                      <td className="whitespace-nowrap px-4 py-2.5">
                        <span className="rounded bg-zinc-900 px-1.5 py-0.5 font-mono text-[10px] text-zinc-400">
                          {c.category}
                        </span>
                      </td>
                      <td className="max-w-xs truncate px-4 py-2.5 text-zinc-200">
                        {c.question}
                      </td>
                      <td className="px-4 py-2.5 font-mono text-zinc-300">
                        {(c.context_recall * 100).toFixed(0)}%
                      </td>
                      <td className="px-4 py-2.5 font-mono text-zinc-300">
                        {(c.faithfulness * 100).toFixed(0)}%
                      </td>
                      <td className="px-4 py-2.5 font-mono text-zinc-300">
                        {(c.relevance * 100).toFixed(0)}%
                      </td>
                      <td className="whitespace-nowrap px-4 py-2.5 font-mono text-zinc-400">
                        {c.latency_ms.toFixed(2)} ms
                      </td>
                      <td className="whitespace-nowrap px-4 py-2.5">
                        <span
                          className={`rounded-full px-2 py-0.5 font-mono text-[10px] ${
                            c.passed
                              ? "bg-emerald-500/15 text-emerald-300"
                              : "bg-red-500/15 text-red-300"
                          }`}
                        >
                          {c.passed ? (c.should_abstain ? "REFUSED OK" : "PASS") : "FAIL"}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
