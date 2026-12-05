"use client";

import React, { useState } from "react";
import { CheckCircle2, FileVideo, ShieldCheck, UploadCloud } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { SUPPORTED_LANGUAGES, type Project, type Video } from "@/lib/types";

export function AuthorizedUploadForm({
  projects,
  defaultLanguage = "en",
  attachToVideoId,
  onSuccess,
}: {
  projects?: Project[];
  defaultLanguage?: string;
  attachToVideoId?: string;
  onSuccess: (video: Video) => void;
}) {
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [targetLanguage, setTargetLanguage] = useState(defaultLanguage);
  const [projectId, setProjectId] = useState(projects?.[0]?.id || "");
  const [chunkSeconds, setChunkSeconds] = useState(300);
  const [frameInterval, setFrameInterval] = useState(60);
  const [confirmed, setConfirmed] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    if (!file) {
      setError("Please select a video or audio file to upload.");
      return;
    }
    if (!confirmed) {
      setError(
        "Please confirm that you own or have explicit permission to process this media."
      );
      return;
    }

    setUploading(true);
    try {
      const formData = new FormData();
      formData.append("file", file);
      formData.append("authorization_confirmed", "true");

      let result: Video;
      if (attachToVideoId) {
        result = await api.attachMediaToVideo(attachToVideoId, formData);
      } else {
        if (title.trim()) formData.append("title", title.trim());
        formData.append("target_language", targetLanguage);
        if (projectId) formData.append("project_id", projectId);
        formData.append("audio_chunk_seconds", String(chunkSeconds));
        formData.append("frame_interval_seconds", String(frameInterval));
        result = await api.uploadMedia(formData);
      }
      onSuccess(result);
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Failed to upload media file."
      );
    } finally {
      setUploading(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <div className="rounded-xl border-2 border-dashed border-slate-300 bg-slate-50 p-5 text-center transition hover:border-indigo-400 dark:border-slate-700 dark:bg-slate-900/60">
        <input
          id={attachToVideoId ? `upload-${attachToVideoId}` : "media-upload-input"}
          type="file"
          accept="video/*,audio/*,.mp4,.mkv,.webm,.mov,.mp3,.wav,.m4a,.flac,.ogg"
          className="hidden"
          onChange={(e) => {
            const selected = e.target.files?.[0] || null;
            setFile(selected);
            if (selected && !title) {
              setTitle(selected.name.replace(/\.[^/.]+$/, ""));
            }
          }}
        />
        <label
          htmlFor={
            attachToVideoId ? `upload-${attachToVideoId}` : "media-upload-input"
          }
          className="flex cursor-pointer flex-col items-center gap-2"
        >
          {file ? (
            <>
              <CheckCircle2 className="h-8 w-8 text-emerald-500" />
              <span className="text-sm font-semibold text-slate-900 dark:text-white">
                {file.name}
              </span>
              <span className="text-xs text-slate-500 dark:text-slate-400">
                {(file.size / (1024 * 1024)).toFixed(2)} MB — Click to change
              </span>
            </>
          ) : (
            <>
              <UploadCloud className="h-8 w-8 text-indigo-500" />
              <span className="text-sm font-semibold text-slate-800 dark:text-slate-200">
                Select authorized video or audio file
              </span>
              <span className="text-xs text-slate-500 dark:text-slate-400">
                MP4, MKV, WebM, MOV, MP3, WAV, M4A, FLAC (supports 10+ hour media)
              </span>
            </>
          )}
        </label>
      </div>

      {!attachToVideoId && (
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-300">
              Video Title (optional)
            </label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g., Distributed Systems Lecture Part 1"
              className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-white"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-300">
              Target Language
            </label>
            <select
              value={targetLanguage}
              onChange={(e) => setTargetLanguage(e.target.value)}
              className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-white"
            >
              {SUPPORTED_LANGUAGES.map((lang) => (
                <option key={lang.code} value={lang.code}>
                  {lang.label}
                </option>
              ))}
            </select>
          </div>
          {projects && projects.length > 0 && (
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-300">
                Project
              </label>
              <select
                value={projectId}
                onChange={(e) => setProjectId(e.target.value)}
                className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-white"
              >
                <option value="">No project</option>
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </select>
            </div>
          )}
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-300">
                Chunk (sec)
              </label>
              <input
                type="number"
                min={30}
                max={1800}
                value={chunkSeconds}
                onChange={(e) => setChunkSeconds(Number(e.target.value))}
                className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-white"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-300">
                Frame (sec)
              </label>
              <input
                type="number"
                min={5}
                max={600}
                value={frameInterval}
                onChange={(e) => setFrameInterval(Number(e.target.value))}
                className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-white"
              />
            </div>
          </div>
        </div>
      )}

      <label className="flex items-start gap-2.5 rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs text-slate-700 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300">
        <input
          type="checkbox"
          checked={confirmed}
          onChange={(e) => setConfirmed(e.target.checked)}
          className="mt-0.5 h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
        />
        <span>
          <strong className="inline-flex items-center gap-1 font-semibold text-slate-900 dark:text-white">
            <ShieldCheck className="h-3.5 w-3.5 text-emerald-500" />
            Authorization Attestation:
          </strong>{" "}
          I confirm that I own the copyright or have explicit license/permission
          to upload and process this media file.
        </span>
      </label>

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs font-medium text-rose-700 dark:border-rose-500/30 dark:bg-rose-500/10 dark:text-rose-300">
          {error}
        </div>
      )}

      <button
        type="submit"
        disabled={uploading}
        className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-500 disabled:opacity-60"
      >
        <FileVideo className="h-4 w-4" />
        {uploading ? "Uploading & Starting Pipeline..." : "Upload & Process Media"}
      </button>
    </form>
  );
}
