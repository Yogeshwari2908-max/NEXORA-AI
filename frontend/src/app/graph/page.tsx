"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  Background,
  Controls,
  MiniMap,
  ReactFlow,
  type Edge,
  type Node,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { Loader2, Network, Search } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { api } from "@/services/api";
import type { Collection, GraphEdge, GraphNode } from "@/types";

const NODE_COLORS: Record<string, { bg: string; border: string; text: string }> = {
  document: { bg: "#1e1b4b", border: "#7c5cff", text: "#f8fafc" },
  topic: { bg: "#082f49", border: "#38bdf8", text: "#f0f9ff" },
  concept: { bg: "#064e3b", border: "#34d399", text: "#ecfdf5" },
  keyword: { bg: "#1e293b", border: "#94a3b8", text: "#e2e8f0" },
};

export default function KnowledgeGraphPage() {
  const [rawNodes, setRawNodes] = useState<GraphNode[]>([]);
  const [rawEdges, setRawEdges] = useState<GraphEdge[]>([]);
  const [collections, setCollections] = useState<Collection[]>([]);
  const [collectionId, setCollectionId] = useState("");
  const [entityType, setEntityType] = useState("");
  const [searchQ, setSearchQ] = useState("");
  const [loading, setLoading] = useState(true);
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null);

  const loadGraph = useCallback(async () => {
    setLoading(true);
    try {
      const [graph, cols] = await Promise.all([
        api.getKnowledgeGraph({
          collection_id: collectionId || undefined,
          entity_type: entityType || undefined,
          q: searchQ || undefined,
        }),
        api.listCollections(),
      ]);
      setRawNodes(graph.nodes);
      setRawEdges(graph.edges);
      setCollections(cols);
    } finally {
      setLoading(false);
    }
  }, [collectionId, entityType, searchQ]);

  useEffect(() => {
    loadGraph();
  }, [loadGraph]);

  const { flowNodes, flowEdges } = useMemo(() => {
    // Deterministic radial-layered layout grouped by entity_type
    const layers: Record<string, GraphNode[]> = {
      topic: [],
      document: [],
      concept: [],
      keyword: [],
    };
    rawNodes.forEach((n) => {
      (layers[n.entity_type] ||= []).push(n);
    });

    const positioned: Node[] = [];
    const yMap: Record<string, number> = { topic: 60, document: 230, concept: 410, keyword: 580 };
    Object.entries(layers).forEach(([typeKey, group]) => {
      const y = yMap[typeKey] ?? 300;
      const spacing = 220;
      const totalWidth = Math.max(group.length - 1, 0) * spacing;
      group.forEach((gn, idx) => {
        const style = NODE_COLORS[gn.entity_type] || NODE_COLORS.keyword;
        positioned.push({
          id: gn.id,
          position: { x: idx * spacing - totalWidth / 2 + 400, y: y + (idx % 2) * 32 },
          data: { label: `${gn.label}` },
          style: {
            background: style.bg,
            color: style.text,
            border: `1.5px solid ${style.border}`,
            borderRadius: "12px",
            padding: "8px 12px",
            fontSize: "12px",
            fontWeight: 600,
            minWidth: "120px",
            textAlign: "center",
          },
        });
      });
    });

    const mappedEdges: Edge[] = rawEdges.map((e) => ({
      id: e.id,
      source: e.source,
      target: e.target,
      label: e.relationship_type.replace(/_/g, " ").toLowerCase(),
      animated: e.is_ai_generated,
      style: {
        stroke: e.is_ai_generated ? "#38bdf8" : "#7c5cff",
        strokeDasharray: e.is_ai_generated ? "5 4" : undefined,
        strokeWidth: 1.5,
      },
      labelStyle: { fill: "#94a3b8", fontSize: 10 },
    }));

    return { flowNodes: positioned, flowEdges: mappedEdges };
  }, [rawNodes, rawEdges]);

  const connectedEdges = useMemo(() => {
    if (!selectedNode) return [];
    return rawEdges.filter((e) => e.source === selectedNode.id || e.target === selectedNode.id);
  }, [selectedNode, rawEdges]);

  const nodeMap = useMemo(() => new Map(rawNodes.map((n) => [n.id, n])), [rawNodes]);

  return (
    <AppShell>
      <div className="space-y-4">
        <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-3">
          <div>
            <h1 className="text-2xl font-bold tracking-tight">Knowledge Graph</h1>
            <p className="text-sm text-slate-500 dark:text-slate-400">
              Solid purple edges = extracted directly from documents; dashed blue = AI-suggested connections.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <div className="relative">
              <Search className="h-3.5 w-3.5 absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
              <input
                value={searchQ}
                onChange={(e) => setSearchQ(e.target.value)}
                placeholder="Search node..."
                className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 pl-8 pr-3 py-1.5 text-xs"
              />
            </div>
            <select
              value={collectionId}
              onChange={(e) => setCollectionId(e.target.value)}
              className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 px-3 py-1.5 text-xs"
            >
              <option value="">All Collections</option>
              {collections.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
            <select
              value={entityType}
              onChange={(e) => setEntityType(e.target.value)}
              className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 px-3 py-1.5 text-xs"
            >
              <option value="">All Node Types</option>
              <option value="topic">Topics</option>
              <option value="document">Documents</option>
              <option value="concept">Concepts</option>
              <option value="keyword">Keywords</option>
            </select>
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-4 gap-4">
          <div className="vault-card lg:col-span-3 h-[580px] overflow-hidden relative">
            {loading ? (
              <div className="h-full flex items-center justify-center gap-2 text-sm text-slate-400">
                <Loader2 className="h-5 w-5 animate-spin text-vault-violet" />
                Building Knowledge Graph...
              </div>
            ) : flowNodes.length === 0 ? (
              <div className="h-full flex flex-col items-center justify-center text-center p-6">
                <Network className="h-10 w-10 text-slate-500 mb-3" />
                <p className="font-semibold text-sm">No Knowledge Graph nodes yet</p>
                <p className="text-xs text-slate-500 mt-1">
                  Upload and index documents to automatically visualize topics, concepts, and relationships.
                </p>
              </div>
            ) : (
              <ReactFlow
                nodes={flowNodes}
                edges={flowEdges}
                fitView
                onNodeClick={(_, node) => {
                  const found = nodeMap.get(node.id) || null;
                  setSelectedNode(found);
                }}
              >
                <Background gap={18} size={1} color="#1e293b" />
                <Controls />
                <MiniMap nodeStrokeWidth={3} zoomable pannable />
              </ReactFlow>
            )}
          </div>

          {/* Node Inspector */}
          <div className="vault-card p-4 flex flex-col gap-3 h-[580px] overflow-y-auto">
            <h2 className="font-semibold text-sm">Node Inspector</h2>
            {!selectedNode ? (
              <p className="text-xs text-slate-500">
                Click any node in the graph to inspect its type, connected concepts, and supporting document evidence.
              </p>
            ) : (
              <>
                <div className="rounded-xl bg-slate-100 dark:bg-slate-900/70 p-3">
                  <span className="text-[10px] uppercase tracking-wider text-vault-electric font-semibold">
                    {selectedNode.entity_type}
                  </span>
                  <h3 className="font-semibold text-sm mt-0.5">{selectedNode.label}</h3>
                  {selectedNode.description && (
                    <p className="text-xs text-slate-500 mt-1.5 line-clamp-4">
                      {selectedNode.description}
                    </p>
                  )}
                  {selectedNode.document_id && (
                    <Link
                      href={`/documents/${selectedNode.document_id}`}
                      className="mt-2.5 inline-block text-xs font-medium text-vault-violet hover:underline"
                    >
                      Open Document →
                    </Link>
                  )}
                </div>

                <div>
                  <p className="text-xs font-medium text-slate-400 mb-2">
                    Connections ({connectedEdges.length})
                  </p>
                  <div className="space-y-2">
                    {connectedEdges.map((edge) => {
                      const otherId = edge.source === selectedNode.id ? edge.target : edge.source;
                      const other = nodeMap.get(otherId);
                      return (
                        <div
                          key={edge.id}
                          onClick={() => other && setSelectedNode(other)}
                          className="rounded-xl border border-slate-200 dark:border-slate-800 p-2.5 text-xs cursor-pointer hover:border-vault-violet/50"
                        >
                          <div className="flex items-center justify-between">
                            <span className="font-medium">{other?.label || otherId}</span>
                            <span className="text-[10px] text-slate-400">
                              {edge.is_ai_generated ? "AI-suggested" : "Verified"}
                            </span>
                          </div>
                          <p className="text-[11px] text-vault-violet mt-0.5">
                            {edge.relationship_type.replace(/_/g, " ")} ({Math.round(edge.confidence * 100)}%)
                          </p>
                          {edge.evidence && (
                            <p className="text-[11px] text-slate-500 mt-1 line-clamp-2">
                              “{edge.evidence}”
                            </p>
                          )}
                        </div>
                      );
                    })}
                  </div>
                </div>
              </>
            )}
          </div>
        </div>
      </div>
    </AppShell>
  );
}
