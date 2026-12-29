"use client";

import { useEffect, useState } from "react";
import { BookOpen, FilePlus2, Loader2, Trash2 } from "lucide-react";
import { api } from "@/lib/api";
import type { ChunkItem, DocumentSummary } from "@/lib/types";

interface CorpusTabProps {
  onCorpusChange: () => void;
}

export function CorpusTab({ onCorpusChange }: CorpusTabProps) {
  const [docs, setDocs] = useState<DocumentSummary[]>([]);
  const [selectedDocId, setSelectedDocId] = useState<string | null>(null);
  const [chunks, setChunks] = useState<ChunkItem[]>([]);
  const [title, setTitle] = useState("");
  const [tags, setTags] = useState("notes, engineering");
  const [content, setContent] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function loadDocs() {
    const items = await api.listDocuments();
    setDocs(items);
    if (!selectedDocId && items.length > 0) {
      setSelectedDocId(items[0].id);
    }
  }

  useEffect(() => {
    void loadDocs();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!selectedDocId) return;
    api
      .getDocumentChunks(selectedDocId)
      .then(setChunks)
      .catch(() => setChunks([]));
  }, [selectedDocId]);

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    if (!title.trim() || content.trim().length < 20) return;
    setSaving(true);
    setError(null);
    try {
      const created = await api.createDocument({
        title: title.trim(),
        content: content.trim(),
        tags: tags
          .split(",")
          .map((t) => t.trim())
          .filter(Boolean),
      });
      setTitle("");
      setContent("");
      await loadDocs();
      setSelectedDocId(created.id);
      onCorpusChange();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to ingest document");
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete(docId: string) {
    await api.deleteDocument(docId);
    const updated = docs.filter((d) => d.id !== docId);
    setDocs(updated);
    if (selectedDocId === docId) {
      setSelectedDocId(updated[0]?.id || null);
      setChunks([]);
    }
    onCorpusChange();
  }

  return (
    <div className="grid gap-5 lg:grid-cols-12">
      {/* Ingest form */}
      <form
        onSubmit={handleCreate}
        className="space-y-3 rounded-2xl border border-zinc-800/90 bg-panel p-5 lg:col-span-5"
      >
        <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-zinc-400">
          <FilePlus2 className="h-4 w-4 text-emerald-400" />
          Ingest Markdown Document
        </div>
        <input
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="Document title (e.g. Raft Consensus Notes)"
          className="w-full rounded-xl border border-zinc-800 bg-canvas px-3 py-2 text-xs text-zinc-100 outline-none focus:border-emerald-500/50"
          required
        />
        <input
          value={tags}
          onChange={(e) => setTags(e.target.value)}
          placeholder="Comma-separated tags"
          className="w-full rounded-xl border border-zinc-800 bg-canvas px-3 py-2 text-xs text-zinc-100 outline-none focus:border-emerald-500/50"
        />
        <textarea
          value={content}
          onChange={(e) => setContent(e.target.value)}
          rows={6}
          placeholder={"# Heading\n\nPaste Markdown notes here. TraceForge automatically chunks by section with overlap and re-indexes BM25 + dense vectors."}
          className="w-full rounded-xl border border-zinc-800 bg-canvas px-3 py-2 font-mono text-xs text-zinc-100 outline-none focus:border-emerald-500/50"
          required
        />
        {error && <p className="text-xs text-red-300">{error}</p>}
        <button
          type="submit"
          disabled={saving}
          className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-emerald-500 px-4 py-2.5 text-xs font-semibold text-zinc-950 transition hover:bg-emerald-400 disabled:opacity-60"
        >
          {saving && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
          Chunk &amp; Index Document
        </button>

        <div className="border-t border-zinc-800/80 pt-4">
          <h3 className="mb-2.5 flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-zinc-400">
            <BookOpen className="h-3.5 w-3.5 text-sky-400" />
            Indexed Corpus ({docs.length})
          </h3>
          <div className="max-h-72 space-y-2 overflow-y-auto pr-1">
            {docs.map((d) => {
              const active = d.id === selectedDocId;
              return (
                <div
                  key={d.id}
                  onClick={() => setSelectedDocId(d.id)}
                  className={`flex cursor-pointer items-center justify-between gap-2 rounded-xl border p-3 transition ${
                    active
                      ? "border-sky-500/50 bg-sky-500/10"
                      : "border-zinc-800 bg-canvas/60 hover:border-zinc-700"
                  }`}
                >
                  <div className="min-w-0">
                    <p className="truncate text-xs font-medium text-white">{d.title}</p>
                    <p className="font-mono text-[10px] text-zinc-500">
                      {d.chunk_count} chunks &middot; {d.char_count} chars
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      void handleDelete(d.id);
                    }}
                    className="rounded-lg p-1.5 text-zinc-500 hover:bg-red-500/10 hover:text-red-300"
                    aria-label={`Delete ${d.title}`}
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              );
            })}
          </div>
        </div>
      </form>

      {/* Chunk inspector */}
      <div className="rounded-2xl border border-zinc-800/90 bg-panel p-5 lg:col-span-7">
        <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-zinc-400">
          Semantic Chunk Inspector ({chunks.length} chunks)
        </h3>
        <div className="max-h-[640px] space-y-3 overflow-y-auto pr-1">
          {chunks.map((c) => (
            <div
              key={c.id}
              className="rounded-xl border border-zinc-800/80 bg-canvas/70 p-4"
            >
              <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2 font-mono text-[10px]">
                <span className="text-sky-300">{c.id}</span>
                <span className="rounded bg-zinc-900 px-2 py-0.5 text-zinc-400">
                  § {c.section} &middot; ~{c.token_estimate} tok
                </span>
              </div>
              <p className="whitespace-pre-wrap text-xs leading-relaxed text-zinc-300">
                {c.content}
              </p>
            </div>
          ))}
          {chunks.length === 0 && (
            <p className="py-12 text-center text-xs text-zinc-500">
              Select a document to inspect its generated chunks.
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
