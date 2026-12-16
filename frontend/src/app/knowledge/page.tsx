"use client";

import React, { Suspense, useCallback, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import {
  BookOpen,
  CheckCircle2,
  FileDiff,
  FileText,
  HelpCircle,
  Layers,
  Loader2,
  RotateCw,
  Sparkles,
  Trash2,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { api } from "@/services/api";
import type {
  CompareDocumentsResponse,
  DocumentItem,
  Flashcard,
  NotesResponse,
  Quiz,
  QuizSubmitResponse,
  SummarizeResponse,
} from "@/types";

type StudyTab = "summarize" | "notes" | "flashcards" | "quiz" | "compare";

function KnowledgeStudioContent() {
  const params = useSearchParams();
  const initialDoc = params.get("doc") || "";

  const [docs, setDocs] = useState<DocumentItem[]>([]);
  const [selectedDocId, setSelectedDocId] = useState(initialDoc);
  const [compareDocBId, setCompareDocBId] = useState("");
  const [activeTab, setActiveTab] = useState<StudyTab>("summarize");
  const [busy, setBusy] = useState(false);

  // Summarizer
  const [summaryMode, setSummaryMode] = useState<"short" | "detailed" | "takeaways">("detailed");
  const [summaryResult, setSummaryResult] = useState<SummarizeResponse | null>(null);

  // Notes
  const [focusTopic, setFocusTopic] = useState("");
  const [notesResult, setNotesResult] = useState<NotesResponse | null>(null);

  // Flashcards
  const [flashcards, setFlashcards] = useState<Flashcard[]>([]);
  const [flippedIds, setFlippedIds] = useState<Record<string, boolean>>({});

  // Quiz
  const [quizzes, setQuizzes] = useState<Quiz[]>([]);
  const [activeQuiz, setActiveQuiz] = useState<Quiz | null>(null);
  const [quizAnswers, setQuizAnswers] = useState<Record<string, string>>({});
  const [quizResult, setQuizResult] = useState<QuizSubmitResponse | null>(null);

  // Compare
  const [compareResult, setCompareResult] = useState<CompareDocumentsResponse | null>(null);

  const loadAll = useCallback(async () => {
    const [docRes, fcs, qzs] = await Promise.all([
      api.listDocuments({ status: "indexed", page_size: 100 }),
      api.listFlashcards(),
      api.listQuizzes(),
    ]);
    setDocs(docRes.items);
    setFlashcards(fcs);
    setQuizzes(qzs);
    if (!selectedDocId && docRes.items.length > 0) {
      setSelectedDocId(docRes.items[0].id);
    }
    if (!compareDocBId && docRes.items.length > 1) {
      setCompareDocBId(docRes.items[1].id);
    }
  }, [selectedDocId, compareDocBId]);

  useEffect(() => {
    loadAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const runSummarize = async () => {
    if (!selectedDocId) return;
    setBusy(true);
    try {
      const res = await api.summarizeDocument(selectedDocId, summaryMode);
      setSummaryResult(res);
    } finally {
      setBusy(false);
    }
  };

  const runNotes = async () => {
    if (!selectedDocId) return;
    setBusy(true);
    try {
      const res = await api.generateNotes(selectedDocId, focusTopic || undefined);
      setNotesResult(res);
    } finally {
      setBusy(false);
    }
  };

  const runFlashcards = async () => {
    if (!selectedDocId) return;
    setBusy(true);
    try {
      await api.generateFlashcards(selectedDocId, 6);
      const updated = await api.listFlashcards();
      setFlashcards(updated);
    } finally {
      setBusy(false);
    }
  };

  const runQuiz = async () => {
    if (!selectedDocId) return;
    setBusy(true);
    setQuizResult(null);
    setQuizAnswers({});
    try {
      const q = await api.generateQuiz(selectedDocId, 5, true);
      setActiveQuiz(q);
      setQuizzes((prev) => [q, ...prev]);
    } finally {
      setBusy(false);
    }
  };

  const submitQuiz = async () => {
    if (!activeQuiz) return;
    setBusy(true);
    try {
      const res = await api.submitQuiz(activeQuiz.id, quizAnswers);
      setQuizResult(res);
      const qzs = await api.listQuizzes();
      setQuizzes(qzs);
    } finally {
      setBusy(false);
    }
  };

  const runCompare = async () => {
    if (!selectedDocId || !compareDocBId || selectedDocId === compareDocBId) return;
    setBusy(true);
    try {
      const res = await api.compareDocuments(selectedDocId, compareDocBId);
      setCompareResult(res);
    } finally {
      setBusy(false);
    }
  };

  const tabs: { id: StudyTab; label: string; icon: React.ComponentType<{ className?: string }> }[] = [
    { id: "summarize", label: "Summarizer", icon: FileText },
    { id: "notes", label: "Notes Generator", icon: BookOpen },
    { id: "flashcards", label: "Flashcards", icon: Layers },
    { id: "quiz", label: "Quiz Studio", icon: HelpCircle },
    { id: "compare", label: "Compare Docs", icon: FileDiff },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">My Knowledge — AI Study Workspace</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Generate source-grounded summaries, structured study notes, flashcards, quizzes, and comparisons.
        </p>
      </div>

      {/* Document selector & Tabs */}
      <div className="vault-card p-4 space-y-4">
        <div className="flex flex-col md:flex-row md:items-center gap-3">
          <div className="flex-1">
            <label className="block text-[11px] text-slate-500 mb-1">Source Document</label>
            <select
              value={selectedDocId}
              onChange={(e) => setSelectedDocId(e.target.value)}
              className="w-full rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 px-3 py-2 text-sm"
            >
              {docs.length === 0 ? (
                <option value="">No indexed documents available</option>
              ) : (
                docs.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.title} ({d.file_type.toUpperCase()})
                  </option>
                ))
              )}
            </select>
          </div>

          {activeTab === "compare" && (
            <div className="flex-1">
              <label className="block text-[11px] text-slate-500 mb-1">Compare With Document</label>
              <select
                value={compareDocBId}
                onChange={(e) => setCompareDocBId(e.target.value)}
                className="w-full rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 px-3 py-2 text-sm"
              >
                {docs.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.title} ({d.file_type.toUpperCase()})
                  </option>
                ))}
              </select>
            </div>
          )}
        </div>

        <div className="flex flex-wrap gap-2">
          {tabs.map((t) => {
            const Icon = t.icon;
            const active = activeTab === t.id;
            return (
              <button
                key={t.id}
                onClick={() => setActiveTab(t.id)}
                className={`inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-semibold transition ${
                  active
                    ? "bg-vault-violet text-white shadow-glow"
                    : "bg-slate-100 dark:bg-slate-900 text-slate-500 hover:text-white"
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {t.label}
              </button>
            );
          })}
        </div>
      </div>

      {/* Tab Content */}
      {activeTab === "summarize" && (
        <div className="vault-card p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              {(["short", "detailed", "takeaways"] as const).map((m) => (
                <button
                  key={m}
                  onClick={() => setSummaryMode(m)}
                  className={`rounded-lg px-3 py-1.5 text-xs font-medium capitalize ${
                    summaryMode === m
                      ? "bg-vault-electric/20 text-vault-electric border border-vault-electric/40"
                      : "bg-slate-100 dark:bg-slate-800 text-slate-400"
                  }`}
                >
                  {m}
                </button>
              ))}
            </div>
            <button
              onClick={runSummarize}
              disabled={!selectedDocId || busy}
              className="inline-flex items-center gap-2 rounded-xl bg-vault-violet px-4 py-2 text-xs font-semibold text-white disabled:opacity-50"
            >
              {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
              Generate Summary
            </button>
          </div>

          {summaryResult && (
            <div className="space-y-4 pt-2">
              <div className="rounded-xl bg-slate-50 dark:bg-slate-900/70 p-4 text-sm leading-relaxed">
                {summaryResult.summary}
              </div>
              {summaryResult.key_takeaways.length > 0 && (
                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-vault-violet mb-2">
                    Key Takeaways
                  </h3>
                  <ul className="space-y-1.5 list-disc pl-5 text-sm text-slate-600 dark:text-slate-300">
                    {summaryResult.key_takeaways.map((item, i) => (
                      <li key={i}>{item}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {activeTab === "notes" && (
        <div className="vault-card p-6 space-y-4">
          <div className="flex flex-wrap items-center gap-3">
            <input
              value={focusTopic}
              onChange={(e) => setFocusTopic(e.target.value)}
              placeholder="Optional focus topic (e.g., optimization, evaluation)..."
              className="flex-1 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 px-3 py-2 text-xs"
            />
            <button
              onClick={runNotes}
              disabled={!selectedDocId || busy}
              className="inline-flex items-center gap-2 rounded-xl bg-vault-violet px-4 py-2 text-xs font-semibold text-white disabled:opacity-50"
            >
              {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <BookOpen className="h-4 w-4" />}
              Generate Structured Notes
            </button>
          </div>

          {notesResult && (
            <div className="space-y-5 pt-2">
              {notesResult.highlighted_concepts.length > 0 && (
                <div className="flex flex-wrap gap-1.5">
                  {notesResult.highlighted_concepts.map((c) => (
                    <span
                      key={c}
                      className="rounded-full bg-vault-violet/15 border border-vault-violet/30 px-3 py-1 text-xs font-medium text-vault-violet"
                    >
                      {c}
                    </span>
                  ))}
                </div>
              )}

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {notesResult.sections.map((sec, idx) => (
                  <div
                    key={idx}
                    className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/50 p-4"
                  >
                    <h3 className="font-semibold text-sm text-vault-electric mb-2">{sec.heading}</h3>
                    <ul className="space-y-1.5 text-xs list-disc pl-4 text-slate-600 dark:text-slate-300">
                      {sec.bullets.map((b, bi) => (
                        <li key={bi}>{b}</li>
                      ))}
                    </ul>
                  </div>
                ))}
              </div>

              {notesResult.definitions.length > 0 && (
                <div>
                  <h3 className="text-xs font-semibold uppercase text-slate-400 mb-2">Definitions</h3>
                  <div className="space-y-2">
                    {notesResult.definitions.map((d, i) => (
                      <div key={i} className="rounded-xl bg-slate-100 dark:bg-slate-900 p-3 text-xs">
                        <span className="font-semibold text-white">{d.term}: </span>
                        <span className="text-slate-400">{d.definition}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {activeTab === "flashcards" && (
        <div className="space-y-4">
          <div className="vault-card p-4 flex items-center justify-between">
            <span className="text-sm font-semibold">{flashcards.length} Saved Flashcard(s)</span>
            <button
              onClick={runFlashcards}
              disabled={!selectedDocId || busy}
              className="inline-flex items-center gap-2 rounded-xl bg-vault-violet px-4 py-2 text-xs font-semibold text-white disabled:opacity-50"
            >
              {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Layers className="h-4 w-4" />}
              Generate 6 Flashcards
            </button>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {flashcards.map((fc) => {
              const flipped = !!flippedIds[fc.id];
              return (
                <div
                  key={fc.id}
                  onClick={() => setFlippedIds((p) => ({ ...p, [fc.id]: !p[fc.id] }))}
                  className="vault-card p-5 cursor-pointer hover:border-vault-violet/50 transition flex flex-col justify-between min-h-[190px]"
                >
                  <div>
                    <div className="flex items-center justify-between text-[11px] text-slate-500 mb-2">
                      <span className="uppercase font-semibold text-vault-electric">
                        {flipped ? "Answer" : "Question"} • {fc.difficulty}
                      </span>
                      <span className="flex items-center gap-1">
                        <RotateCw className="h-3 w-3" /> Flip
                      </span>
                    </div>
                    <p className="text-sm leading-relaxed">
                      {flipped ? fc.answer : fc.question}
                    </p>
                  </div>

                  <div
                    className="mt-4 pt-3 border-t border-slate-200 dark:border-slate-800 flex items-center justify-between text-[11px]"
                    onClick={(e) => e.stopPropagation()}
                  >
                    <span className="text-slate-500">
                      Reviews: {fc.review_count} • Mastery: {Math.round(fc.mastery_score * 100)}%
                    </span>
                    <div className="flex items-center gap-2">
                      <button
                        onClick={async () => {
                          const updated = await api.updateFlashcard(fc.id, {
                            increment_review: true,
                            mastery_score: Math.min(1, fc.mastery_score + 0.25),
                          });
                          setFlashcards((prev) => prev.map((x) => (x.id === fc.id ? updated : x)));
                        }}
                        className="text-emerald-400 hover:underline font-medium"
                      >
                        Got it
                      </button>
                      <button
                        onClick={async () => {
                          await api.deleteFlashcard(fc.id);
                          setFlashcards((prev) => prev.filter((x) => x.id !== fc.id));
                        }}
                        className="text-slate-400 hover:text-rose-400"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {activeTab === "quiz" && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="vault-card p-5 lg:col-span-2 space-y-5">
            <div className="flex items-center justify-between">
              <h2 className="font-semibold text-base">
                {activeQuiz ? activeQuiz.title : "Interactive Quiz Generator"}
              </h2>
              <button
                onClick={runQuiz}
                disabled={!selectedDocId || busy}
                className="inline-flex items-center gap-2 rounded-xl bg-vault-violet px-4 py-2 text-xs font-semibold text-white disabled:opacity-50"
              >
                {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <HelpCircle className="h-4 w-4" />}
                Generate Quiz
              </button>
            </div>

            {activeQuiz ? (
              <div className="space-y-4">
                {activeQuiz.questions.map((q, idx) => {
                  const graded = quizResult?.results.find((r) => r.question_id === q.id);
                  return (
                    <div
                      key={q.id}
                      className="rounded-xl border border-slate-200 dark:border-slate-800 p-4 space-y-2.5"
                    >
                      <p className="text-sm font-medium">
                        {idx + 1}. {q.question}
                      </p>
                      {q.question_type === "mcq" ? (
                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                          {q.options.map((opt) => (
                            <label
                              key={opt}
                              className={`flex items-center gap-2 rounded-lg border px-3 py-2 text-xs cursor-pointer ${
                                quizAnswers[q.id] === opt
                                  ? "border-vault-violet bg-vault-violet/15"
                                  : "border-slate-200 dark:border-slate-800"
                              }`}
                            >
                              <input
                                type="radio"
                                name={q.id}
                                value={opt}
                                checked={quizAnswers[q.id] === opt}
                                onChange={() => setQuizAnswers((p) => ({ ...p, [q.id]: opt }))}
                              />
                              <span>{opt}</span>
                            </label>
                          ))}
                        </div>
                      ) : (
                        <textarea
                          rows={2}
                          value={quizAnswers[q.id] || ""}
                          onChange={(e) => setQuizAnswers((p) => ({ ...p, [q.id]: e.target.value }))}
                          placeholder="Type your short answer..."
                          className="w-full rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 p-2.5 text-xs"
                        />
                      )}

                      {graded && (
                        <div
                          className={`rounded-lg p-2.5 text-xs ${
                            graded.is_correct
                              ? "bg-emerald-500/10 text-emerald-400"
                              : "bg-rose-500/10 text-rose-400"
                          }`}
                        >
                          <p className="font-semibold">
                            {graded.is_correct ? "Correct!" : `Expected: ${graded.correct_answer}`}
                          </p>
                          <p className="mt-1 opacity-90">{graded.explanation}</p>
                        </div>
                      )}
                    </div>
                  );
                })}

                {quizResult ? (
                  <div className="rounded-xl bg-vault-violet/15 border border-vault-violet/30 p-4 flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <CheckCircle2 className="h-5 w-5 text-emerald-400" />
                      <span className="font-semibold text-sm">
                        Score: {quizResult.score}% ({quizResult.correct_count}/{quizResult.total_questions})
                      </span>
                    </div>
                  </div>
                ) : (
                  <button
                    onClick={submitQuiz}
                    disabled={busy}
                    className="rounded-xl bg-emerald-600 hover:bg-emerald-500 px-5 py-2.5 text-xs font-semibold text-white"
                  >
                    Submit Quiz Answers
                  </button>
                )}
              </div>
            ) : (
              <p className="text-xs text-slate-500 py-8 text-center">
                Select a document and click Generate Quiz to test your retention.
              </p>
            )}
          </div>

          <div className="vault-card p-5 space-y-3 h-fit">
            <h3 className="font-semibold text-sm">Past Quizzes</h3>
            {quizzes.length === 0 ? (
              <p className="text-xs text-slate-500">No quizzes generated yet.</p>
            ) : (
              <div className="space-y-2">
                {quizzes.map((qz) => (
                  <button
                    key={qz.id}
                    onClick={() => {
                      setActiveQuiz(qz);
                      setQuizResult(null);
                      setQuizAnswers({});
                    }}
                    className="w-full text-left rounded-xl border border-slate-200 dark:border-slate-800 p-3 hover:border-vault-violet/50 text-xs"
                  >
                    <p className="font-medium truncate">{qz.title}</p>
                    <p className="text-[11px] text-slate-500 mt-0.5">
                      {qz.total_questions} questions •{" "}
                      {qz.score !== null && qz.score !== undefined ? `Score: ${qz.score}%` : "Not completed"}
                    </p>
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {activeTab === "compare" && (
        <div className="vault-card p-6 space-y-4">
          <div className="flex items-center justify-between">
            <span className="text-sm font-semibold">Side-by-Side Document Intelligence</span>
            <button
              onClick={runCompare}
              disabled={!selectedDocId || !compareDocBId || selectedDocId === compareDocBId || busy}
              className="inline-flex items-center gap-2 rounded-xl bg-vault-violet px-4 py-2 text-xs font-semibold text-white disabled:opacity-50"
            >
              {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileDiff className="h-4 w-4" />}
              Compare Documents
            </button>
          </div>

          {compareResult && (
            <div className="space-y-4 pt-2">
              <div className="rounded-xl bg-slate-100 dark:bg-slate-900 p-4 flex flex-wrap items-center justify-between gap-2">
                <span className="text-sm font-semibold">
                  {compareResult.document_a_title} ↔ {compareResult.document_b_title}
                </span>
                <span className="rounded-full bg-vault-electric/15 text-vault-electric px-3 py-1 text-xs font-semibold">
                  Semantic Similarity: {(compareResult.semantic_similarity * 100).toFixed(1)}%
                </span>
              </div>

              <p className="text-sm text-slate-600 dark:text-slate-300">{compareResult.synthesis}</p>

              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <div className="rounded-xl border border-slate-200 dark:border-slate-800 p-4">
                  <h4 className="text-xs font-semibold text-emerald-400 mb-2">Similarities</h4>
                  <ul className="space-y-1.5 text-xs list-disc pl-4">
                    {compareResult.similarities.map((s, i) => (
                      <li key={i}>{s}</li>
                    ))}
                  </ul>
                </div>
                <div className="rounded-xl border border-slate-200 dark:border-slate-800 p-4">
                  <h4 className="text-xs font-semibold text-sky-400 mb-2">Key Differences</h4>
                  <ul className="space-y-1.5 text-xs list-disc pl-4">
                    {compareResult.differences.map((d, i) => (
                      <li key={i}>{d}</li>
                    ))}
                  </ul>
                </div>
                <div className="rounded-xl border border-slate-200 dark:border-slate-800 p-4">
                  <h4 className="text-xs font-semibold text-amber-400 mb-2">Potential Conflicts</h4>
                  <ul className="space-y-1.5 text-xs list-disc pl-4">
                    {compareResult.potential_conflicts.map((c, i) => (
                      <li key={i}>{c}</li>
                    ))}
                  </ul>
                </div>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export default function KnowledgeStudioPage() {
  return (
    <AppShell>
      <Suspense fallback={<div className="p-8 text-sm text-slate-400">Loading study studio...</div>}>
        <KnowledgeStudioContent />
      </Suspense>
    </AppShell>
  );
}
