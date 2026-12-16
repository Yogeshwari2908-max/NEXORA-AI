"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Edit3, FolderKanban, Plus, Trash2 } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { api, ApiError } from "@/services/api";
import type { Collection } from "@/types";

const PRESET_COLORS = ["#7c5cff", "#38bdf8", "#10b981", "#f59e0b", "#ec4899"];

export default function CollectionsPage() {
  const [collections, setCollections] = useState<Collection[]>([]);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [color, setColor] = useState(PRESET_COLORS[0]);
  const [editing, setEditing] = useState<Collection | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    const res = await api.listCollections();
    setCollections(res);
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      if (editing) {
        await api.updateCollection(editing.id, { name, description, color });
        setEditing(null);
      } else {
        await api.createCollection({ name, description, color });
      }
      setName("");
      setDescription("");
      load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to save collection");
    }
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Collections</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Organize documents into focused topics, projects, or study decks.
          </p>
        </div>

        <form onSubmit={handleSave} className="vault-card p-5 space-y-3">
          <h2 className="text-sm font-semibold">
            {editing ? `Rename / Edit "${editing.name}"` : "Create New Collection"}
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            <input
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Collection name (e.g., Deep Learning)"
              className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 px-3 py-2 text-sm"
            />
            <input
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Short description..."
              className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 px-3 py-2 text-sm"
            />
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-1.5">
                {PRESET_COLORS.map((c) => (
                  <button
                    key={c}
                    type="button"
                    onClick={() => setColor(c)}
                    className={`h-6 w-6 rounded-full border-2 ${
                      color === c ? "border-white scale-110" : "border-transparent"
                    }`}
                    style={{ backgroundColor: c }}
                  />
                ))}
              </div>
              <button
                type="submit"
                className="inline-flex items-center gap-1.5 rounded-xl bg-vault-violet px-4 py-2 text-xs font-semibold text-white"
              >
                <Plus className="h-4 w-4" />
                {editing ? "Save" : "Create"}
              </button>
            </div>
          </div>
          {error && <p className="text-xs text-rose-400">{error}</p>}
        </form>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {collections.map((c) => (
            <div key={c.id} className="vault-card p-5 flex flex-col justify-between gap-4">
              <div>
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2.5">
                    <div
                      className="h-3.5 w-3.5 rounded-full"
                      style={{ backgroundColor: c.color }}
                    />
                    <h3 className="font-semibold text-sm">{c.name}</h3>
                  </div>
                  <span className="text-xs text-slate-500">{c.document_count} doc(s)</span>
                </div>
                {c.description && (
                  <p className="text-xs text-slate-500 mt-2">{c.description}</p>
                )}
              </div>

              <div className="flex items-center justify-between pt-3 border-t border-slate-200 dark:border-slate-800">
                <Link
                  href={`/documents?collection=${c.id}`}
                  className="inline-flex items-center gap-1 text-xs font-medium text-vault-electric hover:underline"
                >
                  <FolderKanban className="h-3.5 w-3.5" /> View Documents
                </Link>
                <div className="flex items-center gap-1">
                  <button
                    onClick={() => {
                      setEditing(c);
                      setName(c.name);
                      setDescription(c.description || "");
                      setColor(c.color);
                    }}
                    className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
                  >
                    <Edit3 className="h-3.5 w-3.5" />
                  </button>
                  <button
                    onClick={async () => {
                      await api.deleteCollection(c.id);
                      load();
                    }}
                    className="rounded-lg p-1.5 text-slate-400 hover:text-rose-400"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>
    </AppShell>
  );
}
