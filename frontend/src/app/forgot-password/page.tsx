"use client";

import React, { useState } from "react";
import Link from "next/link";
import { Brain, CheckCircle2, Loader2 } from "lucide-react";
import { api, ApiError } from "@/services/api";

export default function ForgotPasswordPage() {
  const [step, setStep] = useState<"request" | "confirm" | "done">("request");
  const [email, setEmail] = useState("");
  const [token, setToken] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [previewToken, setPreviewToken] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleRequest = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await api.requestPasswordReset(email);
      if (res.reset_token_preview) {
        setPreviewToken(res.reset_token_preview);
        setToken(res.reset_token_preview);
      }
      setStep("confirm");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Request failed");
    } finally {
      setLoading(false);
    }
  };

  const handleConfirm = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      await api.confirmPasswordReset(token, newPassword);
      setStep("done");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Reset failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-[#070b14] text-slate-100 p-4">
      <div className="w-full max-w-md rounded-2xl border border-slate-800 bg-[#0d1322] p-8 shadow-2xl">
        <div className="flex items-center gap-2.5 mb-6">
          <Brain className="h-6 w-6 text-vault-violet" />
          <h1 className="text-lg font-bold">Reset Your Password</h1>
        </div>

        {step === "request" && (
          <form onSubmit={handleRequest} className="space-y-4">
            <p className="text-xs text-slate-400">
              Enter your registered email address to generate a password reset token.
            </p>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
              className="w-full rounded-xl border border-slate-700 bg-slate-900 px-4 py-2.5 text-sm"
            />
            {error && <p className="text-xs text-rose-400">{error}</p>}
            <button
              type="submit"
              disabled={loading}
              className="w-full rounded-xl bg-vault-violet py-2.5 text-sm font-semibold text-white flex justify-center items-center gap-2"
            >
              {loading && <Loader2 className="h-4 w-4 animate-spin" />}
              Request Reset Token
            </button>
          </form>
        )}

        {step === "confirm" && (
          <form onSubmit={handleConfirm} className="space-y-4">
            {previewToken && (
              <div className="rounded-xl bg-sky-500/10 border border-sky-500/30 p-3 text-xs text-sky-300">
                Development token generated: <code className="break-all font-mono">{previewToken}</code>
              </div>
            )}
            <input
              type="text"
              required
              value={token}
              onChange={(e) => setToken(e.target.value)}
              placeholder="Reset token"
              className="w-full rounded-xl border border-slate-700 bg-slate-900 px-4 py-2.5 text-sm"
            />
            <input
              type="password"
              required
              minLength={8}
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              placeholder="New password (min 8 chars)"
              className="w-full rounded-xl border border-slate-700 bg-slate-900 px-4 py-2.5 text-sm"
            />
            {error && <p className="text-xs text-rose-400">{error}</p>}
            <button
              type="submit"
              disabled={loading}
              className="w-full rounded-xl bg-vault-violet py-2.5 text-sm font-semibold text-white flex justify-center items-center gap-2"
            >
              {loading && <Loader2 className="h-4 w-4 animate-spin" />}
              Confirm New Password
            </button>
          </form>
        )}

        {step === "done" && (
          <div className="text-center space-y-4">
            <CheckCircle2 className="h-10 w-10 text-emerald-400 mx-auto" />
            <p className="text-sm">Your password has been updated.</p>
            <Link
              href="/login"
              className="inline-block rounded-xl bg-vault-violet px-6 py-2.5 text-sm font-semibold text-white"
            >
              Back to Sign In
            </Link>
          </div>
        )}
      </div>
    </div>
  );
}
