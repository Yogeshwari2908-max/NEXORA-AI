"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { motion } from "framer-motion";
import {
  Activity,
  ArrowUpRight,
  BookOpen,
  FileText,
  FolderKanban,
  Layers,
  Search,
  Sparkles,
} from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AppShell } from "@/components/AppShell";
import { StatusBadge } from "@/components/StatusBadge";
import { api } from "@/services/api";
import type { ActivityItem, AnalyticsOverview } from "@/types";

export default function DashboardPage() {
  const router = useRouter();
  const [overview, setOverview] = useState<AnalyticsOverview | null>(null);
  const [activities, setActivities] = useState<ActivityItem[]>([]);
  const [quickQuery, setQuickQuery] = useState("");
  const [loading, setLoading] = useState(true);

  const loadData = useCallback(async () => {
    try {
      const [ov, act] = await Promise.all([
        api.getAnalyticsOverview(),
        api.getAnalyticsActivity(8),
      ]);
      setOverview(ov);
      setActivities(act.items);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleQuickSearch = (e: React.FormEvent) => {
    e.preventDefault();
    if (!quickQuery.trim()) return;
    router.push(`/search?q=${encodeURIComponent(quickQuery.trim())}`);
  };

  const stats = [
    {
      label: "Total Documents",
      value: overview?.total_documents ?? 0,
      sub: `${overview?.indexed_documents ?? 0} indexed`,
      icon: FileText,
      accent: "text-vault-violet bg-vault-violet/10",
    },
    {
      label: "Knowledge Chunks",
      value: overview?.total_chunks ?? 0,
      sub: `${(overview?.total_words ?? 0).toLocaleString()} words`,
      icon: Layers,
      accent: "text-sky-400 bg-sky-500/10",
    },
    {
      label: "Collections",
      value: overview?.total_collections ?? 0,
      sub: `${overview?.total_bookmarks ?? 0} bookmarked`,
      icon: FolderKanban,
      accent: "text-emerald-400 bg-emerald-500/10",
    },
    {
      label: "AI Interactions",
      value: overview?.total_ai_messages ?? 0,
      sub: `${overview?.total_searches ?? 0} searches`,
      icon: Sparkles,
      accent: "text-amber-400 bg-amber-500/10",
    },
  ];

  return (
    <AppShell onDocumentUploaded={loadData}>
      <div className="space-y-6">
        <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold tracking-tight">Knowledge Dashboard</h1>
            <p className="text-sm text-slate-500 dark:text-slate-400">
              Overview of your indexed documents, semantic memory, and AI insights.
            </p>
          </div>
          <form onSubmit={handleQuickSearch} className="flex items-center gap-2 w-full md:w-96">
            <div className="relative flex-1">
              <Search className="h-4 w-4 absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                value={quickQuery}
                onChange={(e) => setQuickQuery(e.target.value)}
                placeholder="Quick semantic search..."
                className="w-full rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#0d1322] pl-9 pr-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-vault-violet/50"
              />
            </div>
            <button
              type="submit"
              className="rounded-xl bg-vault-violet px-4 py-2 text-sm font-medium text-white hover:bg-violet-600 transition"
            >
              Search
            </button>
          </form>
        </div>

        {/* KPI Cards */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {stats.map((s, idx) => {
            const Icon = s.icon;
            return (
              <motion.div
                key={s.label}
                initial={{ opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: idx * 0.05 }}
                className="vault-card p-5"
              >
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-slate-500 dark:text-slate-400">
                    {s.label}
                  </span>
                  <div className={`h-8 w-8 rounded-xl flex items-center justify-center ${s.accent}`}>
                    <Icon className="h-4 w-4" />
                  </div>
                </div>
                <p className="mt-3 text-2xl font-bold">{loading ? "—" : s.value.toLocaleString()}</p>
                <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{s.sub}</p>
              </motion.div>
            );
          })}
        </div>

        {/* Growth Chart + Insights */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="vault-card p-5 lg:col-span-2">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h2 className="font-semibold text-base">Knowledge Growth (14 Days)</h2>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Indexed chunks and semantic search queries over time
                </p>
              </div>
              <Link
                href="/analytics"
                className="text-xs font-medium text-vault-electric inline-flex items-center gap-1 hover:underline"
              >
                Full Analytics <ArrowUpRight className="h-3.5 w-3.5" />
              </Link>
            </div>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={overview?.growth_timeline || []}>
                  <defs>
                    <linearGradient id="chunkGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#7c5cff" stopOpacity={0.4} />
                      <stop offset="95%" stopColor="#7c5cff" stopOpacity={0} />
                    </linearGradient>
                    <linearGradient id="queryGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#38bdf8" stopOpacity={0.35} />
                      <stop offset="95%" stopColor="#38bdf8" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" opacity={0.35} />
                  <XAxis dataKey="date" tick={{ fontSize: 11, fill: "#94a3b8" }} tickFormatter={(v) => v.slice(5)} />
                  <YAxis tick={{ fontSize: 11, fill: "#94a3b8" }} allowDecimals={false} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#0d1322",
                      border: "1px solid #1e293b",
                      borderRadius: "12px",
                      fontSize: "12px",
                    }}
                  />
                  <Area type="monotone" dataKey="chunks" name="Chunks Indexed" stroke="#7c5cff" fill="url(#chunkGrad)" strokeWidth={2} />
                  <Area type="monotone" dataKey="queries" name="Searches" stroke="#38bdf8" fill="url(#queryGrad)" strokeWidth={2} />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="vault-card p-5 flex flex-col">
            <div className="flex items-center gap-2 mb-4">
              <Sparkles className="h-4 w-4 text-vault-violet" />
              <h2 className="font-semibold text-base">AI Knowledge Insights</h2>
            </div>
            <div className="space-y-3 flex-1">
              {(overview?.insights || []).map((ins, i) => (
                <div
                  key={i}
                  className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/60 p-3.5"
                >
                  <p className="text-xs font-semibold text-vault-violet">{ins.title}</p>
                  <p className="text-xs text-slate-600 dark:text-slate-400 mt-1 leading-relaxed">
                    {ins.description}
                  </p>
                </div>
              ))}
            </div>
            <Link
              href="/assistant"
              className="mt-4 inline-flex items-center justify-center gap-2 rounded-xl border border-vault-violet/30 bg-vault-violet/10 px-4 py-2 text-xs font-semibold text-vault-violet hover:bg-vault-violet/20 transition"
            >
              Ask AI Assistant <ArrowUpRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        </div>

        {/* Recent Documents, Frequently Accessed, Activity */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="vault-card p-5">
            <div className="flex items-center justify-between mb-3">
              <h2 className="font-semibold text-sm">Recently Uploaded</h2>
              <Link href="/documents" className="text-xs text-vault-electric hover:underline">
                View all
              </Link>
            </div>
            {overview?.recent_documents?.length ? (
              <div className="space-y-2.5">
                {overview.recent_documents.map((doc) => (
                  <Link
                    key={doc.id}
                    href={`/documents/${doc.id}`}
                    className="flex items-center justify-between rounded-xl p-2.5 hover:bg-slate-100 dark:hover:bg-slate-800/60 transition"
                  >
                    <div className="min-w-0 pr-2">
                      <p className="text-xs font-medium truncate">{doc.title}</p>
                      <p className="text-[11px] text-slate-500 uppercase">
                        {doc.file_type} • {doc.word_count} words
                      </p>
                    </div>
                    <StatusBadge status={doc.processing_status} />
                  </Link>
                ))}
              </div>
            ) : (
              <p className="text-xs text-slate-500 py-6 text-center">
                No documents uploaded yet.
              </p>
            )}
          </div>

          <div className="vault-card p-5">
            <div className="flex items-center gap-2 mb-3">
              <BookOpen className="h-4 w-4 text-sky-400" />
              <h2 className="font-semibold text-sm">Frequently Accessed</h2>
            </div>
            {overview?.most_accessed_documents?.length ? (
              <div className="space-y-2.5">
                {overview.most_accessed_documents.map((doc) => (
                  <Link
                    key={doc.id}
                    href={`/documents/${doc.id}`}
                    className="flex items-center justify-between rounded-xl p-2.5 hover:bg-slate-100 dark:hover:bg-slate-800/60 transition"
                  >
                    <span className="text-xs font-medium truncate pr-2">{doc.title}</span>
                    <span className="text-[11px] rounded-full bg-slate-100 dark:bg-slate-800 px-2 py-0.5 text-slate-500">
                      {doc.access_count} views
                    </span>
                  </Link>
                ))}
              </div>
            ) : (
              <p className="text-xs text-slate-500 py-6 text-center">
                Open documents to track frequent resources.
              </p>
            )}
          </div>

          <div className="vault-card p-5">
            <div className="flex items-center gap-2 mb-3">
              <Activity className="h-4 w-4 text-emerald-400" />
              <h2 className="font-semibold text-sm">Recent Activity</h2>
            </div>
            {activities.length ? (
              <div className="space-y-2">
                {activities.slice(0, 5).map((a) => (
                  <div
                    key={a.id}
                    className="rounded-xl bg-slate-50 dark:bg-slate-900/50 px-3 py-2 text-xs flex items-center justify-between"
                  >
                    <span className="font-medium capitalize truncate">
                      {a.action.replace(/_/g, " ")}
                    </span>
                    <span className="text-[11px] text-slate-500 shrink-0">
                      {new Date(a.created_at).toLocaleDateString()}
                    </span>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-slate-500 py-6 text-center">No activity logged yet.</p>
            )}
          </div>
        </div>
      </div>
    </AppShell>
  );
}
