"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  Check,
  Copy,
  FileText,
  Loader2,
  MessageSquarePlus,
  Send,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { api } from "@/services/api";
import type { ChatMessage, Citation, Collection, ConversationSummary } from "@/types";

export default function AssistantPage() {
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [activeConvId, setActiveConvId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [followUps, setFollowUps] = useState<string[]>([]);
  const [collections, setCollections] = useState<Collection[]>([]);
  const [selectedCollection, setSelectedCollection] = useState<string>("");

  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [previewCitation, setPreviewCitation] = useState<Citation | null>(null);
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const endRef = useRef<HTMLDivElement>(null);

  const loadSidebar = useCallback(async () => {
    const [convs, cols] = await Promise.all([
      api.listConversations(),
      api.listCollections(),
    ]);
    setConversations(convs);
    setCollections(cols);
  }, []);

  useEffect(() => {
    loadSidebar();
  }, [loadSidebar]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, streaming]);

  const openConversation = async (id: string) => {
    setActiveConvId(id);
    const detail = await api.getConversation(id);
    setMessages(detail.messages);
    setFollowUps([]);
  };

  const startNewChat = () => {
    setActiveConvId(null);
    setMessages([]);
    setFollowUps([]);
  };

  const deleteConv = async (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    await api.deleteConversation(id);
    if (activeConvId === id) {
      startNewChat();
    }
    loadSidebar();
  };

  const sendQuery = async (textOverride?: string) => {
    const q = (textOverride ?? input).trim();
    if (!q || streaming) return;
    setInput("");
    setFollowUps([]);

    const tempUserId = `u-${Date.now()}`;
    const tempAssistantId = `a-${Date.now()}`;
    setMessages((prev) => [
      ...prev,
      {
        id: tempUserId,
        role: "user",
        content: q,
        citations: [],
        created_at: new Date().toISOString(),
      },
      {
        id: tempAssistantId,
        role: "assistant",
        content: "",
        citations: [],
        created_at: new Date().toISOString(),
      },
    ]);

    setStreaming(true);
    try {
      await api.streamChat(
        {
          query: q,
          conversation_id: activeConvId || undefined,
          collection_id: selectedCollection || undefined,
        },
        {
          onToken: (tok) => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === tempAssistantId ? { ...m, content: m.content + tok } : m
              )
            );
          },
          onDone: (meta) => {
            setActiveConvId(meta.conversation_id);
            setMessages((prev) =>
              prev.map((m) =>
                m.id === tempAssistantId
                  ? { ...m, id: meta.message_id, citations: meta.citations }
                  : m
              )
            );
            setFollowUps(meta.follow_up_questions || []);
            loadSidebar();
          },
        }
      );
    } catch {
      setMessages((prev) =>
        prev.map((m) =>
          m.id === tempAssistantId
            ? { ...m, content: "Failed to reach AI Assistant. Please try again." }
            : m
        )
      );
    } finally {
      setStreaming(false);
    }
  };

  const copyAnswer = (msg: ChatMessage) => {
    navigator.clipboard.writeText(msg.content);
    setCopiedId(msg.id);
    setTimeout(() => setCopiedId(null), 1500);
  };

  return (
    <AppShell>
      <div className="grid grid-cols-1 lg:grid-cols-4 gap-5 h-[calc(100vh-8.5rem)] min-h-[540px]">
        {/* Conversation History Sidebar */}
        <div className="vault-card p-4 flex flex-col overflow-hidden">
          <button
            onClick={startNewChat}
            className="w-full flex items-center justify-center gap-2 rounded-xl bg-vault-violet px-3 py-2 text-xs font-semibold text-white hover:bg-violet-600 transition mb-3"
          >
            <MessageSquarePlus className="h-4 w-4" />
            New Conversation
          </button>

          <div className="mb-3">
            <label className="block text-[11px] text-slate-500 mb-1">Scope to Collection</label>
            <select
              value={selectedCollection}
              onChange={(e) => setSelectedCollection(e.target.value)}
              className="w-full rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 px-2.5 py-1.5 text-xs"
            >
              <option value="">Entire Knowledge Vault</option>
              {collections.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          </div>

          <div className="flex-1 overflow-y-auto space-y-1.5">
            {conversations.length === 0 ? (
              <p className="text-xs text-slate-500 text-center py-6">No saved conversations yet.</p>
            ) : (
              conversations.map((c) => (
                <div
                  key={c.id}
                  onClick={() => openConversation(c.id)}
                  className={`group flex items-center justify-between rounded-xl px-3 py-2 text-xs cursor-pointer transition ${
                    activeConvId === c.id
                      ? "bg-vault-violet/15 text-vault-violet border border-vault-violet/30"
                      : "hover:bg-slate-100 dark:hover:bg-slate-800/60"
                  }`}
                >
                  <span className="truncate pr-2 font-medium">{c.title}</span>
                  <button
                    onClick={(e) => deleteConv(c.id, e)}
                    className="opacity-60 group-hover:opacity-100 text-slate-400 hover:text-rose-400"
                    title="Delete conversation"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))
            )}
          </div>
        </div>

        {/* Main Chat Panel */}
        <div className="vault-card lg:col-span-3 flex flex-col overflow-hidden">
          <div className="px-5 py-3.5 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-vault-violet" />
              <span className="font-semibold text-sm">AI Knowledge Assistant (Grounded RAG)</span>
            </div>
            {messages.length > 0 && (
              <button
                onClick={startNewChat}
                className="text-xs text-slate-500 hover:text-slate-200"
              >
                Clear View
              </button>
            )}
          </div>

          <div className="flex-1 overflow-y-auto p-5 space-y-5">
            {messages.length === 0 ? (
              <div className="h-full flex flex-col items-center justify-center text-center max-w-lg mx-auto">
                <Sparkles className="h-10 w-10 text-vault-violet mb-3" />
                <h2 className="font-semibold text-base">Ask Your Second Brain</h2>
                <p className="text-xs text-slate-500 dark:text-slate-400 mt-1 mb-5">
                  Answers are grounded strictly in your uploaded documents with clickable page citations.
                </p>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 w-full">
                  {[
                    "Summarize my uploaded notes and key concepts.",
                    "What are the main topics across my documents?",
                    "Explain the difference between key methods in my library.",
                    "Generate revision highlights from my recent uploads.",
                  ].map((prompt) => (
                    <button
                      key={prompt}
                      onClick={() => sendQuery(prompt)}
                      className="text-left rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/60 p-3 text-xs hover:border-vault-violet/50 transition"
                    >
                      {prompt}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              messages.map((msg) => (
                <div
                  key={msg.id}
                  className={`flex flex-col ${
                    msg.role === "user" ? "items-end" : "items-start"
                  }`}
                >
                  <div
                    className={`max-w-[88%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                      msg.role === "user"
                        ? "bg-vault-violet text-white"
                        : "bg-slate-100 dark:bg-slate-900/90 border border-slate-200 dark:border-slate-800"
                    }`}
                  >
                    {msg.content ? (
                      <div className="whitespace-pre-wrap">{msg.content}</div>
                    ) : (
                      <span className="inline-flex items-center gap-2 text-xs text-slate-400">
                        <Loader2 className="h-3.5 w-3.5 animate-spin" />
                        Retrieving knowledge & synthesizing...
                      </span>
                    )}

                    {msg.role === "assistant" && msg.content && (
                      <div className="mt-3 pt-2 border-t border-slate-200/70 dark:border-slate-800 flex items-center justify-between gap-2">
                        <span className="text-[11px] text-slate-500">
                          {msg.citations.length > 0
                            ? `${msg.citations.length} verified source(s)`
                            : "No matching source citations"}
                        </span>
                        <button
                          onClick={() => copyAnswer(msg)}
                          className="inline-flex items-center gap-1 text-[11px] text-slate-400 hover:text-white"
                        >
                          {copiedId === msg.id ? (
                            <>
                              <Check className="h-3 w-3 text-emerald-400" /> Copied
                            </>
                          ) : (
                            <>
                              <Copy className="h-3 w-3" /> Copy
                            </>
                          )}
                        </button>
                      </div>
                    )}
                  </div>

                  {msg.citations && msg.citations.length > 0 && (
                    <div className="mt-2 flex flex-wrap gap-2 max-w-[88%]">
                      {msg.citations.map((cit, idx) => (
                        <button
                          key={`${cit.chunk_id}-${idx}`}
                          onClick={() => setPreviewCitation(cit)}
                          className="inline-flex items-center gap-1.5 rounded-lg border border-vault-electric/30 bg-vault-electric/10 px-2.5 py-1 text-[11px] font-medium text-sky-400 hover:bg-vault-electric/20 transition"
                        >
                          <FileText className="h-3 w-3" />
                          <span>
                            [Source {idx + 1}] {cit.document_title}
                            {cit.page_number ? ` (p.${cit.page_number})` : ""}
                          </span>
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              ))
            )}

            {followUps.length > 0 && !streaming && (
              <div className="flex flex-wrap gap-2 pt-2">
                {followUps.map((fq) => (
                  <button
                    key={fq}
                    onClick={() => sendQuery(fq)}
                    className="rounded-full border border-vault-violet/30 bg-vault-violet/10 px-3 py-1 text-xs text-vault-violet hover:bg-vault-violet/20 transition"
                  >
                    + {fq}
                  </button>
                ))}
              </div>
            )}
            <div ref={endRef} />
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              sendQuery();
            }}
            className="p-4 border-t border-slate-200 dark:border-slate-800 flex items-center gap-2"
          >
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask a question grounded in your documents..."
              className="flex-1 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-vault-violet/50"
            />
            <button
              type="submit"
              disabled={!input.trim() || streaming}
              className="inline-flex items-center gap-2 rounded-xl bg-vault-violet px-4 py-2.5 text-sm font-medium text-white hover:bg-violet-600 disabled:opacity-50"
            >
              {streaming ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
              <span className="hidden sm:inline">Send</span>
            </button>
          </form>
        </div>
      </div>

      {/* Source Citation Preview Drawer */}
      {previewCitation && (
        <div className="fixed inset-0 z-50 flex justify-end bg-black/50 backdrop-blur-sm">
          <div className="w-full max-w-md bg-white dark:bg-[#0d1322] h-full p-6 border-l border-slate-800 flex flex-col justify-between shadow-2xl">
            <div className="space-y-4 overflow-y-auto">
              <div className="flex items-center justify-between">
                <h3 className="font-semibold text-base">Source Citation Preview</h3>
                <button
                  onClick={() => setPreviewCitation(null)}
                  className="rounded-lg p-1.5 hover:bg-slate-100 dark:hover:bg-slate-800"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
              <div className="rounded-xl bg-slate-100 dark:bg-slate-900 p-4 space-y-2">
                <p className="text-sm font-semibold">{previewCitation.document_title}</p>
                <p className="text-xs text-slate-500">
                  {previewCitation.page_number ? `Page ${previewCitation.page_number} • ` : ""}
                  Relevance Score: {(previewCitation.score * 100).toFixed(1)}%
                </p>
              </div>
              <div>
                <p className="text-xs font-medium text-slate-400 mb-1.5">Retrieved Passage</p>
                <div className="rounded-xl border border-slate-200 dark:border-slate-800 p-4 text-sm leading-relaxed">
                  {previewCitation.excerpt}
                </div>
              </div>
            </div>

            <Link
              href={`/documents/${previewCitation.document_id}`}
              className="w-full text-center rounded-xl bg-vault-violet py-2.5 text-sm font-semibold text-white"
            >
              Open Full Document
            </Link>
          </div>
        </div>
      )}
    </AppShell>
  );
}
