"use client";

import { Activity, BookOpen, FlaskConical, Gauge, Layers, Sparkles } from "lucide-react";
import type { HealthResponse } from "@/lib/types";

export type TabKey = "playground" | "retrieval" | "traces" | "evals" | "corpus";

interface HeaderProps {
  activeTab: TabKey;
  onSelectTab: (tab: TabKey) => void;
  health: HealthResponse | null;
  offline: boolean;
}

const TABS: Array<{ key: TabKey; label: string; icon: typeof Sparkles }> = [
  { key: "playground", label: "Playground", icon: Sparkles },
  { key: "retrieval", label: "Retrieval Lab", icon: Layers },
  { key: "traces", label: "Traces", icon: Activity },
  { key: "evals", label: "Evals", icon: Gauge },
  { key: "corpus", label: "Corpus", icon: BookOpen },
];

export function Header({ activeTab, onSelectTab, health, offline }: HeaderProps) {
  return (
    <header className="sticky top-0 z-30 border-b border-zinc-800/80 bg-canvas/85 backdrop-blur-xl">
      <div className="mx-auto flex max-w-7xl flex-col gap-3 px-4 py-3 sm:px-6 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl border border-emerald-500/30 bg-emerald-500/10 text-emerald-400">
            <FlaskConical className="h-4 w-4" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-sm font-semibold tracking-tight text-white">
                TraceForge
              </h1>
              <span className="rounded-full border border-zinc-700/80 bg-zinc-900 px-2 py-0.5 font-mono text-[10px] text-zinc-400">
                v{health?.version || "1.0.0"}
              </span>
            </div>
            <p className="text-xs text-zinc-400">
              Agentic RAG, Hybrid Retrieval &amp; Eval Studio
            </p>
          </div>
        </div>

        <nav className="flex items-center gap-1 overflow-x-auto rounded-xl border border-zinc-800/80 bg-panel p-1">
          {TABS.map(({ key, label, icon: Icon }) => {
            const active = activeTab === key;
            return (
              <button
                key={key}
                type="button"
                onClick={() => onSelectTab(key)}
                className={`flex shrink-0 items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                  active
                    ? "bg-zinc-800 text-white shadow-sm ring-1 ring-zinc-700/70"
                    : "text-zinc-400 hover:bg-zinc-900 hover:text-zinc-200"
                }`}
              >
                <Icon className={`h-3.5 w-3.5 ${active ? "text-emerald-400" : ""}`} />
                {label}
              </button>
            );
          })}
        </nav>

        <div className="hidden items-center gap-2.5 xl:flex">
          <div className="flex items-center gap-2 rounded-full border border-zinc-800 bg-panel px-3 py-1 font-mono text-[11px] text-zinc-300">
            <span
              className={`h-2 w-2 rounded-full ${
                offline ? "bg-amber-400" : "bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.7)]"
              }`}
            />
            {offline ? "API Offline" : `${health?.provider || "local"} mode`}
          </div>
          {health && (
            <div className="rounded-full border border-zinc-800 bg-panel px-3 py-1 font-mono text-[11px] text-zinc-400">
              {health.documents} docs &middot; {health.chunks} chunks
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
