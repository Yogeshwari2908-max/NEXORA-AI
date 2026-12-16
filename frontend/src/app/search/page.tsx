"use client";

import React, { Suspense, useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Clock, FileText, Loader2, Search, Trash2 } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { api } from "@/services/api";
import type { Collection, SearchHistoryItem, SearchResultItem } from "@/types";

function SearchContent() {
  const searchParams = useSearchParams();
  const initialQ = searchParams.get("q") || "";

  const [query, setQuery] = useState(initialQ);
  const [mode, setMode] = useState<"hybrid" | "semantic" | "fulltext">("hybrid");
  const [fileType, setFileType] = useState("");
  const [collectionId, setCollectionId] = useState("");
  const [minScore, setMinScore] = useState(0);

  const [collections, setCollections] = useState<Collection[]>([]);
  const [history, setHistory] = useState<SearchHistoryItem[]>([]);
  const [results, setResults] = useState<SearchResultItem[]>([]);
  const [searching, setSearching] = useState(false);
  const [hasSearched, setHasSearched] = useState(false);

  const loadMeta = useCallback(async () => {
    const [cols, hist] = await Promise.all([api.listCollections(), api.getSearchHistory()]);
    setCollections(cols);
    setHistory(hist);
  }, []);

  const executeSearch = useCallback(
    async (qOverride?: string) => {
      const qText = (qOverride ?? query).trim();
      if (!qText) return;
      setSearching(true);
      setHasSearched(true);
      try {
        const res = await api.hybridSearch({
          query: qText,
          mode,
          file_type: fileType || undefined,
          collection_id: collectionId || undefined,
          min_score: minScore,
          limit: 20,
        });
        setResults(res.results);
        loadMeta();
      } finally {
        setSearching(false);
      }
    },
    [query, mode, fileType, collectionId, minScore, loadMeta]
  );

  useEffect(() => {
    loadMeta();
    if (initialQ) {
      executeSearch(initialQ);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialQ]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Semantic & Hybrid Search</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Search by meaning and intent across every indexed document chunk.
        </p>
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          executeSearch();
        }}
        className="vault-card p-5 space-y-4"
      >
        <div className="flex flex-col sm:flex-row gap-3">
          <div className="relative flex-1">
            <Search className="h-4 w-4 absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder='e.g. "Methods used to predict future sales"'
              className="w-full rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 pl-10 pr-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-vault-violet"
            />
          </div>
          <button
            type="submit"
            disabled={searching || !query.trim()}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-vault-violet px-6 py-2.5 text-sm font-semibold text-white hover:bg-violet-600 disabled:opacity-50"
          >
            {searching && <Loader2 className="h-4 w-4 animate-spin" />}
            Search
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-3 text-xs">
          <select
            value={mode}
            onChange={(e) => setMode(e.target.value as "hybrid" | "semantic" | "fulltext")}
            className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 px-3 py-1.5"
          >
            <option value="hybrid">Hybrid (Vector + Full-Text)</option>
            <option value="semantic">Pure Semantic (Embeddings)</option>
            <option value="fulltext">Keyword / Full-Text</option>
          </select>

          <select
            value={fileType}
            onChange={(e) => setFileType(e.target.value)}
            className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 px-3 py-1.5"
          >
            <option value="">All Formats</option>
            <option value="pdf">PDF</option>
            <option value="docx">DOCX</option>
            <option value="md">Markdown</option>
            <option value="txt">TXT</option>
            <option value="csv">CSV</option>
          </select>

          <select
            value={collectionId}
            onChange={(e) => setCollectionId(e.target.value)}
            className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 px-3 py-1.5"
          >
            <option value="">All Collections</option>
            {collections.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>

          <label className="flex items-center gap-2 text-slate-400">
            Min Relevance:
            <input
              type="range"
              min={0}
              max={0.7}
              step={0.05}
              value={minScore}
              onChange={(e) => setMinScore(parseFloat(e.target.value))}
            />
            <span>{Math.round(minScore * 100)}%</span>
          </label>
        </div>
      </form>

      <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
        <div className="lg:col-span-3 space-y-3">
          {searching ? (
            <div className="vault-card p-10 flex items-center justify-center gap-2 text-sm text-slate-400">
              <Loader2 className="h-5 w-5 animate-spin text-vault-violet" />
              Searching knowledge embeddings...
            </div>
          ) : hasSearched && results.length === 0 ? (
            <div className="vault-card p-10 text-center text-sm text-slate-400">
              No matching passages found. Try lowering minimum relevance or switching to Hybrid mode.
            </div>
          ) : (
            results.map((r) => (
              <Link
                key={r.chunk_id}
                href={`/documents/${r.document_id}`}
                className="block vault-card p-5 hover:border-vault-violet/50 transition"
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="flex items-center gap-2 min-w-0">
                    <FileText className="h-4 w-4 text-vault-electric shrink-0" />
                    <span className="font-semibold text-sm truncate">{r.document_title}</span>
                    <span className="text-[11px] uppercase rounded bg-slate-100 dark:bg-slate-800 px-1.5 py-0.5 text-slate-500">
                      {r.file_type}
                    </span>
                    {r.page_number && (
                      <span className="text-[11px] text-slate-500">p.{r.page_number}</span>
                    )}
                  </div>
                  <span className="text-xs font-semibold text-vault-violet shrink-0">
                    {(r.score * 100).toFixed(1)}% match
                  </span>
                </div>

                <p
                  className="mt-2.5 text-xs sm:text-sm text-slate-600 dark:text-slate-300 leading-relaxed"
                  dangerouslySetInnerHTML={{ __html: r.highlighted_excerpt }}
                />

                <div className="mt-3 flex flex-wrap items-center gap-2 text-[11px] text-slate-500">
                  {r.collection_name && (
                    <span className="text-vault-electric font-medium">{r.collection_name}</span>
                  )}
                  {r.tags.map((t) => (
                    <span key={t}>#{t}</span>
                  ))}
                  <span className="ml-auto">
                    Semantic {(r.semantic_score * 100).toFixed(0)}% • Lexical{" "}
                    {(r.lexical_score * 100).toFixed(0)}%
                  </span>
                </div>
              </Link>
            ))
          )}
        </div>

        {/* Search History */}
        <div className="vault-card p-4 h-fit">
          <div className="flex items-center justify-between mb-3">
            <span className="text-xs font-semibold flex items-center gap-1.5">
              <Clock className="h-3.5 w-3.5 text-slate-400" />
              Search History
            </span>
            {history.length > 0 && (
              <button
                onClick={async () => {
                  await api.clearSearchHistory();
                  setHistory([]);
                }}
                className="text-[11px] text-slate-400 hover:text-rose-400 flex items-center gap-1"
              >
                <Trash2 className="h-3 w-3" /> Clear
              </button>
            )}
          </div>
          {history.length === 0 ? (
            <p className="text-xs text-slate-500">No recent searches.</p>
          ) : (
            <div className="space-y-1.5">
              {history.map((h) => (
                <button
                  key={h.id}
                  onClick={() => {
                    setQuery(h.query);
                    executeSearch(h.query);
                  }}
                  className="w-full text-left rounded-lg px-2.5 py-2 text-xs hover:bg-slate-100 dark:hover:bg-slate-800/70 transition"
                >
                  <p className="truncate font-medium">{h.query}</p>
                  <p className="text-[10px] text-slate-500">
                    {h.search_mode} • {h.results_count} hits
                  </p>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export default function SearchPage() {
  return (
    <AppShell>
      <Suspense fallback={<div className="p-8 text-sm text-slate-400">Loading search...</div>}>
        <SearchContent />
      </Suspense>
    </AppShell>
  );
}
