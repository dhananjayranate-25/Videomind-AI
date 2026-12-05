"use client";

import React from "react";
import Link from "next/link";
import {
  AlertCircle,
  Clock,
  ExternalLink,
  Layers,
  RefreshCw,
  Tv,
  Youtube,
} from "lucide-react";
import { StatusBadge } from "@/components/StatusBadge";
import type { Video } from "@/lib/types";

function formatEta(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined || seconds < 0) {
    return "Calculating...";
  }
  if (seconds === 0) return "Done";
  const hrs = Math.floor(seconds / 3600);
  const mins = Math.floor((seconds % 3600) / 60);
  const secs = Math.round(seconds % 60);
  if (hrs > 0) return `~${hrs}h ${mins}m remaining`;
  if (mins > 0) return `~${mins}m ${secs}s remaining`;
  return `~${secs}s remaining`;
}

export function VideoProcessingCard({
  video,
  onRetry,
  retrying = false,
}: {
  video: Video;
  onRetry?: (jobId: string) => void;
  retrying?: boolean;
}) {
  const job = video.latest_job;
  const pct = job ? Math.min(100, Math.max(0, job.progress_percent)) : 0;
  const showRetry =
    job &&
    (job.status === "failed" || job.status === "paused_requires_upload") &&
    onRetry;

  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm transition hover:border-indigo-300 dark:border-slate-800 dark:bg-slate-900/80 dark:hover:border-indigo-500/40">
      <div className="flex flex-col gap-4 sm:flex-row">
        <div className="relative h-28 w-full shrink-0 overflow-hidden rounded-xl bg-slate-100 dark:bg-slate-800 sm:w-48">
          {video.thumbnail_url ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img
              src={video.thumbnail_url}
              alt={video.title}
              className="h-full w-full object-cover"
            />
          ) : (
            <div className="flex h-full w-full items-center justify-center text-slate-400">
              <Youtube className="h-9 w-9" />
            </div>
          )}
          <span className="absolute bottom-2 right-2 rounded-md bg-slate-950/85 px-2 py-0.5 font-mono text-xs font-semibold text-white">
            {video.duration_formatted || "00:00:00"}
          </span>
        </div>

        <div className="flex flex-1 flex-col justify-between gap-3">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <Link
                href={`/videos/${video.id}`}
                className="text-base font-semibold text-slate-900 hover:text-indigo-600 dark:text-white dark:hover:text-indigo-400"
              >
                {video.title}
              </Link>
              <div className="mt-1 flex flex-wrap items-center gap-3 text-xs text-slate-500 dark:text-slate-400">
                <span className="inline-flex items-center gap-1">
                  <Tv className="h-3.5 w-3.5" />
                  {video.channel_name || "Authorized Media"}
                </span>
                <span className="inline-flex items-center gap-1">
                  <Clock className="h-3.5 w-3.5" />
                  {video.duration_formatted}
                </span>
                <span className="uppercase">
                  {video.original_language || "?"} → {video.target_language}
                </span>
                {job && (
                  <span className="inline-flex items-center gap-1">
                    <Layers className="h-3.5 w-3.5" />
                    {job.completed_segments}/{job.total_segments} segments
                  </span>
                )}
              </div>
            </div>
            <StatusBadge status={job?.status || video.status} />
          </div>

          {job && (
            <div className="space-y-1.5">
              <div className="flex items-center justify-between text-xs">
                <span className="font-medium text-slate-600 dark:text-slate-300">
                  Stage:{" "}
                  <span className="font-semibold text-indigo-600 dark:text-indigo-400">
                    {job.current_stage.replace(/_/g, " ")}
                  </span>
                </span>
                <div className="flex items-center gap-3">
                  {job.status === "running" && (
                    <span className="text-slate-500 dark:text-slate-400">
                      {formatEta(job.estimated_remaining_seconds)}
                    </span>
                  )}
                  <span className="font-mono font-bold text-slate-900 dark:text-white">
                    {pct.toFixed(1)}%
                  </span>
                </div>
              </div>
              <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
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
            </div>
          )}

          {job?.error_message && (
            <div className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700 dark:border-rose-500/30 dark:bg-rose-500/10 dark:text-rose-300">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{job.error_message}</span>
            </div>
          )}

          <div className="flex flex-wrap items-center justify-end gap-2 pt-1">
            {showRetry && (
              <button
                type="button"
                disabled={retrying}
                onClick={() => onRetry(job.id)}
                className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-indigo-500 disabled:opacity-60"
              >
                <RefreshCw
                  className={`h-3.5 w-3.5 ${retrying ? "animate-spin" : ""}`}
                />
                {retrying ? "Retrying..." : "Retry From Checkpoint"}
              </button>
            )}
            <Link
              href={`/videos/${video.id}`}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-50 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
            >
              Inspect Pipeline
              <ExternalLink className="h-3.5 w-3.5" />
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
