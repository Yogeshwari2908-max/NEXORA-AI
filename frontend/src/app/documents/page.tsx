"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  Bookmark,
  Download,
  Edit3,
  Eye,
  FileText,
  Filter,
  Loader2,
  RefreshCw,
  Trash2,
  Upload,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { StatusBadge } from "@/components/StatusBadge";
import { UploadModal } from "@/components/UploadModal";
import { api, getStoredToken } from "@/services/api";
import type { Collection, DocumentItem } from "@/types";

export default function DocumentsPage() {
  const [docs, setDocs] = useState<DocumentItem[]>([]);
  const [collections, setCollections] = useState<Collection[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [uploadOpen, setUploadOpen] = useState(false);

  const [statusFilter, setStatusFilter] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [collectionFilter, setCollectionFilter] = useState("");
  const [searchTerm, setSearchTerm] = useState("");

  const [editingDoc, setEditingDoc] = useState<DocumentItem | null>(null);
  const [editTitle, setEditTitle] = useState("");
  const [editSummary, setEditSummary] = useState("");
  const [editCollectionId, setEditCollectionId] = useState("");
  const [editTags, setEditTags] = useState("");

  const fetchDocs = useCallback(async () => {
    try {
      const [docRes, colRes] = await Promise.all([
        api.listDocuments({
          status: statusFilter || undefined,
          file_type: typeFilter || undefined,
          collection_id: collectionFilter || undefined,
          q: searchTerm || undefined,
          page_size: 50,
        }),
        api.listCollections(),
      ]);
      setDocs(docRes.items);
      setTotal(docRes.total);
      setCollections(colRes);
    } finally {
      setLoading(false);
    }
  }, [statusFilter, typeFilter, collectionFilter, searchTerm]);

  useEffect(() => {
    fetchDocs();
  }, [fetchDocs]);

  // Poll while any document is still processing
  useEffect(() => {
    const hasPending = docs.some(
      (d) => d.processing_status === "uploaded" || d.processing_status === "processing"
    );
    if (!hasPending) return;
    const timer = setInterval(fetchDocs, 2000);
    return () => clearInterval(timer);
  }, [docs, fetchDocs]);

  const toggleBookmark = async (doc: DocumentItem) => {
    if (doc.is_bookmarked) {
      await api.removeBookmark(doc.id);
    } else {
      await api.addBookmark(doc.id);
    }
    fetchDocs();
  };

  const handleRetry = async (id: string) => {
    await api.retryDocument(id);
    fetchDocs();
  };

  const handleDelete = async (id: string) => {
    await api.deleteDocument(id);
    fetchDocs();
  };

  const openEdit = (doc: DocumentItem) => {
    setEditingDoc(doc);
    setEditTitle(doc.title);
    setEditSummary(doc.summary || "");
    setEditCollectionId(doc.collection_id || "");
    setEditTags(doc.tags.map((t) => t.name).join(", "));
  };

  const saveEdit = async () => {
    if (!editingDoc) return;
    await api.updateDocument(editingDoc.id, {
      title: editTitle,
      summary: editSummary,
      collection_id: editCollectionId,
      tags: editTags
        .split(",")
        .map((t) => t.trim())
        .filter(Boolean),
    });
    setEditingDoc(null);
    fetchDocs();
  };

  const handleDownload = async (doc: DocumentItem) => {
    const token = getStoredToken();
    const res = await fetch(api.downloadDocumentUrl(doc.id), {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) return;
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = doc.original_filename;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <AppShell onDocumentUploaded={fetchDocs}>
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold tracking-tight">Documents Library</h1>
            <p className="text-sm text-slate-500 dark:text-slate-400">
              {total} resource(s) stored in your personal knowledge vault.
            </p>
          </div>
          <button
            onClick={() => setUploadOpen(true)}
            className="inline-flex items-center gap-2 rounded-xl bg-vault-violet px-4 py-2.5 text-sm font-medium text-white hover:bg-violet-600 transition shadow-glow"
          >
            <Upload className="h-4 w-4" />
            Upload Documents
          </button>
        </div>

        {/* Filters */}
        <div className="vault-card p-4 flex flex-wrap items-center gap-3">
          <div className="flex items-center gap-2 text-xs text-slate-400">
            <Filter className="h-3.5 w-3.5" />
            Filters:
          </div>
          <input
            type="text"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Filter by title..."
            className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 px-3 py-1.5 text-xs"
          />
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 px-3 py-1.5 text-xs"
          >
            <option value="">All Statuses</option>
            <option value="indexed">Indexed</option>
            <option value="processing">Processing</option>
            <option value="uploaded">Uploaded</option>
            <option value="failed">Failed</option>
          </select>
          <select
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value)}
            className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 px-3 py-1.5 text-xs"
          >
            <option value="">All Formats</option>
            <option value="pdf">PDF</option>
            <option value="docx">DOCX</option>
            <option value="md">Markdown</option>
            <option value="txt">TXT</option>
            <option value="csv">CSV</option>
            <option value="png">PNG (OCR)</option>
            <option value="jpg">JPG (OCR)</option>
          </select>
          <select
            value={collectionFilter}
            onChange={(e) => setCollectionFilter(e.target.value)}
            className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 px-3 py-1.5 text-xs"
          >
            <option value="">All Collections</option>
            {collections.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
        </div>

        {/* Document Cards */}
        {loading ? (
          <div className="vault-card p-12 flex items-center justify-center gap-2 text-sm text-slate-400">
            <Loader2 className="h-5 w-5 animate-spin text-vault-violet" />
            Loading documents...
          </div>
        ) : docs.length === 0 ? (
          <div className="vault-card p-12 text-center">
            <FileText className="h-10 w-10 text-slate-500 mx-auto mb-3" />
            <h3 className="font-semibold text-base">No documents found</h3>
            <p className="text-xs text-slate-500 mt-1 mb-4">
              Upload PDFs, Word docs, Markdown notes, CSVs, or images to start building your knowledge base.
            </p>
            <button
              onClick={() => setUploadOpen(true)}
              className="rounded-xl bg-vault-violet px-4 py-2 text-xs font-medium text-white"
            >
              Upload Your First Document
            </button>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {docs.map((doc) => (
              <div key={doc.id} className="vault-card p-5 flex flex-col justify-between gap-4">
                <div>
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <Link
                        href={`/documents/${doc.id}`}
                        className="font-semibold text-sm hover:text-vault-violet transition line-clamp-1"
                      >
                        {doc.title}
                      </Link>
                      <p className="text-[11px] text-slate-500 mt-0.5">
                        {doc.file_type.toUpperCase()} • {(doc.file_size / 1024).toFixed(1)} KB •{" "}
                        {doc.word_count.toLocaleString()} words • {doc.chunk_count} chunks
                      </p>
                    </div>
                    <StatusBadge status={doc.processing_status} />
                  </div>

                  {doc.error_message && (
                    <p className="mt-2 rounded-lg bg-rose-500/10 border border-rose-500/30 px-2.5 py-1.5 text-xs text-rose-400">
                      {doc.error_message}
                    </p>
                  )}

                  {doc.summary && (
                    <p className="mt-3 text-xs text-slate-600 dark:text-slate-400 line-clamp-3 leading-relaxed">
                      {doc.summary}
                    </p>
                  )}

                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {doc.collection_name && (
                      <span className="rounded-md bg-vault-electric/10 text-vault-electric border border-vault-electric/25 px-2 py-0.5 text-[11px] font-medium">
                        {doc.collection_name}
                      </span>
                    )}
                    {doc.tags.map((t) => (
                      <span
                        key={t.id}
                        className="rounded-md bg-slate-100 dark:bg-slate-800 px-2 py-0.5 text-[11px] text-slate-500 dark:text-slate-300"
                      >
                        #{t.name}
                      </span>
                    ))}
                  </div>
                </div>

                <div className="flex items-center justify-between pt-3 border-t border-slate-200 dark:border-slate-800/80">
                  <div className="flex items-center gap-1.5">
                    <Link
                      href={`/documents/${doc.id}`}
                      className="inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs font-medium bg-slate-100 dark:bg-slate-800 hover:bg-vault-violet/15 hover:text-vault-violet transition"
                    >
                      <Eye className="h-3.5 w-3.5" /> Inspect
                    </Link>
                    <button
                      onClick={() => openEdit(doc)}
                      className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
                      title="Edit metadata & tags"
                    >
                      <Edit3 className="h-3.5 w-3.5" />
                    </button>
                    <button
                      onClick={() => toggleBookmark(doc)}
                      className={`rounded-lg p-1.5 hover:bg-slate-100 dark:hover:bg-slate-800 ${
                        doc.is_bookmarked ? "text-amber-400" : "text-slate-400"
                      }`}
                      title="Toggle bookmark"
                    >
                      <Bookmark className="h-3.5 w-3.5" fill={doc.is_bookmarked ? "currentColor" : "none"} />
                    </button>
                    <button
                      onClick={() => handleDownload(doc)}
                      className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
                      title="Download original file"
                    >
                      <Download className="h-3.5 w-3.5" />
                    </button>
                  </div>

                  <div className="flex items-center gap-1.5">
                    {doc.processing_status === "failed" && (
                      <button
                        onClick={() => handleRetry(doc.id)}
                        className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-xs text-amber-400 hover:bg-amber-500/10"
                      >
                        <RefreshCw className="h-3.5 w-3.5" /> Retry
                      </button>
                    )}
                    <button
                      onClick={() => handleDelete(doc.id)}
                      className="rounded-lg p-1.5 text-slate-400 hover:text-rose-400 hover:bg-rose-500/10"
                      title="Delete document"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      <UploadModal open={uploadOpen} onClose={() => setUploadOpen(false)} onUploaded={fetchDocs} />

      {/* Edit Metadata Modal */}
      {editingDoc && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
          <div className="vault-card w-full max-w-lg p-6 space-y-4">
            <h2 className="text-base font-semibold">Edit Document Organization</h2>
            <div>
              <label className="block text-xs text-slate-400 mb-1">Title</label>
              <input
                value={editTitle}
                onChange={(e) => setEditTitle(e.target.value)}
                className="w-full rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs text-slate-400 mb-1">Summary</label>
              <textarea
                rows={3}
                value={editSummary}
                onChange={(e) => setEditSummary(e.target.value)}
                className="w-full rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs text-slate-400 mb-1">Collection</label>
              <select
                value={editCollectionId}
                onChange={(e) => setEditCollectionId(e.target.value)}
                className="w-full rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-sm"
              >
                <option value="">None</option>
                {collections.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs text-slate-400 mb-1">Tags (comma-separated)</label>
              <input
                value={editTags}
                onChange={(e) => setEditTags(e.target.value)}
                className="w-full rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-sm"
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button
                onClick={() => setEditingDoc(null)}
                className="rounded-xl px-4 py-2 text-xs text-slate-400"
              >
                Cancel
              </button>
              <button
                onClick={saveEdit}
                className="rounded-xl bg-vault-violet px-4 py-2 text-xs font-semibold text-white"
              >
                Save Changes
              </button>
            </div>
          </div>
        </div>
      )}
    </AppShell>
  );
}
