"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { CheckCircle2, Moon, Save, Settings, Sun } from "lucide-react";
import { useApp } from "@/context/AppContext";
import { api, ApiError } from "@/lib/api";
import { SUPPORTED_LANGUAGES } from "@/lib/types";

export default function SettingsPage() {
  const { user, preferences, theme, setThemeMode, refreshPreferences, loadingAuth } =
    useApp();

  const [preferredLanguage, setPreferredLanguage] = useState("en");
  const [audioChunkSeconds, setAudioChunkSeconds] = useState(300);
  const [frameIntervalSeconds, setFrameIntervalSeconds] = useState(60);
  const [autoExtractFrames, setAutoExtractFrames] = useState(true);
  const [notificationsEnabled, setNotificationsEnabled] = useState(true);
  const [saving, setSaving] = useState(false);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (preferences) {
      setPreferredLanguage(preferences.preferred_language);
      setAudioChunkSeconds(preferences.audio_chunk_seconds);
      setFrameIntervalSeconds(preferences.frame_interval_seconds);
      setAutoExtractFrames(preferences.auto_extract_frames);
      setNotificationsEnabled(preferences.notifications_enabled);
    }
  }, [preferences]);

  async function handleSave(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setSavedMsg(null);
    setError(null);
    try {
      await api.updatePreferences({
        theme,
        preferred_language: preferredLanguage,
        audio_chunk_seconds: audioChunkSeconds,
        frame_interval_seconds: frameIntervalSeconds,
        auto_extract_frames: autoExtractFrames,
        notifications_enabled: notificationsEnabled,
      });
      await refreshPreferences();
      setSavedMsg("Preferences saved successfully.");
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Failed to save settings."
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="flex items-center gap-2 text-2xl font-bold text-slate-900 dark:text-white">
          <Settings className="h-6 w-6 text-indigo-500" />
          Settings &amp; Preferences
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Configure appearance, default language, and long-duration chunking
          parameters.
        </p>
      </div>

      {/* Appearance Card (works both signed in and out) */}
      <div className="rounded-3xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900/80">
        <h2 className="mb-3 text-sm font-bold text-slate-900 dark:text-white">
          Appearance Mode
        </h2>
        <div className="grid grid-cols-2 gap-3">
          <button
            type="button"
            onClick={() => setThemeMode("dark")}
            className={`flex items-center justify-center gap-2 rounded-xl border py-3 text-sm font-semibold transition ${
              theme === "dark"
                ? "border-indigo-500 bg-indigo-500/10 text-indigo-400"
                : "border-slate-200 text-slate-600 dark:border-slate-800 dark:text-slate-300"
            }`}
          >
            <Moon className="h-4 w-4" />
            Dark Mode
          </button>
          <button
            type="button"
            onClick={() => setThemeMode("light")}
            className={`flex items-center justify-center gap-2 rounded-xl border py-3 text-sm font-semibold transition ${
              theme === "light"
                ? "border-indigo-500 bg-indigo-50 text-indigo-600"
                : "border-slate-200 text-slate-600 dark:border-slate-800 dark:text-slate-300"
            }`}
          >
            <Sun className="h-4 w-4" />
            Light Mode
          </button>
        </div>
      </div>

      {!loadingAuth && !user ? (
        <div className="rounded-3xl border border-slate-200 bg-white p-8 text-center dark:border-slate-800 dark:bg-slate-900">
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Sign in to save pipeline defaults to your account.
          </p>
          <Link
            href="/login"
            className="mt-4 inline-block rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white"
          >
            Sign In
          </Link>
        </div>
      ) : (
        <form
          onSubmit={handleSave}
          className="space-y-5 rounded-3xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900/80"
        >
          <h2 className="text-sm font-bold text-slate-900 dark:text-white">
            Pipeline &amp; Language Defaults
          </h2>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-300">
                Preferred Output Language
              </label>
              <select
                value={preferredLanguage}
                onChange={(e) => setPreferredLanguage(e.target.value)}
                className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-950 dark:text-white"
              >
                {SUPPORTED_LANGUAGES.map((l) => (
                  <option key={l.code} value={l.code}>
                    {l.label}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-300">
                Audio Segment Chunk Duration (seconds)
              </label>
              <input
                type="number"
                min={30}
                max={1800}
                value={audioChunkSeconds}
                onChange={(e) => setAudioChunkSeconds(Number(e.target.value))}
                className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-950 dark:text-white"
              />
              <p className="mt-1 text-[11px] text-slate-500">
                300s (5 min) = 120 segments for a 10-hour video.
              </p>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-300">
                Frame Extraction Interval (seconds)
              </label>
              <input
                type="number"
                min={5}
                max={600}
                value={frameIntervalSeconds}
                onChange={(e) => setFrameIntervalSeconds(Number(e.target.value))}
                className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-950 dark:text-white"
              />
            </div>
          </div>

          <div className="space-y-2.5">
            <label className="flex items-center gap-2.5 text-sm text-slate-700 dark:text-slate-300">
              <input
                type="checkbox"
                checked={autoExtractFrames}
                onChange={(e) => setAutoExtractFrames(e.target.checked)}
                className="h-4 w-4 rounded border-slate-300 text-indigo-600"
              />
              Automatically extract key video frames for authorized uploads
            </label>
            <label className="flex items-center gap-2.5 text-sm text-slate-700 dark:text-slate-300">
              <input
                type="checkbox"
                checked={notificationsEnabled}
                onChange={(e) => setNotificationsEnabled(e.target.checked)}
                className="h-4 w-4 rounded border-slate-300 text-indigo-600"
              />
              Enable job completion &amp; error notifications
            </label>
          </div>

          {savedMsg && (
            <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-700 dark:border-emerald-500/30 dark:bg-emerald-500/10 dark:text-emerald-300">
              <CheckCircle2 className="h-4 w-4" />
              {savedMsg}
            </div>
          )}
          {error && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700 dark:border-rose-500/30 dark:bg-rose-500/10 dark:text-rose-300">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-500 disabled:opacity-60"
          >
            <Save className="h-4 w-4" />
            {saving ? "Saving..." : "Save Settings"}
          </button>
        </form>
      )}
    </div>
  );
}
