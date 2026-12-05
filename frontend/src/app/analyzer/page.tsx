"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Globe,
  Loader2,
  ShieldAlert,
  Sliders,
  UploadCloud,
  Youtube,
} from "lucide-react";
import { AuthorizedUploadForm } from "@/components/AuthorizedUploadForm";
import { useApp } from "@/context/AppContext";
import { api, ApiError } from "@/lib/api";
import {
  SUPPORTED_LANGUAGES,
  type Project,
  type YouTubeValidationResult,
} from "@/lib/types";

export default function AnalyzerPage() {
  const router = useRouter();
  const { user, preferences, loadingAuth } = useApp();

  const [mode, setMode] = useState<"youtube" | "upload">("youtube");
  const [youtubeUrl, setYoutubeUrl] = useState("");
  const [targetLanguage, setTargetLanguage] = useState("en");
  const [projectId, setProjectId] = useState("");
  const [audioChunkSeconds, setAudioChunkSeconds] = useState(300);
  const [frameIntervalSeconds, setFrameIntervalSeconds] = useState(60);
  const [projects, setProjects] = useState<Project[]>([]);

  const [validating, setValidating] = useState(false);
  const [validation, setValidation] = useState<YouTubeValidationResult | null>(
    null
  );
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (preferences) {
      setTargetLanguage(preferences.preferred_language || "en");
      setAudioChunkSeconds(preferences.audio_chunk_seconds || 300);
      setFrameIntervalSeconds(preferences.frame_interval_seconds || 60);
    }
  }, [preferences]);

  useEffect(() => {
    if (!user) return;
    api
      .listProjects()
      .then((list) => {
        setProjects(list);
        if (list.length > 0 && !projectId) setProjectId(list[0].id);
      })
      .catch(() => undefined);
  }, [user, projectId]);

  if (!loadingAuth && !user) {
    return (
      <div className="mx-auto max-w-xl rounded-3xl border border-slate-200 bg-white p-10 text-center dark:border-slate-800 dark:bg-slate-900">
        <h1 className="text-xl font-bold text-slate-900 dark:text-white">
          Sign in to use the YouTube Video Analyzer
        </h1>
        <p className="mt-2 text-sm text-slate-500 dark:text-slate-400">
          Authenticate to validate YouTube metadata, queue long-duration jobs,
          or upload authorized video/audio files.
        </p>
        <div className="mt-5 flex justify-center gap-3">
          <Link
            href="/login"
            className="rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white"
          >
            Sign In
          </Link>
          <Link
            href="/register"
            className="rounded-xl border border-slate-200 px-5 py-2.5 text-sm font-semibold dark:border-slate-700"
          >
            Create Account
          </Link>
        </div>
      </div>
    );
  }

  async function handleValidate() {
    setError(null);
    setValidation(null);
    if (!youtubeUrl.trim()) {
      setError("Paste a YouTube video link first.");
      return;
    }
    setValidating(true);
    try {
      const res = await api.validateYouTube(youtubeUrl.trim());
      setValidation(res);
      if (!res.valid) {
        setError(res.error_message || "Invalid or unavailable YouTube video.");
      }
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Failed to inspect YouTube URL."
      );
    } finally {
      setValidating(false);
    }
  }

  async function handleAnalyze(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    if (!youtubeUrl.trim()) {
      setError("Paste a YouTube video link first.");
      return;
    }
    setSubmitting(true);
    try {
      const created = await api.analyzeYouTube({
        youtube_url: youtubeUrl.trim(),
        target_language: targetLanguage,
        project_id: projectId || null,
        audio_chunk_seconds: audioChunkSeconds,
        frame_interval_seconds: frameIntervalSeconds,
        authorization_confirmed: true,
      });
      router.push(`/videos/${created.id}`);
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Failed to start analysis job."
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
          YouTube Video Analyzer
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Validate YouTube metadata &amp; captions or upload authorized media
          for segmented audio &amp; frame extraction.
        </p>
      </div>

      {/* Mode Switcher */}
      <div className="inline-flex rounded-xl border border-slate-200 bg-white p-1 dark:border-slate-800 dark:bg-slate-900">
        <button
          type="button"
          onClick={() => setMode("youtube")}
          className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-semibold transition ${
            mode === "youtube"
              ? "bg-indigo-600 text-white"
              : "text-slate-600 hover:text-slate-900 dark:text-slate-300"
          }`}
        >
          <Youtube className="h-4 w-4" />
          YouTube URL
        </button>
        <button
          type="button"
          onClick={() => setMode("upload")}
          className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-semibold transition ${
            mode === "upload"
              ? "bg-indigo-600 text-white"
              : "text-slate-600 hover:text-slate-900 dark:text-slate-300"
          }`}
        >
          <UploadCloud className="h-4 w-4" />
          Authorized Media Upload
        </button>
      </div>

      {mode === "youtube" ? (
        <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900/80">
          <form onSubmit={handleAnalyze} className="space-y-5">
            <div>
              <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
                YouTube Video URL
              </label>
              <div className="flex flex-col gap-2 sm:flex-row">
                <input
                  type="url"
                  required
                  value={youtubeUrl}
                  onChange={(e) => setYoutubeUrl(e.target.value)}
                  placeholder="https://www.youtube.com/watch?v=..."
                  className="flex-1 rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-900 focus:border-indigo-500 focus:bg-white focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-white"
                />
                <button
                  type="button"
                  onClick={handleValidate}
                  disabled={validating}
                  className="rounded-xl border border-slate-200 px-4 py-3 text-sm font-semibold text-slate-700 transition hover:bg-slate-50 disabled:opacity-60 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
                >
                  {validating ? "Inspecting..." : "Fetch Metadata"}
                </button>
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-300">
                  <Globe className="mr-1 inline h-3.5 w-3.5" />
                  Target Language
                </label>
                <select
                  value={targetLanguage}
                  onChange={(e) => setTargetLanguage(e.target.value)}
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
                  Project
                </label>
                <select
                  value={projectId}
                  onChange={(e) => setProjectId(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-950 dark:text-white"
                >
                  <option value="">No project</option>
                  {projects.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-300">
                  <Sliders className="mr-1 inline h-3.5 w-3.5" />
                  Chunk Size (sec)
                </label>
                <input
                  type="number"
                  min={30}
                  max={1800}
                  value={audioChunkSeconds}
                  onChange={(e) => setAudioChunkSeconds(Number(e.target.value))}
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-950 dark:text-white"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-300">
                  Frame Interval (sec)
                </label>
                <input
                  type="number"
                  min={5}
                  max={600}
                  value={frameIntervalSeconds}
                  onChange={(e) =>
                    setFrameIntervalSeconds(Number(e.target.value))
                  }
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-950 dark:text-white"
                />
              </div>
            </div>

            {error && (
              <div className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700 dark:border-rose-500/30 dark:bg-rose-500/10 dark:text-rose-300">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{error}</span>
              </div>
            )}

            {validation && validation.valid && (
              <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4 dark:border-slate-800 dark:bg-slate-950">
                <div className="flex flex-col gap-4 sm:flex-row">
                  {validation.thumbnail_url && (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img
                      src={validation.thumbnail_url}
                      alt={validation.title || "Video thumbnail"}
                      className="h-28 w-full rounded-xl object-cover sm:w-48"
                    />
                  )}
                  <div className="flex-1 space-y-2">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h3 className="font-bold text-slate-900 dark:text-white">
                        {validation.title}
                      </h3>
                      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-xs font-semibold text-emerald-500">
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        Metadata Verified
                      </span>
                    </div>
                    <div className="flex flex-wrap gap-4 text-xs text-slate-600 dark:text-slate-400">
                      <span>Channel: {validation.channel_name}</span>
                      <span>Duration: {validation.duration_formatted}</span>
                      <span>
                        Language: {validation.original_language || "Auto"}
                      </span>
                      <span>
                        Captions:{" "}
                        {validation.available_captions
                          .map((c) => c.language_code)
                          .join(", ") || "None"}
                      </span>
                    </div>
                    {validation.requires_authorized_upload && (
                      <div className="flex items-start gap-2 rounded-lg border border-amber-300/60 bg-amber-50 p-2.5 text-xs text-amber-800 dark:border-amber-500/30 dark:bg-amber-500/10 dark:text-amber-200">
                        <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
                        <span>
                          {validation.access_restriction_reason ||
                            "Direct YouTube audio/video stream is restricted. You can still register this video and upload an authorized copy."}
                        </span>
                      </div>
                    )}
                  </div>
                </div>
              </div>
            )}

            <button
              type="submit"
              disabled={submitting}
              className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-600 px-5 py-3 text-sm font-semibold text-white shadow-md shadow-indigo-500/20 transition hover:bg-indigo-500 disabled:opacity-60"
            >
              {submitting ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Creating Segmented Pipeline...
                </>
              ) : (
                <>
                  Analyze Video
                  <ArrowRight className="h-4 w-4" />
                </>
              )}
            </button>
          </form>
        </div>
      ) : (
        <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900/80">
          <AuthorizedUploadForm
            projects={projects}
            defaultLanguage={targetLanguage}
            onSuccess={(created) => router.push(`/videos/${created.id}`)}
          />
        </div>
      )}
    </div>
  );
}
