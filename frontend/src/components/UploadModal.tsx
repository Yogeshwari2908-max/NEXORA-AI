"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Upload, X, FileText, CheckCircle2, AlertCircle, Loader2 } from "lucide-react";
import { api, ApiError } from "@/services/api";
import type { Collection, DocumentItem } from "@/types";

const ALLOWED_EXT = [".pdf", ".docx", ".txt", ".md", ".csv", ".png", ".jpg", ".jpeg"];
const MAX_MB = 25;

interface UploadModalProps {
  open: boolean;
  onClose: () => void;
  onUploaded?: (docs: DocumentItem[]) => void;
  defaultCollectionId?: string;
}

export function UploadModal({ open, onClose, onUploaded, defaultCollectionId }: UploadModalProps) {
  const [files, setFiles] = useState<File[]>([]);
  const [collections, setCollections] = useState<Collection[]>([]);
  const [collectionId, setCollectionId] = useState<string>(defaultCollectionId || "");
  const [dragActive, setDragActive] = useState(false);
  const [progress, setProgress] = useState<number>(0);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  useEffect(() => {
    if (open) {
      api.listCollections().then(setCollections).catch(() => {});
      setError(null);
      setSuccessMsg(null);
      setProgress(0);
    }
  }, [open]);

  const validateAndAdd = useCallback((incoming: FileList | File[]) => {
    setError(null);
    const valid: File[] = [];
    for (const file of Array.from(incoming)) {
      const lower = file.name.toLowerCase();
      const okExt = ALLOWED_EXT.some((ext) => lower.endsWith(ext));
      if (!okExt) {
        setError(`Unsupported file format: ${file.name}`);
        continue;
      }
      if (file.size > MAX_MB * 1024 * 1024) {
        setError(`${file.name} exceeds ${MAX_MB} MB limit.`);
        continue;
      }
      if (file.size === 0) {
        setError(`${file.name} is empty.`);
        continue;
      }
      valid.push(file);
    }
    if (valid.length) {
      setFiles((prev) => [...prev, ...valid]);
    }
  }, []);

  if (!open) return null;

  const handleSubmit = async () => {
    if (!files.length) return;
    setUploading(true);
    setError(null);
    setSuccessMsg(null);
    try {
      const created = await api.uploadDocuments(files, {
        collectionId: collectionId || undefined,
        onProgress: setProgress,
      });
      setSuccessMsg(`Uploaded ${created.length} document(s). Indexing pipeline started.`);
      setFiles([]);
      onUploaded?.(created);
      setTimeout(() => {
        onClose();
      }, 900);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Upload failed");
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
      <div className="vault-card w-full max-w-xl p-6 shadow-2xl">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h2 className="text-lg font-semibold">Upload Knowledge Resources</h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              PDF, DOCX, TXT, Markdown, CSV, or PNG/JPG (OCR). Max {MAX_MB} MB each.
            </p>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
            aria-label="Close upload modal"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragActive(true);
          }}
          onDragLeave={() => setDragActive(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragActive(false);
            validateAndAdd(e.dataTransfer.files);
          }}
          className={`border-2 border-dashed rounded-xl p-8 text-center transition-colors ${
            dragActive
              ? "border-vault-violet bg-vault-violet/10"
              : "border-slate-300 dark:border-slate-700 hover:border-vault-violet/60"
          }`}
        >
          <Upload className="h-9 w-9 mx-auto mb-3 text-vault-violet" />
          <p className="text-sm font-medium mb-1">Drag & drop files here, or browse</p>
          <p className="text-xs text-slate-500 dark:text-slate-400 mb-4">
            Automatic text extraction, chunking, embeddings & knowledge graph linking
          </p>
          <label className="inline-flex cursor-pointer items-center gap-2 rounded-xl bg-vault-violet px-4 py-2 text-xs font-medium text-white hover:bg-violet-600 transition">
            <span>Select Files</span>
            <input
              type="file"
              multiple
              accept={ALLOWED_EXT.join(",")}
              className="hidden"
              onChange={(e) => e.target.files && validateAndAdd(e.target.files)}
            />
          </label>
        </div>

        {files.length > 0 && (
          <div className="mt-4 max-h-36 overflow-y-auto space-y-2">
            {files.map((f, idx) => (
              <div
                key={`${f.name}-${idx}`}
                className="flex items-center justify-between rounded-lg bg-slate-100 dark:bg-slate-900/70 px-3 py-2 text-xs"
              >
                <div className="flex items-center gap-2 truncate">
                  <FileText className="h-4 w-4 text-sky-400 shrink-0" />
                  <span className="truncate font-medium">{f.name}</span>
                  <span className="text-slate-500">({(f.size / 1024).toFixed(1)} KB)</span>
                </div>
                <button
                  onClick={() => setFiles((prev) => prev.filter((_, i) => i !== idx))}
                  className="text-slate-400 hover:text-rose-400"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
            ))}
          </div>
        )}

        <div className="mt-4">
          <label className="block text-xs font-medium text-slate-500 dark:text-slate-400 mb-1.5">
            Assign to Collection (optional)
          </label>
          <select
            value={collectionId}
            onChange={(e) => setCollectionId(e.target.value)}
            className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
          >
            <option value="">Auto-organize (no collection)</option>
            {collections.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
        </div>

        {uploading && (
          <div className="mt-4">
            <div className="flex justify-between text-xs mb-1">
              <span className="text-slate-400">Uploading...</span>
              <span className="font-medium text-vault-violet">{progress}%</span>
            </div>
            <div className="h-2 w-full rounded-full bg-slate-200 dark:bg-slate-800 overflow-hidden">
              <div
                className="h-full bg-gradient-to-r from-vault-violet to-vault-electric transition-all"
                style={{ width: `${progress}%` }}
              />
            </div>
          </div>
        )}

        {error && (
          <div className="mt-4 flex items-center gap-2 rounded-xl bg-rose-500/10 border border-rose-500/30 px-3 py-2 text-xs text-rose-400">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {successMsg && (
          <div className="mt-4 flex items-center gap-2 rounded-xl bg-emerald-500/10 border border-emerald-500/30 px-3 py-2 text-xs text-emerald-400">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            <span>{successMsg}</span>
          </div>
        )}

        <div className="mt-6 flex justify-end gap-2">
          <button
            onClick={onClose}
            className="rounded-xl px-4 py-2 text-sm text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            Cancel
          </button>
          <button
            onClick={handleSubmit}
            disabled={!files.length || uploading}
            className="inline-flex items-center gap-2 rounded-xl bg-vault-violet px-5 py-2 text-sm font-medium text-white hover:bg-violet-600 disabled:opacity-50"
          >
            {uploading && <Loader2 className="h-4 w-4 animate-spin" />}
            Upload & Index
          </button>
        </div>
      </div>
    </div>
  );
}
