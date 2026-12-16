"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Bookmark, Trash2 } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { StatusBadge } from "@/components/StatusBadge";
import { api } from "@/services/api";
import type { BookmarkItem } from "@/types";

export default function BookmarksPage() {
  const [items, setItems] = useState<BookmarkItem[]>([]);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    try {
      const res = await api.listBookmarks();
      setItems(res);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Bookmarks</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Quick access to your pinned high-priority knowledge resources.
          </p>
        </div>

        {loading ? (
          <div className="vault-card p-10 text-center text-sm text-slate-400">Loading bookmarks...</div>
        ) : items.length === 0 ? (
          <div className="vault-card p-12 text-center">
            <Bookmark className="h-9 w-9 text-slate-500 mx-auto mb-3" />
            <p className="font-semibold text-sm">No bookmarked documents yet</p>
            <p className="text-xs text-slate-500 mt-1">
              Click the bookmark icon on any document to pin it here.
            </p>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {items.map((bm) => (
              <div key={bm.id} className="vault-card p-5 flex flex-col justify-between gap-3">
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <Link
                      href={`/documents/${bm.document_id}`}
                      className="font-semibold text-sm hover:text-vault-violet truncate"
                    >
                      {bm.document.title}
                    </Link>
                    <StatusBadge status={bm.document.processing_status} />
                  </div>
                  {bm.note && (
                    <p className="mt-2 text-xs text-amber-300 bg-amber-500/10 rounded-lg px-2.5 py-1.5">
                      Note: {bm.note}
                    </p>
                  )}
                  {bm.document.summary && (
                    <p className="mt-2 text-xs text-slate-500 line-clamp-2">{bm.document.summary}</p>
                  )}
                </div>

                <div className="flex items-center justify-between pt-3 border-t border-slate-200 dark:border-slate-800">
                  <Link
                    href={`/documents/${bm.document_id}`}
                    className="text-xs font-medium text-vault-electric hover:underline"
                  >
                    Open Document →
                  </Link>
                  <button
                    onClick={async () => {
                      await api.removeBookmark(bm.document_id);
                      load();
                    }}
                    className="rounded-lg p-1.5 text-slate-400 hover:text-rose-400"
                    title="Remove bookmark"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </AppShell>
  );
}
