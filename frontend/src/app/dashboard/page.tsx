"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  Activity,
  CheckCircle2,
  FolderKanban,
  Plus,
  Sparkles,
  Video as VideoIcon,
} from "lucide-react";
import { VideoProcessingCard } from "@/components/VideoProcessingCard";
import { useApp } from "@/context/AppContext";
import { api } from "@/lib/api";
import type { Project, Video } from "@/lib/types";

export default function DashboardPage() {
  const { user, loadingAuth } = useApp();
  const [videos, setVideos] = useState<Video[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [loading, setLoading] = useState(true);
  const [retryingId, setRetryingId] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    if (!user) return;
    try {
      const [vList, pList] = await Promise.all([
        api.listVideos(),
        api.listProjects(),
      ]);
      setVideos(vList);
      setProjects(pList);
    } finally {
      setLoading(false);
    }
  }, [user]);

  useEffect(() => {
    if (!loadingAuth && user) {
      loadData();
    } else if (!loadingAuth) {
      setLoading(false);
    }
  }, [loadingAuth, user, loadData]);

  useEffect(() => {
    if (!user) return;
    const active = videos.some(
      (v) =>
        v.status === "queued" ||
        v.status === "processing" ||
        v.latest_job?.status === "running"
    );
    if (!active) return;
    const id = setInterval(loadData, 2500);
    return () => clearInterval(id);
  }, [user, videos, loadData]);

  async function handleRetry(jobId: string) {
    setRetryingId(jobId);
    try {
      await api.retryJob(jobId);
      await loadData();
    } finally {
      setRetryingId(null);
    }
  }

  if (!loadingAuth && !user) {
    return (
      <div className="rounded-3xl border border-slate-200 bg-white p-10 text-center dark:border-slate-800 dark:bg-slate-900">
        <h1 className="text-xl font-bold text-slate-900 dark:text-white">
          Sign in to view your VideoMind AI Dashboard
        </h1>
        <p className="mt-2 text-sm text-slate-500 dark:text-slate-400">
          Track long-duration background processing jobs, projects, and video
          history.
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

  const completedCount = videos.filter((v) => v.status === "completed").length;
  const activeCount = videos.filter(
    (v) => v.status === "queued" || v.status === "processing"
  ).length;

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
            Dashboard
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Monitor long-duration video queues, active segments, and projects.
          </p>
        </div>
        <Link
          href="/analyzer"
          className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-500"
        >
          <Plus className="h-4 w-4" />
          New Video Analysis
        </Link>
      </div>

      {/* KPI Summary Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900/70">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500 dark:text-slate-400">
            <span>Total Videos</span>
            <VideoIcon className="h-4 w-4 text-indigo-500" />
          </div>
          <p className="mt-2 text-3xl font-bold text-slate-900 dark:text-white">
            {videos.length}
          </p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900/70">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500 dark:text-slate-400">
            <span>Active Workers</span>
            <Activity className="h-4 w-4 text-cyan-500" />
          </div>
          <p className="mt-2 text-3xl font-bold text-slate-900 dark:text-white">
            {activeCount}
          </p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900/70">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500 dark:text-slate-400">
            <span>Completed Pipelines</span>
            <CheckCircle2 className="h-4 w-4 text-emerald-500" />
          </div>
          <p className="mt-2 text-3xl font-bold text-slate-900 dark:text-white">
            {completedCount}
          </p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900/70">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500 dark:text-slate-400">
            <span>Projects</span>
            <FolderKanban className="h-4 w-4 text-amber-500" />
          </div>
          <p className="mt-2 text-3xl font-bold text-slate-900 dark:text-white">
            {projects.length}
          </p>
        </div>
      </div>

      {/* Processing Queue */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="flex items-center gap-2 text-lg font-bold text-slate-900 dark:text-white">
            <Sparkles className="h-5 w-5 text-indigo-500" />
            Processing Pipeline Status
          </h2>
          <Link
            href="/history"
            className="text-xs font-semibold text-indigo-600 hover:underline dark:text-indigo-400"
          >
            All Videos →
          </Link>
        </div>

        {loading ? (
          <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500 dark:border-slate-800 dark:bg-slate-900">
            Loading pipeline status...
          </div>
        ) : videos.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-slate-300 p-10 text-center text-sm text-slate-500 dark:border-slate-800 dark:text-slate-400">
            No processing jobs yet. Launch your first video analysis!
          </div>
        ) : (
          <div className="space-y-4">
            {videos.slice(0, 8).map((video) => (
              <VideoProcessingCard
                key={video.id}
                video={video}
                onRetry={handleRetry}
                retrying={retryingId === video.latest_job?.id}
              />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
