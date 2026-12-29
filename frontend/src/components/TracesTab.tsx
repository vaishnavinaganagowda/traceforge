"use client";

import { useEffect, useState } from "react";
import { Activity, AlertTriangle, CheckCircle2, RefreshCw } from "lucide-react";
import { api } from "@/lib/api";
import type { SpanItem, TraceDetail, TraceSummary } from "@/lib/types";

const SPAN_COLORS: Record<SpanItem["kind"], string> = {
  agent: "bg-emerald-500/80",
  retriever: "bg-sky-500/85",
  reranker: "bg-violet-500/85",
  llm: "bg-indigo-500/85",
  guardrail: "bg-amber-400/90",
  tool: "bg-cyan-400/90",
};

interface TracesTabProps {
  selectedTraceId: string | null;
  onSelectTrace: (traceId: string) => void;
  refreshSignal: number;
}

export function TracesTab({
  selectedTraceId,
  onSelectTrace,
  refreshSignal,
}: TracesTabProps) {
  const [traces, setTraces] = useState<TraceSummary[]>([]);
  const [detail, setDetail] = useState<TraceDetail | null>(null);
  const [activeSpan, setActiveSpan] = useState<SpanItem | null>(null);
  const [loadingList, setLoadingList] = useState(false);

  async function loadList() {
    setLoadingList(true);
    try {
      const items = await api.listTraces(40);
      setTraces(items);
      if (!selectedTraceId && items.length > 0) {
        onSelectTrace(items[0].trace_id);
      }
    } finally {
      setLoadingList(false);
    }
  }

  useEffect(() => {
    void loadList();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [refreshSignal]);

  useEffect(() => {
    if (!selectedTraceId) return;
    let cancelled = false;
    api
      .getTrace(selectedTraceId)
      .then((res) => {
        if (!cancelled) {
          setDetail(res);
          setActiveSpan(res.spans[0] || null);
        }
      })
      .catch(() => {
        if (!cancelled) setDetail(null);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedTraceId]);

  const totalDuration = Math.max(detail?.latency_ms || 1, 0.2);

  return (
    <div className="grid gap-5 lg:grid-cols-12">
      {/* Trace list */}
      <div className="rounded-2xl border border-zinc-800/90 bg-panel p-4 lg:col-span-4">
        <div className="mb-3 flex items-center justify-between">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-zinc-400">
            <Activity className="h-3.5 w-3.5 text-emerald-400" />
            Recent Traces ({traces.length})
          </div>
          <button
            type="button"
            onClick={() => void loadList()}
            className="rounded-lg border border-zinc-800 bg-zinc-900 p-1.5 text-zinc-400 hover:text-zinc-200"
            aria-label="Refresh traces"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loadingList ? "animate-spin" : ""}`} />
          </button>
        </div>

        <div className="max-h-[580px] space-y-2 overflow-y-auto pr-1">
          {traces.map((t) => {
            const active = t.trace_id === selectedTraceId;
            return (
              <button
                key={t.trace_id}
                type="button"
                onClick={() => onSelectTrace(t.trace_id)}
                className={`w-full rounded-xl border p-3 text-left transition ${
                  active
                    ? "border-emerald-500/50 bg-emerald-500/10"
                    : "border-zinc-800/80 bg-canvas/60 hover:border-zinc-700"
                }`}
              >
                <div className="mb-1 flex items-center justify-between gap-2 font-mono text-[10px]">
                  <span className="text-zinc-400">{t.trace_id}</span>
                  <span
                    className={`rounded px-1.5 py-0.5 ${
                      t.abstained
                        ? "bg-amber-500/15 text-amber-300"
                        : "bg-emerald-500/15 text-emerald-300"
                    }`}
                  >
                    {t.abstained ? "abstained" : `faith ${(t.faithfulness * 100).toFixed(0)}%`}
                  </span>
                </div>
                <p className="line-clamp-2 text-xs font-medium text-zinc-100">{t.query}</p>
                <div className="mt-1.5 flex items-center justify-between font-mono text-[10px] text-zinc-500">
                  <span>
                    {t.mode} &middot; {t.span_count} spans
                  </span>
                  <span>{t.latency_ms.toFixed(2)} ms</span>
                </div>
              </button>
            );
          })}
          {traces.length === 0 && (
            <p className="py-10 text-center text-xs text-zinc-500">
              No traces yet. Run a query in the Playground.
            </p>
          )}
        </div>
      </div>

      {/* Waterfall inspector */}
      <div className="space-y-4 lg:col-span-8">
        {detail ? (
          <>
            <div className="rounded-2xl border border-zinc-800/90 bg-panel p-5">
              <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  {detail.abstained ? (
                    <AlertTriangle className="h-4 w-4 text-amber-400" />
                  ) : (
                    <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                  )}
                  <span className="font-mono text-xs text-zinc-300">{detail.trace_id}</span>
                </div>
                <div className="flex items-center gap-2 font-mono text-[11px] text-zinc-400">
                  <span>{detail.latency_ms.toFixed(2)} ms</span>
                  <span>&middot;</span>
                  <span>{detail.token_estimate} est. tokens</span>
                  <span>&middot;</span>
                  <span>{detail.mode}</span>
                </div>
              </div>
              <p className="text-sm font-medium text-white">{detail.query}</p>
            </div>

            <div className="rounded-2xl border border-zinc-800/90 bg-panel p-5">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                  Execution Waterfall
                </h3>
                <div className="flex flex-wrap gap-2 font-mono text-[10px] text-zinc-400">
                  {Object.entries(SPAN_COLORS).map(([kind, cls]) => (
                    <span key={kind} className="inline-flex items-center gap-1">
                      <span className={`h-2 w-2 rounded-full ${cls}`} />
                      {kind}
                    </span>
                  ))}
                </div>
              </div>

              <div className="space-y-2">
                {detail.spans.map((sp) => {
                  const leftPct = Math.min(95, (sp.start_ms / totalDuration) * 100);
                  const widthPct = Math.max(
                    3,
                    Math.min(100 - leftPct, (sp.duration_ms / totalDuration) * 100)
                  );
                  const selected = activeSpan?.span_id === sp.span_id;
                  return (
                    <button
                      key={sp.span_id}
                      type="button"
                      onClick={() => setActiveSpan(sp)}
                      className={`grid w-full grid-cols-12 items-center gap-3 rounded-xl border px-3 py-2 text-left transition ${
                        selected
                          ? "border-emerald-500/40 bg-emerald-500/5"
                          : "border-zinc-800/70 bg-canvas/60 hover:border-zinc-700"
                      }`}
                    >
                      <div className="col-span-5 flex items-center gap-2 truncate sm:col-span-4">
                        <span
                          className={`h-2 w-2 shrink-0 rounded-full ${
                            SPAN_COLORS[sp.kind] || "bg-zinc-500"
                          }`}
                        />
                        <span
                          className={`truncate font-mono text-[11px] ${
                            sp.parent_span_id ? "text-zinc-300" : "font-semibold text-white"
                          }`}
                        >
                          {sp.parent_span_id ? `  ${sp.name}` : sp.name}
                        </span>
                      </div>
                      <div className="col-span-5 sm:col-span-6">
                        <div className="relative h-3 w-full overflow-hidden rounded-full bg-zinc-900">
                          <div
                            className={`absolute top-0 h-full rounded-full ${
                              sp.status === "warn"
                                ? "bg-amber-400"
                                : SPAN_COLORS[sp.kind] || "bg-sky-500"
                            }`}
                            style={{ left: `${leftPct}%`, width: `${widthPct}%` }}
                          />
                        </div>
                      </div>
                      <div className="col-span-2 text-right font-mono text-[10px] text-zinc-400">
                        {sp.duration_ms.toFixed(2)} ms
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>

            {activeSpan && (
              <div className="rounded-2xl border border-zinc-800/90 bg-panel p-5">
                <div className="mb-2 flex items-center justify-between">
                  <span className="font-mono text-xs font-semibold text-emerald-300">
                    {activeSpan.name}
                  </span>
                  <span className="rounded bg-zinc-900 px-2 py-0.5 font-mono text-[10px] text-zinc-400">
                    kind={activeSpan.kind} &middot; status={activeSpan.status}
                  </span>
                </div>
                <pre className="overflow-x-auto rounded-xl border border-zinc-800 bg-canvas p-3 font-mono text-[11px] leading-relaxed text-zinc-300">
                  {JSON.stringify(activeSpan.attributes, null, 2)}
                </pre>
              </div>
            )}
          </>
        ) : (
          <div className="flex h-64 items-center justify-center rounded-2xl border border-zinc-800/90 bg-panel text-xs text-zinc-500">
            Select a trace on the left to inspect its execution waterfall.
          </div>
        )}
      </div>
    </div>
  );
}
