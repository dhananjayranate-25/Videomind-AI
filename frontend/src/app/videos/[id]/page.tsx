"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  AlertCircle,
  ArrowLeft,
  CheckCircle2,
  Clock,
  Download,
  FileAudio,
  FileText,
  Image as ImageIcon,
  Layers,
  RefreshCw,
  ShieldAlert,
  Tv,
  Youtube,
} from "lucide-react";
import { AIAnalysisWorkspace } from "@/components/AIAnalysisWorkspace";
import { AuthorizedUploadForm } from "@/components/AuthorizedUploadForm";
import { StatusBadge } from "@/components/StatusBadge";
import { VideoPlayer } from "@/components/VideoPlayer";
import { useApp } from "@/context/AppContext";
import { api, ApiError } from "@/lib/api";
import type { VideoDetail } from "@/lib/types";

function formatEta(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined || seconds < 0) {
    return "Estimating from live segment throughput...";
  }
  if (seconds === 0) return "Complete";
  const h = Math.floor(seconds / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  const s = Math.round(seconds % 60);
  if (h > 0) return `~${h}h ${m}m ${s}s remaining`;
  if (m > 0) return `~${m}m ${s}s remaining`;
  return `~${s}s remaining`;
}

export default function VideoDetailPage() {
  const params = useParams<{ id: string }>();
  const videoId = params?.id;
  const { user, loadingAuth } = useApp();

  const [video, setVideo] = useState<VideoDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [retrying, setRetrying] = useState(false);
  const [seekSeconds, setSeekSeconds] = useState<number | null>(null);
  const [seekTrigger, setSeekTrigger] = useState(0);

  function handleSeekToSeconds(seconds: number) {
    setSeekSeconds(seconds);
    setSeekTrigger((n) => n + 1);
  }

  const loadVideo = useCallback(async () => {
    if (!videoId || !user) return;
    try {
      const detail = await api.getVideoDetail(videoId);
      setVideo(detail);
      setError(null);
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Failed to load video pipeline."
      );
    } finally {
      setLoading(false);
    }
  }, [videoId, user]);

  useEffect(() => {
    if (!loadingAuth && user) {
      loadVideo();
    } else if (!loadingAuth) {
      setLoading(false);
    }
  }, [loadingAuth, user, loadVideo]);

  useEffect(() => {
    if (!video) return;
    const jobStatus = video.latest_job?.status || video.status;
    if (
      jobStatus === "queued" ||
      jobStatus === "running" ||
      jobStatus === "processing"
    ) {
      const timer = setInterval(loadVideo, 2000);
      return () => clearInterval(timer);
    }
  }, [video, loadVideo]);

  async function handleRetry() {
    if (!video?.latest_job) return;
    setRetrying(true);
    try {
      await api.retryJob(video.latest_job.id);
      await loadVideo();
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Failed to retry processing job."
      );
    } finally {
      setRetrying(false);
    }
  }

  if (loading) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500 dark:border-slate-800 dark:bg-slate-900">
        Loading video pipeline details...
      </div>
    );
  }

  if (!video) {
    return (
      <div className="rounded-2xl border border-rose-200 bg-rose-50 p-8 text-center text-sm text-rose-700 dark:border-rose-500/30 dark:bg-rose-500/10 dark:text-rose-300">
        {error || "Video not found."}
      </div>
    );
  }

  const job = video.latest_job;
  const pct = job ? Math.min(100, Math.max(0, job.progress_percent)) : 0;
  const needsUpload =
    job?.status === "paused_requires_upload" ||
    video.status === "awaiting_upload" ||
    video.media_access_status === "restricted_upload_required";

  return (
    <div className="space-y-8">
      <div className="flex items-center justify-between">
        <Link
          href="/dashboard"
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-600 hover:text-indigo-600 dark:text-slate-400 dark:hover:text-indigo-400"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Dashboard
        </Link>
        <StatusBadge status={job?.status || video.status} />
      </div>

      {/* Video Metadata Header */}
      <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900/80">
        <div className="flex flex-col gap-6 md:flex-row">
          <div className="relative h-44 w-full shrink-0 overflow-hidden rounded-2xl bg-slate-100 dark:bg-slate-800 md:w-72">
            {video.thumbnail_url ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img
                src={video.thumbnail_url}
                alt={video.title}
                className="h-full w-full object-cover"
              />
            ) : (
              <div className="flex h-full w-full items-center justify-center text-slate-400">
                <Youtube className="h-12 w-12" />
              </div>
            )}
            <span className="absolute bottom-2.5 right-2.5 rounded-lg bg-slate-950/90 px-2.5 py-1 font-mono text-xs font-bold text-white">
              {video.duration_formatted}
            </span>
          </div>

          <div className="flex-1 space-y-4">
            <div>
              <h1 className="text-xl font-bold text-slate-900 dark:text-white sm:text-2xl">
                {video.title}
              </h1>
              <div className="mt-2 flex flex-wrap items-center gap-4 text-xs text-slate-600 dark:text-slate-400">
                <span className="inline-flex items-center gap-1.5">
                  <Tv className="h-4 w-4 text-indigo-500" />
                  {video.channel_name || "Authorized Upload"}
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <Clock className="h-4 w-4 text-cyan-500" />
                  Duration: {video.duration_formatted}
                </span>
                <span className="uppercase">
                  Language: {video.original_language || "Auto"} →{" "}
                  {video.target_language}
                </span>
                <span>Source: {video.source_type}</span>
              </div>
            </div>

            {video.available_captions.length > 0 && (
              <div className="flex flex-wrap items-center gap-2 text-xs">
                <span className="font-medium text-slate-500 dark:text-slate-400">
                  Available Captions:
                </span>
                {video.available_captions.map((cap, idx) => (
                  <span
                    key={`${cap.language_code}-${idx}`}
                    className="rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 font-medium text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300"
                  >
                    {cap.language_name} ({cap.language_code})
                    {cap.is_auto_generated ? " • Auto" : ""}
                  </span>
                ))}
              </div>
            )}

            {/* Live Progress & Stage Tracker */}
            {job && (
              <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4 dark:border-slate-800 dark:bg-slate-950">
                <div className="mb-2 flex flex-wrap items-center justify-between gap-2 text-xs">
                  <div className="space-y-0.5">
                    <span className="block font-semibold text-slate-800 dark:text-slate-200">
                      Current Stage:{" "}
                      <span className="text-indigo-600 dark:text-indigo-400">
                        {job.current_stage.replace(/_/g, " ")}
                      </span>
                    </span>
                    <span className="block text-slate-500 dark:text-slate-400">
                      Queue: <code>{job.queue_name}</code> • Segments:{" "}
                      {job.completed_segments}/{job.total_segments} completed •
                      Retries: {job.retry_count}/{job.max_retries}
                    </span>
                  </div>
                  <div className="text-right">
                    <span className="block font-mono text-lg font-extrabold text-slate-900 dark:text-white">
                      {pct.toFixed(1)}%
                    </span>
                    {job.status === "running" && (
                      <span className="block text-[11px] text-slate-500 dark:text-slate-400">
                        {formatEta(job.estimated_remaining_seconds)}
                      </span>
                    )}
                  </div>
                </div>

                <div className="h-3 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
                  <div
                    className={`h-full rounded-full transition-all duration-500 ${
                      job.status === "failed"
                        ? "bg-rose-500"
                        : job.status === "paused_requires_upload"
                          ? "bg-orange-500"
                          : job.status === "completed"
                            ? "bg-emerald-500"
                            : "bg-gradient-to-r from-indigo-500 to-cyan-400"
                    }`}
                    style={{ width: `${pct}%` }}
                  />
                </div>

                {job.error_message && (
                  <div className="mt-3 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-700 dark:border-rose-500/30 dark:bg-rose-500/10 dark:text-rose-300">
                    <div className="flex items-start gap-2">
                      <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                      <span>{job.error_message}</span>
                    </div>
                    <button
                      type="button"
                      disabled={retrying}
                      onClick={handleRetry}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-rose-600 px-3 py-1.5 font-semibold text-white transition hover:bg-rose-500 disabled:opacity-60"
                    >
                      <RefreshCw
                        className={`h-3.5 w-3.5 ${retrying ? "animate-spin" : ""}`}
                      />
                      {retrying ? "Retrying..." : "Retry Job"}
                    </button>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      </section>

      {/* Authorized Media Upload Fallback when YouTube Media is Restricted or Optional */}
      {needsUpload && (
        <section className="rounded-3xl border border-orange-300/70 bg-orange-50/60 p-6 dark:border-orange-500/30 dark:bg-orange-500/10">
          <div className="mb-4 flex items-start gap-3">
            <ShieldAlert className="mt-0.5 h-6 w-6 shrink-0 text-orange-500" />
            <div>
              <h2 className="text-base font-bold text-slate-900 dark:text-white">
                Authorized Video / Audio Upload Required for Stream Extraction
              </h2>
              <p className="mt-1 text-xs text-slate-600 dark:text-slate-300">
                {video.access_restriction_reason ||
                  "Respecting YouTube API policies and copyright protections, VideoMind AI does not bypass restricted media streams. Upload your authorized local copy below to extract chunked audio and video frames."}
              </p>
            </div>
          </div>
          <AuthorizedUploadForm
            attachToVideoId={video.id}
            onSuccess={() => loadVideo()}
          />
        </section>
      )}

      {/* Embedded Video Player with Timestamp Seeking */}
      <VideoPlayer
        video={video}
        seekSeconds={seekSeconds}
        seekTrigger={seekTrigger}
      />

      {/* Section 2: Complete AI Understanding, Transcript, Chapters & Instructor Teaching Style */}
      {video.status === "completed" && (
        <AIAnalysisWorkspace
          videoId={video.id}
          defaultLanguage={video.target_language || "en"}
          onSeekToSeconds={handleSeekToSeconds}
        />
      )}

      {/* Segmented Checkpoints & Generated Files */}
      <div className="grid gap-6 lg:grid-cols-3">
        <section className="space-y-3 lg:col-span-2">
          <h2 className="flex items-center gap-2 text-lg font-bold text-slate-900 dark:text-white">
            <Layers className="h-5 w-5 text-indigo-500" />
            Segmented Processing Checkpoints ({video.segments.length})
          </h2>

          {video.segments.length === 0 ? (
            <div className="rounded-2xl border border-slate-200 bg-white p-6 text-sm text-slate-500 dark:border-slate-800 dark:bg-slate-900">
              No segments generated yet.
            </div>
          ) : (
            <div className="space-y-2.5">
              {video.segments.map((seg) => (
                <div
                  key={seg.id}
                  className="rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900/70"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2.5">
                      <span className="rounded-lg bg-slate-100 px-2.5 py-1 font-mono text-xs font-bold text-slate-800 dark:bg-slate-800 dark:text-slate-200">
                        #{seg.segment_index + 1}
                      </span>
                      <span className="font-mono text-xs font-semibold text-indigo-600 dark:text-indigo-400">
                        {seg.start_timestamp} → {seg.end_timestamp}
                      </span>
                      <span className="text-xs text-slate-500">
                        ({Math.round(seg.duration_seconds)}s)
                      </span>
                    </div>
                    <div className="flex items-center gap-2 text-xs">
                      {seg.audio_storage_key && (
                        <span className="inline-flex items-center gap-1 rounded-md bg-cyan-500/10 px-2 py-0.5 text-cyan-600 dark:text-cyan-400">
                          <FileAudio className="h-3.5 w-3.5" />
                          Audio
                        </span>
                      )}
                      {seg.frame_storage_keys.length > 0 && (
                        <span className="inline-flex items-center gap-1 rounded-md bg-indigo-500/10 px-2 py-0.5 text-indigo-600 dark:text-indigo-400">
                          <ImageIcon className="h-3.5 w-3.5" />
                          {seg.frame_storage_keys.length} Frames
                        </span>
                      )}
                      {seg.status === "completed" ? (
                        <CheckCircle2 className="h-4 w-4 text-emerald-500" />
                      ) : (
                        <StatusBadge status={seg.status} />
                      )}
                    </div>
                  </div>
                  {seg.caption_excerpt && (
                    <p className="mt-2 line-clamp-2 text-xs text-slate-600 dark:text-slate-400">
                      {seg.caption_excerpt}
                    </p>
                  )}
                  {seg.error_message && (
                    <p className="mt-2 text-xs text-rose-500">
                      Error: {seg.error_message}
                    </p>
                  )}
                </div>
              ))}
            </div>
          )}
        </section>

        <section className="space-y-3">
          <h2 className="flex items-center gap-2 text-lg font-bold text-slate-900 dark:text-white">
            <FileText className="h-5 w-5 text-cyan-500" />
            Generated Artifacts ({video.generated_files.length})
          </h2>

          {video.generated_files.length === 0 ? (
            <div className="rounded-2xl border border-slate-200 bg-white p-6 text-sm text-slate-500 dark:border-slate-800 dark:bg-slate-900">
              Artifacts will appear here as segments finish.
            </div>
          ) : (
            <div className="space-y-2">
              {video.generated_files.map((file) => (
                <div
                  key={file.id}
                  className="flex items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 dark:border-slate-800 dark:bg-slate-900/70"
                >
                  <div className="min-w-0">
                    <p className="truncate text-xs font-semibold text-slate-900 dark:text-white">
                      {file.file_name}
                    </p>
                    <p className="text-[11px] text-slate-500 dark:text-slate-400">
                      {file.file_type} • {(file.size_bytes / 1024).toFixed(1)} KB
                    </p>
                  </div>
                  {file.download_url && (
                    <a
                      href={api.getDownloadUrl(file.download_url)}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex shrink-0 items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-indigo-600 hover:bg-indigo-50 dark:border-slate-700 dark:text-indigo-400 dark:hover:bg-slate-800"
                    >
                      <Download className="h-3.5 w-3.5" />
                      Save
                    </a>
                  )}
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
