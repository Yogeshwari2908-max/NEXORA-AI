"use client";

import React, { useState } from "react";
import { CheckCircle2, Moon, Save, Sun } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/context/AuthContext";
import { useTheme } from "@/context/ThemeContext";
import { api, ApiError } from "@/services/api";

export default function SettingsPage() {
  const { user, refreshUser } = useAuth();
  const { theme, setTheme } = useTheme();

  const [name, setName] = useState(user?.name || "");
  const [bio, setBio] = useState(user?.bio || "");
  const [saving, setSaving] = useState(false);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setSavedMsg(null);
    setError(null);
    try {
      await api.updateMe({ name, bio, preferences: { theme } });
      await refreshUser();
      setSavedMsg("Profile and preferences saved.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to save settings");
    } finally {
      setSaving(false);
    }
  };

  return (
    <AppShell>
      <div className="max-w-2xl space-y-6">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Settings</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Manage your MindVault AI profile, appearance, and workspace preferences.
          </p>
        </div>

        <form onSubmit={handleSaveProfile} className="vault-card p-6 space-y-4">
          <h2 className="font-semibold text-base">Profile Information</h2>
          <div>
            <label className="block text-xs text-slate-500 mb-1">Full Name</label>
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="w-full rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs text-slate-500 mb-1">Email</label>
            <input
              value={user?.email || ""}
              disabled
              className="w-full rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-100 dark:bg-slate-900/50 px-3 py-2 text-sm opacity-70"
            />
          </div>
          <div>
            <label className="block text-xs text-slate-500 mb-1">Bio / Research Focus</label>
            <textarea
              rows={3}
              value={bio}
              onChange={(e) => setBio(e.target.value)}
              placeholder="e.g., Machine Learning, Distributed Systems, Product Strategy"
              className="w-full rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 px-3 py-2 text-sm"
            />
          </div>

          <div className="pt-2">
            <label className="block text-xs text-slate-500 mb-2">Interface Theme</label>
            <div className="flex gap-3">
              <button
                type="button"
                onClick={() => setTheme("dark")}
                className={`flex items-center gap-2 rounded-xl border px-4 py-2 text-xs font-medium ${
                  theme === "dark"
                    ? "border-vault-violet bg-vault-violet/15 text-vault-violet"
                    : "border-slate-200 dark:border-slate-800"
                }`}
              >
                <Moon className="h-4 w-4" /> Dark Mode
              </button>
              <button
                type="button"
                onClick={() => setTheme("light")}
                className={`flex items-center gap-2 rounded-xl border px-4 py-2 text-xs font-medium ${
                  theme === "light"
                    ? "border-vault-violet bg-vault-violet/15 text-vault-violet"
                    : "border-slate-200 dark:border-slate-800"
                }`}
              >
                <Sun className="h-4 w-4" /> Light Mode
              </button>
            </div>
          </div>

          {error && <p className="text-xs text-rose-400">{error}</p>}
          {savedMsg && (
            <p className="text-xs text-emerald-400 flex items-center gap-1.5">
              <CheckCircle2 className="h-4 w-4" /> {savedMsg}
            </p>
          )}

          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-2 rounded-xl bg-vault-violet px-5 py-2 text-sm font-semibold text-white hover:bg-violet-600"
          >
            <Save className="h-4 w-4" />
            {saving ? "Saving..." : "Save Preferences"}
          </button>
        </form>
      </div>
    </AppShell>
  );
}
