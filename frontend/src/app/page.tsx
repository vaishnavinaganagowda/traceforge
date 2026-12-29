"use client";

import { useCallback, useEffect, useState } from "react";
import { Terminal } from "lucide-react";
import { CorpusTab } from "@/components/CorpusTab";
import { EvalsTab } from "@/components/EvalsTab";
import { Header, type TabKey } from "@/components/Header";
import { PlaygroundTab } from "@/components/PlaygroundTab";
import { RetrievalLabTab } from "@/components/RetrievalLabTab";
import { TracesTab } from "@/components/TracesTab";
import { api } from "@/lib/api";
import type { HealthResponse } from "@/lib/types";

export default function HomePage() {
  const [activeTab, setActiveTab] = useState<TabKey>("playground");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [offline, setOffline] = useState(false);
  const [selectedTraceId, setSelectedTraceId] = useState<string | null>(null);
  const [traceRefresh, setTraceRefresh] = useState(0);

  const loadHealth = useCallback(async () => {
    try {
      const h = await api.health();
      setHealth(h);
      setOffline(false);
    } catch {
      setOffline(true);
    }
  }, []);

  useEffect(() => {
    void loadHealth();
  }, [loadHealth]);

  function handleInspectTrace(traceId: string) {
    setSelectedTraceId(traceId);
    setActiveTab("traces");
  }

  return (
    <div className="flex min-h-screen flex-col">
      <Header
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        health={health}
        offline={offline}
      />

      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6">
        {offline && (
          <div className="mb-6 flex flex-col gap-2 rounded-2xl border border-amber-500/30 bg-amber-500/10 p-4 text-xs text-amber-200 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-start gap-2.5">
              <Terminal className="mt-0.5 h-4 w-4 shrink-0" />
              <div>
                <p className="font-semibold">Backend API not reachable at localhost:8000</p>
                <p className="mt-0.5 text-amber-200/80">
                  Start the stack with{" "}
                  <code className="rounded bg-black/30 px-1.5 py-0.5 font-mono">
                    make dev-backend
                  </code>{" "}
                  or{" "}
                  <code className="rounded bg-black/30 px-1.5 py-0.5 font-mono">
                    docker compose up --build
                  </code>
                  .
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => void loadHealth()}
              className="shrink-0 rounded-lg border border-amber-400/40 bg-amber-500/20 px-3 py-1.5 font-medium hover:bg-amber-500/30"
            >
              Retry connection
            </button>
          </div>
        )}

        {activeTab === "playground" && (
          <PlaygroundTab
            onInspectTrace={handleInspectTrace}
            onQueryComplete={() => {
              setTraceRefresh((n) => n + 1);
              void loadHealth();
            }}
          />
        )}
        {activeTab === "retrieval" && <RetrievalLabTab />}
        {activeTab === "traces" && (
          <TracesTab
            selectedTraceId={selectedTraceId}
            onSelectTrace={setSelectedTraceId}
            refreshSignal={traceRefresh}
          />
        )}
        {activeTab === "evals" && (
          <EvalsTab
            onEvalComplete={() => {
              void loadHealth();
            }}
          />
        )}
        {activeTab === "corpus" && (
          <CorpusTab
            onCorpusChange={() => {
              void loadHealth();
            }}
          />
        )}
      </main>

      <footer className="border-t border-zinc-800/70 py-4 text-center font-mono text-[11px] text-zinc-500">
        TraceForge &middot; FastAPI &middot; Next.js 15 &middot; Hybrid BM25 + Dense RRF &middot; Stdio MCP Server &middot; Automated Eval Gate
      </footer>
    </div>
  );
}
