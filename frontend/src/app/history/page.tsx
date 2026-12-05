"use client";

import React, { Suspense, useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { History, Search, Trash2 } from "lucide-react";
import { VideoProcessingCard } from "@/components/VideoProcessingCard";
import { useApp } from "@/context/AppContext";
import { api } from "@/lib/api";
import type { Video } from "@/lib/types";

function HistoryContent() {
  const searchParams = useSearchParams();
  const initialProjectId = searchParams.get("project_id") || "";
  const { user, loadingAuth } = useApp();

  const [videos, setVideos] = useState<Video[]>([]);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [retryingId, setRetryingId] = useState<string | null>(null);

  const loadVideos = useCallback(async () => {
    if (!user) return;
    setLoading(true);
    try {
      const list = await api.listVideos({
        search: search || undefined,
        status: statusFilter || undefined,
        project_id: initialProjectId || undefined,
      });
      setVideos(list);
    } finally {
      setLoading(false);
    }
  }, [user, search, statusFilter, initialProjectId]);

  useEffect(() => {
    if (!loadingAuth && user) {
      loadVideos();
    } else if (!loadingAuth) {
      setLoading(false);
    }
  }, [loadingAuth, user, loadVideos]);

  async function handleRetry(jobId: string) {
    setRetryingId(jobId);
    try {
      await api.retryJob(jobId);
      await loadVideos();
    } finally {
      setRetryingId(null);
    }
  }

  async function handleDelete(videoId: string) {
    await api.deleteVideo(videoId);
    await loadVideos();
  }

  if (!loadingAuth && !user) {
    return (
      <div className="rounded-3xl border border-slate-200 bg-white p-10 text-center dark:border-slate-800 dark:bg-slate-900">
        <h1 className="text-xl font-bold">Sign in to view Video History</h1>
        <Link
          href="/login"
          className="mt-4 inline-block rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white"
        >
          Sign In
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-bold text-slate-900 dark:text-white">
            <History className="h-6 w-6 text-indigo-500" />
            Video History
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Search, inspect, retry, or manage all processed YouTube and
            uploaded videos.
          </p>
        </div>
        <Link
          href="/analyzer"
          className="rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-500"
        >
          Analyze New Video
        </Link>
      </div>

      <div className="flex flex-col gap-3 sm:flex-row">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by title or channel name..."
            className="w-full rounded-xl border border-slate-200 bg-white py-2.5 pl-10 pr-4 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none dark:border-slate-800 dark:bg-slate-900 dark:text-white"
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm text-slate-900 dark:border-slate-800 dark:bg-slate-900 dark:text-white"
        >
          <option value="">All Statuses</option>
          <option value="completed">Completed</option>
          <option value="processing">Processing</option>
          <option value="queued">Queued</option>
          <option value="awaiting_upload">Upload Required</option>
          <option value="failed">Failed</option>
        </select>
      </div>

      {loading ? (
        <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500 dark:border-slate-800 dark:bg-slate-900">
          Loading history...
        </div>
      ) : videos.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-300 p-10 text-center text-sm text-slate-500 dark:border-slate-800 dark:text-slate-400">
          No matching videos found.
        </div>
      ) : (
        <div className="space-y-4">
          {videos.map((v) => (
            <div key={v.id} className="relative">
              <VideoProcessingCard
                video={v}
                onRetry={handleRetry}
                retrying={retryingId === v.latest_job?.id}
              />
              <button
                type="button"
                onClick={() => handleDelete(v.id)}
                title="Delete video record"
                className="absolute bottom-5 right-44 rounded-lg p-1.5 text-slate-400 transition hover:bg-rose-50 hover:text-rose-600 dark:hover:bg-rose-500/10 dark:hover:text-rose-400"
              >
                <Trash2 className="h-4 w-4" />
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export default function HistoryPage() {
  return (
    <Suspense
      fallback={
        <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500 dark:border-slate-800 dark:bg-slate-900">
          Loading video history...
        </div>
      }
    >
      <HistoryContent />
    </Suspense>
  );
}
