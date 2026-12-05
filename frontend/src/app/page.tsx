"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Clock,
  FolderKanban,
  Globe,
  Layers,
  Loader2,
  ShieldAlert,
  Sparkles,
  UploadCloud,
  Youtube,
} from "lucide-react";
import { AuthorizedUploadForm } from "@/components/AuthorizedUploadForm";
import { VideoProcessingCard } from "@/components/VideoProcessingCard";
import { useApp } from "@/context/AppContext";
import { api, ApiError } from "@/lib/api";
import {
  SUPPORTED_LANGUAGES,
  type Project,
  type Video,
  type YouTubeValidationResult,
} from "@/lib/types";

export default function HomePage() {
  const router = useRouter();
  const { user, preferences } = useApp();

  const [youtubeUrl, setYoutubeUrl] = useState("");
  const [targetLanguage, setTargetLanguage] = useState("en");
  const [selectedProjectId, setSelectedProjectId] = useState("");
  const [validating, setValidating] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [validation, setValidation] = useState<YouTubeValidationResult | null>(
    null
  );
  const [error, setError] = useState<string | null>(null);
  const [showUploadPanel, setShowUploadPanel] = useState(false);

  const [videos, setVideos] = useState<Video[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [retryingId, setRetryingId] = useState<string | null>(null);

  useEffect(() => {
    if (preferences?.preferred_language) {
      setTargetLanguage(preferences.preferred_language);
    }
  }, [preferences]);

  const loadWorkspaceData = useCallback(async () => {
    if (!user) return;
    try {
      const [vList, pList] = await Promise.all([
        api.listVideos(),
        api.listProjects(),
      ]);
      setVideos(vList.slice(0, 6));
      setProjects(pList.slice(0, 4));
      if (pList.length > 0 && !selectedProjectId) {
        setSelectedProjectId(pList[0].id);
      }
    } catch {
      // Handled by auth context
    }
  }, [user, selectedProjectId]);

  useEffect(() => {
    loadWorkspaceData();
  }, [loadWorkspaceData]);

  // Poll while any recent video is queued or running
  useEffect(() => {
    if (!user) return;
    const hasActive = videos.some(
      (v) =>
        v.status === "queued" ||
        v.status === "processing" ||
        v.latest_job?.status === "running" ||
        v.latest_job?.status === "queued"
    );
    if (!hasActive) return;
    const timer = setInterval(loadWorkspaceData, 2500);
    return () => clearInterval(timer);
  }, [user, videos, loadWorkspaceData]);

  async function handleValidateUrl() {
    setError(null);
    setValidation(null);
    if (!user) {
      router.push("/login");
      return;
    }
    if (!youtubeUrl.trim()) {
      setError("Paste a YouTube video URL first.");
      return;
    }
    setValidating(true);
    try {
      const res = await api.validateYouTube(youtubeUrl.trim());
      setValidation(res);
      if (!res.valid) {
        setError(res.error_message || "Invalid or unavailable YouTube URL.");
      }
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Failed to validate YouTube URL."
      );
    } finally {
      setValidating(false);
    }
  }

  async function handleAnalyzeVideo(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    if (!user) {
      router.push("/login");
      return;
    }
    if (!youtubeUrl.trim()) {
      setError("Please enter a YouTube URL.");
      return;
    }
    setSubmitting(true);
    try {
      const created = await api.analyzeYouTube({
        youtube_url: youtubeUrl.trim(),
        target_language: targetLanguage,
        project_id: selectedProjectId || null,
        audio_chunk_seconds: preferences?.audio_chunk_seconds || 300,
        frame_interval_seconds: preferences?.frame_interval_seconds || 60,
        authorization_confirmed: true,
      });
      router.push(`/videos/${created.id}`);
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Could not start video analysis."
      );
    } finally {
      setSubmitting(false);
    }
  }

  async function handleRetry(jobId: string) {
    setRetryingId(jobId);
    try {
      await api.retryJob(jobId);
      await loadWorkspaceData();
    } finally {
      setRetryingId(null);
    }
  }

  return (
    <div className="space-y-10">
      {/* Hero & Analyzer Launcher */}
      <section className="relative overflow-hidden rounded-3xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900/70 sm:p-10">
        <div className="pointer-events-none absolute -right-24 -top-24 h-72 w-72 rounded-full bg-indigo-500/10 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-24 -left-24 h-72 w-72 rounded-full bg-cyan-500/10 blur-3xl" />

        <div className="relative mx-auto max-w-4xl space-y-6">
          <div className="inline-flex items-center gap-2 rounded-full border border-indigo-200 bg-indigo-50 px-3.5 py-1 text-xs font-semibold text-indigo-700 dark:border-indigo-500/30 dark:bg-indigo-500/10 dark:text-indigo-300">
            <Sparkles className="h-3.5 w-3.5" />
            Long-Duration AI Video Engine — 10 min to 10+ hours
          </div>

          <div className="space-y-2">
            <h1 className="text-3xl font-extrabold tracking-tight text-slate-900 dark:text-white sm:text-5xl">
              VideoMind AI
            </h1>
            <p className="bg-gradient-to-r from-indigo-500 to-cyan-400 bg-clip-text text-xl font-bold text-transparent sm:text-2xl">
              Don&apos;t Watch the Entire Video. Learn Everything That Matters.
            </p>
            <p className="max-w-2xl text-sm text-slate-600 dark:text-slate-300 sm:text-base">
              Paste any YouTube URL or upload authorized video &amp; audio files.
              VideoMind AI breaks multi-hour videos into checkpointed audio &amp;
              frame segments with timestamp precision and automatic error recovery.
            </p>
          </div>

          <form onSubmit={handleAnalyzeVideo} className="space-y-4">
            <div className="flex flex-col gap-3 lg:flex-row">
              <div className="relative flex-1">
                <Youtube className="pointer-events-none absolute left-3.5 top-3.5 h-5 w-5 text-rose-500" />
                <input
                  type="url"
                  value={youtubeUrl}
                  onChange={(e) => setYoutubeUrl(e.target.value)}
                  placeholder="https://www.youtube.com/watch?v=... or https://youtu.be/..."
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 py-3 pl-11 pr-4 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:bg-white focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-white"
                />
              </div>

              <div className="flex flex-wrap gap-2 sm:flex-nowrap">
                <div className="relative min-w-[155px]">
                  <Globe className="pointer-events-none absolute left-3 top-3.5 h-4 w-4 text-slate-400" />
                  <select
                    aria-label="Target language"
                    value={targetLanguage}
                    onChange={(e) => setTargetLanguage(e.target.value)}
                    className="w-full rounded-xl border border-slate-200 bg-slate-50 py-3 pl-9 pr-3 text-sm font-medium text-slate-900 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-white"
                  >
                    {SUPPORTED_LANGUAGES.map((lang) => (
                      <option key={lang.code} value={lang.code}>
                        {lang.label}
                      </option>
                    ))}
                  </select>
                </div>

                <button
                  type="button"
                  onClick={handleValidateUrl}
                  disabled={validating}
                  className="rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm font-semibold text-slate-700 transition hover:bg-slate-50 disabled:opacity-60 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
                >
                  {validating ? "Checking..." : "Check Metadata"}
                </button>

                <button
                  type="submit"
                  disabled={submitting}
                  className="inline-flex items-center justify-center gap-2 rounded-xl bg-indigo-600 px-5 py-3 text-sm font-semibold text-white shadow-md shadow-indigo-500/25 transition hover:bg-indigo-500 disabled:opacity-60"
                >
                  {submitting ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" />
                      Starting...
                    </>
                  ) : (
                    <>
                      Analyze Video
                      <ArrowRight className="h-4 w-4" />
                    </>
                  )}
                </button>
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
              <div className="flex flex-wrap items-center gap-3">
                <button
                  type="button"
                  onClick={() => {
                    if (!user) {
                      router.push("/login");
                      return;
                    }
                    setShowUploadPanel(!showUploadPanel);
                  }}
                  className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2 text-xs font-semibold text-slate-700 transition hover:border-indigo-400 hover:text-indigo-600 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-300 dark:hover:text-indigo-400"
                >
                  <UploadCloud className="h-4 w-4 text-indigo-500" />
                  {showUploadPanel
                    ? "Hide Authorized Media Upload"
                    : "Upload Authorized Video / Audio"}
                </button>

                {projects.length > 0 && (
                  <div className="flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
                    <span>Project:</span>
                    <select
                      value={selectedProjectId}
                      onChange={(e) => setSelectedProjectId(e.target.value)}
                      className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-800 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-200"
                    >
                      <option value="">None</option>
                      {projects.map((p) => (
                        <option key={p.id} value={p.id}>
                          {p.name}
                        </option>
                      ))}
                    </select>
                  </div>
                )}
              </div>

              {!user && (
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  <Link
                    href="/login"
                    className="font-semibold text-indigo-600 hover:underline dark:text-indigo-400"
                  >
                    Sign in
                  </Link>{" "}
                  or{" "}
                  <Link
                    href="/register"
                    className="font-semibold text-indigo-600 hover:underline dark:text-indigo-400"
                  >
                    create a free account
                  </Link>{" "}
                  to process and save long videos.
                </p>
              )}
            </div>
          </form>

          {error && (
            <div className="flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700 dark:border-rose-500/30 dark:bg-rose-500/10 dark:text-rose-300">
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
                    <h3 className="text-base font-bold text-slate-900 dark:text-white">
                      {validation.title}
                    </h3>
                    <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-xs font-semibold text-emerald-500">
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      Valid YouTube Video
                    </span>
                  </div>
                  <div className="flex flex-wrap gap-4 text-xs text-slate-600 dark:text-slate-400">
                    <span>Channel: {validation.channel_name || "Unknown"}</span>
                    <span>Duration: {validation.duration_formatted}</span>
                    <span>
                      Original Language:{" "}
                      {validation.original_language || "Not specified"}
                    </span>
                    <span>
                      Captions: {validation.available_captions.length} track(s)
                    </span>
                  </div>
                  {validation.requires_authorized_upload && (
                    <div className="flex items-start gap-2 rounded-lg border border-amber-300/60 bg-amber-50 p-2.5 text-xs text-amber-800 dark:border-amber-500/30 dark:bg-amber-500/10 dark:text-amber-200">
                      <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
                      <span>
                        {validation.access_restriction_reason ||
                          "No public captions found; upload an authorized copy to extract audio chunks and video frames."}
                      </span>
                    </div>
                  )}
                </div>
              </div>
            </div>
          )}

          {showUploadPanel && user && (
            <div className="rounded-2xl border border-indigo-200 bg-white p-5 dark:border-indigo-500/30 dark:bg-slate-950">
              <h3 className="mb-3 text-sm font-bold text-slate-900 dark:text-white">
                Authorized Video / Audio Upload (Direct Segmented Pipeline)
              </h3>
              <AuthorizedUploadForm
                projects={projects}
                defaultLanguage={targetLanguage}
                onSuccess={(created) => router.push(`/videos/${created.id}`)}
              />
            </div>
          )}
        </div>
      </section>

      {/* Architecture Capabilities Highlight */}
      <section className="grid gap-4 sm:grid-cols-3">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900/60">
          <Clock className="mb-3 h-6 w-6 text-indigo-500" />
          <h3 className="font-semibold text-slate-900 dark:text-white">
            10+ Hour Segmented Pipeline
          </h3>
          <p className="mt-1 text-xs text-slate-600 dark:text-slate-400">
            Streaming FFmpeg audio chunking and time-windowed frame extraction
            keep memory flat even on 10-hour lectures.
          </p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900/60">
          <Layers className="mb-3 h-6 w-6 text-cyan-500" />
          <h3 className="font-semibold text-slate-900 dark:text-white">
            Checkpointed Error Recovery
          </h3>
          <p className="mt-1 text-xs text-slate-600 dark:text-slate-400">
            Every segment persists checkpoints in PostgreSQL so retries resume
            from the exact last completed segment.
          </p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900/60">
          <ShieldAlert className="mb-3 h-6 w-6 text-emerald-500" />
          <h3 className="font-semibold text-slate-900 dark:text-white">
            Policy-Compliant Processing
          </h3>
          <p className="mt-1 text-xs text-slate-600 dark:text-slate-400">
            Respects YouTube API rules and copyright restrictions, providing
            seamless authorized media upload fallback.
          </p>
        </div>
      </section>

      {/* Logged-in Recent Activity: Processing Status, Video History & Recent Projects */}
      {user && (
        <div className="grid gap-8 lg:grid-cols-3">
          <div className="space-y-4 lg:col-span-2">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-bold text-slate-900 dark:text-white">
                Recent Videos &amp; Processing Status
              </h2>
              <Link
                href="/history"
                className="text-xs font-semibold text-indigo-600 hover:underline dark:text-indigo-400"
              >
                View Full History →
              </Link>
            </div>
            {videos.length === 0 ? (
              <div className="rounded-2xl border border-dashed border-slate-300 p-8 text-center text-sm text-slate-500 dark:border-slate-800 dark:text-slate-400">
                No videos processed yet. Paste a YouTube URL or upload an
                authorized file above to begin.
              </div>
            ) : (
              <div className="space-y-4">
                {videos.map((v) => (
                  <VideoProcessingCard
                    key={v.id}
                    video={v}
                    onRetry={handleRetry}
                    retrying={retryingId === v.latest_job?.id}
                  />
                ))}
              </div>
            )}
          </div>

          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-bold text-slate-900 dark:text-white">
                Recent Projects
              </h2>
              <Link
                href="/projects"
                className="text-xs font-semibold text-indigo-600 hover:underline dark:text-indigo-400"
              >
                Manage All →
              </Link>
            </div>
            <div className="space-y-3">
              {projects.map((project) => (
                <Link
                  key={project.id}
                  href={`/history?project_id=${project.id}`}
                  className="block rounded-2xl border border-slate-200 bg-white p-4 transition hover:border-indigo-400 dark:border-slate-800 dark:bg-slate-900/70"
                >
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2.5">
                      <FolderKanban className="h-4 w-4 text-indigo-500" />
                      <span className="font-semibold text-slate-900 dark:text-white">
                        {project.name}
                      </span>
                    </div>
                    <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                      {project.video_count} videos
                    </span>
                  </div>
                  {project.description && (
                    <p className="mt-1.5 line-clamp-2 text-xs text-slate-500 dark:text-slate-400">
                      {project.description}
                    </p>
                  )}
                </Link>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
