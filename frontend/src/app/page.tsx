"use client";

import React, { useEffect } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { motion } from "framer-motion";
import { ArrowRight, Brain, FileSearch, Network, ShieldCheck, Sparkles } from "lucide-react";
import { useAuth } from "@/context/AuthContext";

export default function HomePage() {
  const { user, loading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!loading && user) {
      router.replace("/dashboard");
    }
  }, [loading, user, router]);

  return (
    <div className="min-h-screen bg-[#070b14] text-slate-100 flex flex-col">
      <header className="border-b border-slate-800/80 px-6 py-4 flex items-center justify-between max-w-7xl mx-auto w-full">
        <div className="flex items-center gap-2.5">
          <div className="h-9 w-9 rounded-xl bg-gradient-to-br from-vault-violet to-vault-electric flex items-center justify-center text-white shadow-glow">
            <Brain className="h-5 w-5" />
          </div>
          <span className="font-bold text-lg tracking-tight">MindVault AI</span>
        </div>
        <div className="flex items-center gap-3">
          <Link
            href="/login"
            className="rounded-xl px-4 py-2 text-sm font-medium text-slate-300 hover:text-white transition"
          >
            Sign In
          </Link>
          <Link
            href="/register"
            className="rounded-xl bg-vault-violet px-4 py-2 text-sm font-medium text-white hover:bg-violet-600 transition shadow-glow"
          >
            Get Started
          </Link>
        </div>
      </header>

      <main className="flex-1 flex flex-col items-center justify-center px-6 py-16 text-center max-w-5xl mx-auto">
        <motion.div
          initial={{ opacity: 0, y: 18 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5 }}
        >
          <span className="inline-flex items-center gap-2 rounded-full border border-vault-violet/30 bg-vault-violet/10 px-4 py-1.5 text-xs font-medium text-violet-300 mb-6">
            <Sparkles className="h-3.5 w-3.5 text-vault-electric" />
            AI-Powered Personal Knowledge OS
          </span>
          <h1 className="text-4xl sm:text-6xl font-bold tracking-tight leading-tight bg-gradient-to-b from-white to-slate-400 bg-clip-text text-transparent">
            Your Knowledge.
            <br />
            Connected. Understood.
          </h1>
          <p className="mt-5 text-base sm:text-lg text-slate-400 max-w-2xl mx-auto">
            Upload research papers, notes, PDFs, DOCX, and images. MindVault AI indexes your library
            with vector embeddings, builds a live knowledge graph, and answers questions with verified citations.
          </p>

          <div className="mt-8 flex flex-wrap items-center justify-center gap-4">
            <Link
              href="/register"
              className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-vault-violet to-indigo-600 px-6 py-3 text-sm font-semibold text-white shadow-glow hover:opacity-95 transition"
            >
              Create Your Vault
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              href="/login"
              className="inline-flex items-center gap-2 rounded-xl border border-slate-700 bg-slate-900/70 px-6 py-3 text-sm font-semibold text-slate-200 hover:bg-slate-800 transition"
            >
              Sign In to Workspace
            </Link>
          </div>
        </motion.div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-5 mt-16 w-full text-left">
          <div className="rounded-2xl border border-slate-800/90 bg-[#0d1322] p-6">
            <FileSearch className="h-6 w-6 text-vault-electric mb-3" />
            <h3 className="font-semibold text-white mb-1.5">Hybrid Semantic Search & RAG</h3>
            <p className="text-xs text-slate-400 leading-relaxed">
              Combines vector similarity with full-text ranking and clickable page-level source citations.
            </p>
          </div>
          <div className="rounded-2xl border border-slate-800/90 bg-[#0d1322] p-6">
            <Network className="h-6 w-6 text-vault-violet mb-3" />
            <h3 className="font-semibold text-white mb-1.5">Interactive Knowledge Graph</h3>
            <p className="text-xs text-slate-400 leading-relaxed">
              Automatically discovers concepts, topics, and cross-document relationships you can visually explore.
            </p>
          </div>
          <div className="rounded-2xl border border-slate-800/90 bg-[#0d1322] p-6">
            <ShieldCheck className="h-6 w-6 text-emerald-400 mb-3" />
            <h3 className="font-semibold text-white mb-1.5">Private Study Workspace</h3>
            <p className="text-xs text-slate-400 leading-relaxed">
              Generate grounded summaries, structured notes, flashcards, quizzes, and document comparisons.
            </p>
          </div>
        </div>
      </main>
    </div>
  );
}
