"use client";

import React, { useEffect, useState } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AppShell } from "@/components/AppShell";
import { api } from "@/services/api";
import type { ActivityItem, AnalyticsOverview } from "@/types";

const COLORS = ["#7c5cff", "#38bdf8", "#10b981", "#f59e0b", "#ec4899", "#6366f1"];

export default function AnalyticsPage() {
  const [data, setData] = useState<AnalyticsOverview | null>(null);
  const [activity, setActivity] = useState<ActivityItem[]>([]);

  useEffect(() => {
    Promise.all([api.getAnalyticsOverview(), api.getAnalyticsActivity(20)]).then(([ov, act]) => {
      setData(ov);
      setActivity(act.items);
    });
  }, []);

  const typeSeries = Object.entries(data?.documents_by_type || {}).map(([name, value]) => ({
    name: name.toUpperCase(),
    value,
  }));

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Knowledge Analytics</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Real-time metrics computed directly from your stored documents, searches, and study sessions.
          </p>
        </div>

        <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
          {[
            { label: "Total Documents", value: data?.total_documents ?? 0 },
            { label: "Words Indexed", value: (data?.total_words ?? 0).toLocaleString() },
            { label: "Vector Chunks", value: data?.total_chunks ?? 0 },
            { label: "AI Messages", value: data?.total_ai_messages ?? 0 },
            { label: "Quizzes & Cards", value: (data?.total_quizzes ?? 0) + (data?.total_flashcards ?? 0) },
          ].map((kpi) => (
            <div key={kpi.label} className="vault-card p-4">
              <p className="text-xs text-slate-500">{kpi.label}</p>
              <p className="text-2xl font-bold mt-1">{kpi.value}</p>
            </div>
          ))}
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="vault-card p-5">
            <h2 className="font-semibold text-sm mb-4">Knowledge Growth & Search Trends (14d)</h2>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={data?.growth_timeline || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" opacity={0.35} />
                  <XAxis dataKey="date" tick={{ fontSize: 11, fill: "#94a3b8" }} tickFormatter={(v) => v.slice(5)} />
                  <YAxis tick={{ fontSize: 11, fill: "#94a3b8" }} allowDecimals={false} />
                  <Tooltip contentStyle={{ backgroundColor: "#0d1322", border: "1px solid #1e293b", borderRadius: 12 }} />
                  <Area type="monotone" dataKey="documents" name="Documents" stroke="#7c5cff" fill="#7c5cff" fillOpacity={0.25} />
                  <Area type="monotone" dataKey="queries" name="Searches" stroke="#38bdf8" fill="#38bdf8" fillOpacity={0.2} />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="vault-card p-5">
            <h2 className="font-semibold text-sm mb-4">Most-Used Collections</h2>
            {data?.most_used_collections?.length ? (
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.most_used_collections}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" opacity={0.35} />
                    <XAxis dataKey="name" tick={{ fontSize: 11, fill: "#94a3b8" }} />
                    <YAxis tick={{ fontSize: 11, fill: "#94a3b8" }} allowDecimals={false} />
                    <Tooltip contentStyle={{ backgroundColor: "#0d1322", border: "1px solid #1e293b", borderRadius: 12 }} />
                    <Bar dataKey="document_count" name="Documents" fill="#7c5cff" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <p className="text-xs text-slate-500 py-20 text-center">Create collections to see distribution.</p>
            )}
          </div>

          <div className="vault-card p-5">
            <h2 className="font-semibold text-sm mb-4">Documents by Format</h2>
            {typeSeries.length ? (
              <div className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={typeSeries} dataKey="value" nameKey="name" outerRadius={85} label>
                      {typeSeries.map((_, i) => (
                        <Cell key={i} fill={COLORS[i % COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip contentStyle={{ backgroundColor: "#0d1322", border: "1px solid #1e293b", borderRadius: 12 }} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <p className="text-xs text-slate-500 py-16 text-center">No uploaded documents yet.</p>
            )}
          </div>

          <div className="vault-card p-5">
            <h2 className="font-semibold text-sm mb-4">Top Extracted Concepts & Searched Topics</h2>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <p className="text-xs font-medium text-vault-violet mb-2">Top Concepts</p>
                {data?.top_concepts?.length ? (
                  <div className="space-y-1.5">
                    {data.top_concepts.map((t) => (
                      <div key={t.topic} className="flex justify-between text-xs bg-slate-50 dark:bg-slate-900/60 px-2.5 py-1.5 rounded-lg">
                        <span className="truncate">{t.topic}</span>
                        <span className="text-slate-500">{t.count}</span>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-slate-500">None yet.</p>
                )}
              </div>
              <div>
                <p className="text-xs font-medium text-sky-400 mb-2">Frequent Searches</p>
                {data?.frequently_searched_topics?.length ? (
                  <div className="space-y-1.5">
                    {data.frequently_searched_topics.map((t) => (
                      <div key={t.topic} className="flex justify-between text-xs bg-slate-50 dark:bg-slate-900/60 px-2.5 py-1.5 rounded-lg">
                        <span className="truncate">{t.topic}</span>
                        <span className="text-slate-500">{t.count}</span>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-slate-500">No searches yet.</p>
                )}
              </div>
            </div>
          </div>
        </div>

        <div className="vault-card p-5">
          <h2 className="font-semibold text-sm mb-3">Activity Audit Log</h2>
          {activity.length === 0 ? (
            <p className="text-xs text-slate-500">No activity recorded yet.</p>
          ) : (
            <div className="divide-y divide-slate-200 dark:divide-slate-800 text-xs">
              {activity.map((a) => (
                <div key={a.id} className="py-2.5 flex items-center justify-between gap-4">
                  <div>
                    <span className="font-medium capitalize">{a.action.replace(/_/g, " ")}</span>
                    <span className="text-slate-500 ml-2">
                      {String(a.details?.title || a.details?.filename || a.details?.query || a.resource_type)}
                    </span>
                  </div>
                  <span className="text-slate-500 shrink-0">
                    {new Date(a.created_at).toLocaleString()}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </AppShell>
  );
}
