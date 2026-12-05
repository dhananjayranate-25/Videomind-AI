"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { FolderKanban, Plus, Trash2 } from "lucide-react";
import { useApp } from "@/context/AppContext";
import { api, ApiError } from "@/lib/api";
import { SUPPORTED_LANGUAGES, type Project } from "@/lib/types";

export default function ProjectsPage() {
  const { user, loadingAuth } = useApp();
  const [projects, setProjects] = useState<Project[]>([]);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [defaultLanguage, setDefaultLanguage] = useState("en");
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadProjects = useCallback(async () => {
    if (!user) return;
    const list = await api.listProjects();
    setProjects(list);
  }, [user]);

  useEffect(() => {
    if (!loadingAuth && user) {
      loadProjects();
    }
  }, [loadingAuth, user, loadProjects]);

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    if (!name.trim()) return;
    setCreating(true);
    try {
      await api.createProject({
        name: name.trim(),
        description: description.trim() || undefined,
        default_language: defaultLanguage,
      });
      setName("");
      setDescription("");
      await loadProjects();
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Failed to create project."
      );
    } finally {
      setCreating(false);
    }
  }

  async function handleDelete(projectId: string) {
    await api.deleteProject(projectId);
    await loadProjects();
  }

  if (!loadingAuth && !user) {
    return (
      <div className="rounded-3xl border border-slate-200 bg-white p-10 text-center dark:border-slate-800 dark:bg-slate-900">
        <h1 className="text-xl font-bold">Sign in to manage My Projects</h1>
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
    <div className="space-y-8">
      <div>
        <h1 className="flex items-center gap-2 text-2xl font-bold text-slate-900 dark:text-white">
          <FolderKanban className="h-6 w-6 text-indigo-500" />
          My Projects
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Organize long-duration courses, podcasts, and research playlists into
          dedicated projects.
        </p>
      </div>

      <form
        onSubmit={handleCreate}
        className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900/80"
      >
        <h2 className="mb-4 text-sm font-bold text-slate-900 dark:text-white">
          Create New Project
        </h2>
        <div className="grid gap-4 sm:grid-cols-3">
          <input
            type="text"
            required
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Project name (e.g. Stanford CS229)"
            className="rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-950 dark:text-white"
          />
          <input
            type="text"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Optional description"
            className="rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-950 dark:text-white"
          />
          <div className="flex gap-2">
            <select
              value={defaultLanguage}
              onChange={(e) => setDefaultLanguage(e.target.value)}
              className="flex-1 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-950 dark:text-white"
            >
              {SUPPORTED_LANGUAGES.map((l) => (
                <option key={l.code} value={l.code}>
                  {l.label}
                </option>
              ))}
            </select>
            <button
              type="submit"
              disabled={creating}
              className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-500 disabled:opacity-60"
            >
              <Plus className="h-4 w-4" />
              Create
            </button>
          </div>
        </div>
        {error && <p className="mt-2 text-xs text-rose-500">{error}</p>}
      </form>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {projects.map((p) => (
          <div
            key={p.id}
            className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900/70"
          >
            <div>
              <div className="flex items-start justify-between gap-2">
                <h3 className="font-bold text-slate-900 dark:text-white">
                  {p.name}
                </h3>
                <button
                  type="button"
                  onClick={() => handleDelete(p.id)}
                  className="rounded-lg p-1 text-slate-400 hover:bg-rose-50 hover:text-rose-600 dark:hover:bg-rose-500/10"
                  title="Delete project"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
              <p className="mt-1.5 text-xs text-slate-500 dark:text-slate-400">
                {p.description || "No description provided."}
              </p>
            </div>
            <div className="mt-5 flex items-center justify-between border-t border-slate-100 pt-3 text-xs dark:border-slate-800">
              <span className="text-slate-500 dark:text-slate-400">
                {p.video_count} videos • Lang: {p.default_language.toUpperCase()}
              </span>
              <Link
                href={`/history?project_id=${p.id}`}
                className="font-semibold text-indigo-600 hover:underline dark:text-indigo-400"
              >
                Open Videos →
              </Link>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
