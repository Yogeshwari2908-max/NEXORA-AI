"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import {
  ArrowLeft,
  Bookmark,
  Link2,
  Loader2,
  Sparkles,
  Tag as TagIcon,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { StatusBadge } from "@/components/StatusBadge";
import { api } from "@/services/api";
import type { DocumentDetail, RelatedDocumentItem } from "@/types";

export default function DocumentDetailPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const [doc, setDoc] = useState<DocumentDetail | null>(null);
  const [related, setRelated] = useState<RelatedDocumentItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [tab, setTab] = useState<"preview" | "chunks">("preview");

  const load = useCallback(async () => {
    if (!params?.id) return;
    try {
      const [d, rel] = await Promise.all([
        api.getDocument(params.id),
        api.getRelatedDocuments(params.id).catch(() => []),
      ]);
      setDoc(d);
      setRelated(rel);
    } finally {
      setLoading(false);
    }
  }, [params?.id]);

  useEffect(() => {
    load();
  }, [load]);

  const toggleBookmark = async () => {
    if (!doc) return;
    if (doc.is_bookmarked) {
      await api.removeBookmark(doc.id);
    } else {
      await api.addBookmark(doc.id);
    }
    load();
  };

  return (
    <AppShell>
      {loading ? (
        <div className="vault-card p-12 flex items-center justify-center gap-2 text-sm text-slate-400">
          <Loader2 className="h-5 w-5 animate-spin text-vault-violet" />
          Loading document...
        </div>
      ) : !doc ? (
        <div className="vault-card p-12 text-center">
          <p className="text-sm text-slate-400">Document not found.</p>
          <Link href="/documents" className="text-xs text-vault-electric hover:underline mt-2 inline-block">
            Back to Documents
          </Link>
        </div>
      ) : (
        <div className="space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <button
                onClick={() => router.back()}
                className="rounded-xl p-2 border border-slate-200 dark:border-slate-800 hover:bg-slate-100 dark:hover:bg-slate-800"
              >
                <ArrowLeft className="h-4 w-4" />
              </button>
              <div>
                <div className="flex items-center gap-2.5">
                  <h1 className="text-xl font-bold">{doc.title}</h1>
                  <StatusBadge status={doc.processing_status} />
                </div>
                <p className="text-xs text-slate-500 mt-0.5">
                  {doc.original_filename} • {doc.file_type.toUpperCase()} • {doc.page_count} page(s) •{" "}
                  {doc.word_count.toLocaleString()} words • {doc.chunk_count} chunks
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2">
              <button
                onClick={toggleBookmark}
                className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-medium ${
                  doc.is_bookmarked
                    ? "border-amber-500/40 bg-amber-500/10 text-amber-400"
                    : "border-slate-200 dark:border-slate-800"
                }`}
              >
                <Bookmark className="h-3.5 w-3.5" fill={doc.is_bookmarked ? "currentColor" : "none"} />
                {doc.is_bookmarked ? "Bookmarked" : "Bookmark"}
              </button>
              <Link
                href={`/knowledge?doc=${doc.id}`}
                className="inline-flex items-center gap-1.5 rounded-xl bg-vault-violet px-4 py-2 text-xs font-medium text-white"
              >
                <Sparkles className="h-3.5 w-3.5" />
                Open in Study Studio
              </Link>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <div className="lg:col-span-2 space-y-4">
              {doc.summary && (
                <div className="vault-card p-5">
                  <h2 className="text-xs font-semibold uppercase tracking-wider text-vault-violet mb-2">
                    AI Grounded Summary
                  </h2>
                  <p className="text-sm leading-relaxed text-slate-700 dark:text-slate-300">
                    {doc.summary}
                  </p>
                </div>
              )}

              <div className="vault-card p-5">
                <div className="flex items-center gap-2 border-b border-slate-200 dark:border-slate-800 pb-3 mb-4">
                  <button
                    onClick={() => setTab("preview")}
                    className={`rounded-lg px-3 py-1.5 text-xs font-medium ${
                      tab === "preview"
                        ? "bg-vault-violet text-white"
                        : "text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
                    }`}
                  >
                    Full Extracted Content
                  </button>
                  <button
                    onClick={() => setTab("chunks")}
                    className={`rounded-lg px-3 py-1.5 text-xs font-medium ${
                      tab === "chunks"
                        ? "bg-vault-violet text-white"
                        : "text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
                    }`}
                  >
                    Indexed Chunks ({doc.chunks.length})
                  </button>
                </div>

                {tab === "preview" ? (
                  <pre className="whitespace-pre-wrap font-sans text-xs sm:text-sm leading-relaxed text-slate-700 dark:text-slate-300 max-h-[560px] overflow-y-auto">
                    {doc.extracted_text || "No extracted text available."}
                  </pre>
                ) : (
                  <div className="space-y-3 max-h-[560px] overflow-y-auto">
                    {doc.chunks.map((c) => (
                      <div
                        key={c.id}
                        className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/50 p-3.5"
                      >
                        <div className="flex items-center justify-between text-[11px] text-slate-500 mb-1.5">
                          <span>Chunk #{c.chunk_index + 1}</span>
                          <span>
                            {c.page_number ? `Page ${c.page_number} • ` : ""}
                            {c.token_count} words
                          </span>
                        </div>
                        <p className="text-xs leading-relaxed">{c.chunk_text}</p>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>

            <div className="space-y-4">
              <div className="vault-card p-5 space-y-3">
                <h2 className="text-sm font-semibold flex items-center gap-2">
                  <TagIcon className="h-4 w-4 text-vault-electric" />
                  Organization & Topics
                </h2>
                <div>
                  <span className="text-[11px] text-slate-500">Suggested Collection:</span>
                  <p className="text-xs font-medium mt-0.5">
                    {String(doc.metadata_json?.suggested_collection || doc.collection_name || "General")}
                  </p>
                </div>
                <div>
                  <span className="text-[11px] text-slate-500">Tags:</span>
                  <div className="flex flex-wrap gap-1.5 mt-1">
                    {doc.tags.map((t) => (
                      <span
                        key={t.id}
                        className="rounded-md bg-slate-100 dark:bg-slate-800 px-2 py-0.5 text-[11px]"
                      >
                        #{t.name}
                      </span>
                    ))}
                  </div>
                </div>
                {Array.isArray(doc.metadata_json?.concepts) && (
                  <div>
                    <span className="text-[11px] text-slate-500">Extracted Concepts:</span>
                    <div className="flex flex-wrap gap-1.5 mt-1">
                      {(doc.metadata_json.concepts as string[]).slice(0, 8).map((c) => (
                        <span
                          key={c}
                          className="rounded-md bg-vault-violet/10 text-vault-violet border border-vault-violet/25 px-2 py-0.5 text-[11px]"
                        >
                          {c}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </div>

              <div className="vault-card p-5 space-y-3">
                <h2 className="text-sm font-semibold flex items-center gap-2">
                  <Link2 className="h-4 w-4 text-emerald-400" />
                  Related Documents
                </h2>
                {related.length === 0 ? (
                  <p className="text-xs text-slate-500">
                    Upload additional documents to discover semantic connections.
                  </p>
                ) : (
                  <div className="space-y-2.5">
                    {related.map((r) => (
                      <Link
                        key={r.document_id}
                        href={`/documents/${r.document_id}`}
                        className="block rounded-xl border border-slate-200 dark:border-slate-800 p-3 hover:border-vault-violet/50 transition"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-xs font-medium truncate">{r.title}</span>
                          <span className="text-[11px] text-vault-electric font-semibold">
                            {Math.round(r.similarity_score * 100)}%
                          </span>
                        </div>
                        <p className="text-[11px] text-slate-500 mt-1">{r.reason}</p>
                      </Link>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      )}
    </AppShell>
  );
}
