"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  BookmarkPlus,
  Download,
  FileCode2,
  FileText,
  Globe,
  Trash2,
} from "lucide-react";
import { api } from "@/lib/api";
import { SUPPORTED_LANGUAGES, type SavedNoteItem } from "@/lib/types";

const EXPORT_SECTIONS = [
  { key: "overview", label: "Video Overview & Metadata" },
  { key: "summaries", label: "Quick, Detailed & Complete Summaries" },
  { key: "chapters", label: "Chapter-wise Summary & Notes" },
  { key: "teaching_style", label: "Instructor Teaching Style" },
  { key: "transcript", label: "Full Word-to-Word Transcript" },
  { key: "code", label: "Extracted Programming Code & Line-by-Line" },
  { key: "visuals", label: "Visuals, Diagrams, Slides & Explanations" },
  { key: "interview", label: "Interview Questions & Answers" },
  { key: "conclusion", label: "Final Conclusion" },
];

export function DownloadDocumentsPanel({
  videoId,
  defaultLanguage,
}: {
  videoId: string;
  defaultLanguage: string;
}) {
  const [lang, setLang] = useState(defaultLanguage || "en");

  useEffect(() => {
    if (defaultLanguage) {
      setLang(defaultLanguage);
    }
  }, [defaultLanguage]);
  const [docMode, setDocMode] = useState<"complete" | "custom">("complete");
  const [selectedSections, setSelectedSections] = useState<string[]>(
    EXPORT_SECTIONS.map((s) => s.key)
  );

  // Saved Notes state
  const [notes, setNotes] = useState<SavedNoteItem[]>([]);
  const [noteTitle, setNoteTitle] = useState("");
  const [noteContent, setNoteContent] = useState("");
  const [noteTimestamp, setNoteTimestamp] = useState("");
  const [savingNote, setSavingNote] = useState(false);
  const [downloadingKey, setDownloadingKey] = useState<string | null>(null);
  const [downloadError, setDownloadError] = useState<string | null>(null);

  async function handleDownload(
    key: string,
    url: string,
    fallbackFilename: string
  ) {
    setDownloadingKey(key);
    setDownloadError(null);
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), 90000);
    try {
      const token =
        typeof window !== "undefined"
          ? window.localStorage.getItem("videomind_token")
          : null;
      const resp = await fetch(url, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
        signal: controller.signal,
      });
      if (!resp.ok) {
        let detail = `Download failed (HTTP ${resp.status})`;
        try {
          const errJson = await resp.json();
          if (errJson?.detail) detail = String(errJson.detail);
        } catch {
          // ignore
        }
        throw new Error(detail);
      }
      const blob = await resp.blob();
      const cd = resp.headers.get("content-disposition") || "";
      const match = cd.match(/filename="?([^";]+)"?/i);
      const filename = match?.[1] || fallbackFilename;
      const blobUrl = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = blobUrl;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(blobUrl);
    } catch (err) {
      setDownloadError(
        err instanceof Error && err.name === "AbortError"
          ? "Download timed out. Try Custom Sections (Summaries) for faster export."
          : err instanceof Error
            ? err.message
            : "Failed to download document."
      );
    } finally {
      window.clearTimeout(timer);
      setDownloadingKey(null);
    }
  }

  const loadNotes = useCallback(async () => {
    try {
      const list = await api.listSavedNotes(videoId);
      setNotes(list);
    } catch {
      // ignore
    }
  }, [videoId]);

  useEffect(() => {
    loadNotes();
  }, [loadNotes]);

  function toggleSection(key: string) {
    setSelectedSections((prev) =>
      prev.includes(key) ? prev.filter((k) => k !== key) : [...prev, key]
    );
  }

  async function handleSaveNote(e: React.FormEvent) {
    e.preventDefault();
    if (!noteTitle.trim() || !noteContent.trim()) return;
    setSavingNote(true);
    try {
      await api.createSavedNote(videoId, {
        title: noteTitle.trim(),
        content: noteContent.trim(),
        timestamp_label: noteTimestamp.trim() || undefined,
      });
      setNoteTitle("");
      setNoteContent("");
      setNoteTimestamp("");
      await loadNotes();
    } finally {
      setSavingNote(false);
    }
  }

  const activeSections = docMode === "complete" ? undefined : selectedSections;

  return (
    <div className="space-y-6">
      <div className="rounded-2xl border border-slate-200 bg-slate-50 p-5 dark:border-slate-800 dark:bg-slate-950">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2 text-xs font-bold text-slate-800 dark:text-slate-200">
            <Globe className="h-4 w-4 text-indigo-500" />
            <span>Document Output Language:</span>
            <select
              value={lang}
              onChange={(e) => setLang(e.target.value)}
              className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium dark:border-slate-700 dark:bg-slate-900 dark:text-white"
            >
              {SUPPORTED_LANGUAGES.map((l) => (
                <option key={l.code} value={l.code}>
                  {l.label}
                </option>
              ))}
            </select>
          </div>

          <div className="inline-flex rounded-xl border border-slate-200 bg-white p-0.5 text-xs dark:border-slate-800 dark:bg-slate-900">
            <button
              type="button"
              onClick={() => setDocMode("complete")}
              className={`rounded-lg px-3 py-1 font-semibold ${
                docMode === "complete"
                  ? "bg-indigo-600 text-white"
                  : "text-slate-600 dark:text-slate-300"
              }`}
            >
              Complete Document
            </button>
            <button
              type="button"
              onClick={() => setDocMode("custom")}
              className={`rounded-lg px-3 py-1 font-semibold ${
                docMode === "custom"
                  ? "bg-indigo-600 text-white"
                  : "text-slate-600 dark:text-slate-300"
              }`}
            >
              Custom Sections
            </button>
          </div>
        </div>

        {docMode === "custom" && (
          <div className="mb-4 grid gap-2 rounded-xl border border-slate-200 bg-white p-3.5 text-xs dark:border-slate-800 dark:bg-slate-900 sm:grid-cols-3">
            {EXPORT_SECTIONS.map((s) => (
              <label key={s.key} className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={selectedSections.includes(s.key)}
                  onChange={() => toggleSection(s.key)}
                  className="h-3.5 w-3.5 rounded border-slate-300 text-indigo-600"
                />
                <span>{s.label}</span>
              </label>
            ))}
          </div>
        )}

        {downloadError && (
          <div className="mb-3 rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700 dark:border-rose-500/30 dark:bg-rose-500/10 dark:text-rose-300">
            {downloadError}
          </div>
        )}

        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <button
            type="button"
            disabled={downloadingKey !== null}
            onClick={() =>
              handleDownload(
                "docx",
                api.getExportUrl(videoId, "docx", lang, activeSections),
                `VideoMind_${lang}.docx`
              )
            }
            className="flex items-center justify-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-xs font-semibold text-white shadow-sm hover:bg-indigo-500 disabled:opacity-60"
          >
            <Download className="h-4 w-4" />
            {downloadingKey === "docx" ? "Preparing DOCX..." : "Download DOCX"}
          </button>
          <button
            type="button"
            disabled={downloadingKey !== null}
            onClick={() =>
              handleDownload(
                "pdf",
                api.getExportUrl(videoId, "pdf", lang, activeSections),
                `VideoMind_${lang}.pdf`
              )
            }
            className="flex items-center justify-center gap-2 rounded-xl bg-cyan-600 px-4 py-2.5 text-xs font-semibold text-white shadow-sm hover:bg-cyan-500 disabled:opacity-60"
          >
            <Download className="h-4 w-4" />
            {downloadingKey === "pdf" ? "Preparing PDF..." : "Download PDF"}
          </button>
          <button
            type="button"
            disabled={downloadingKey !== null}
            onClick={() =>
              handleDownload(
                "transcript",
                api.getExportUrl(videoId, "transcript", lang),
                `Transcript_${lang}.txt`
              )
            }
            className="flex items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-xs font-semibold text-slate-700 hover:bg-slate-100 disabled:opacity-60 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
          >
            <FileText className="h-4 w-4 text-indigo-500" />
            {downloadingKey === "transcript"
              ? "Preparing TXT..."
              : "Full Transcript (.txt)"}
          </button>
          <button
            type="button"
            disabled={downloadingKey !== null}
            onClick={() =>
              handleDownload(
                "code",
                api.getExportUrl(videoId, "code", lang),
                "Code_Files.zip"
              )
            }
            className="flex items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-xs font-semibold text-slate-700 hover:bg-slate-100 disabled:opacity-60 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
          >
            <FileCode2 className="h-4 w-4 text-emerald-500" />
            {downloadingKey === "code" ? "Preparing ZIP..." : "Code Files (.zip)"}
          </button>
          <button
            type="button"
            disabled={downloadingKey !== null}
            onClick={() =>
              handleDownload(
                "summary",
                api.getExportUrl(videoId, "summary", lang),
                `Summary_${lang}.md`
              )
            }
            className="flex items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-100 disabled:opacity-60 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
          >
            {downloadingKey === "summary" ? "Preparing..." : "Summary (.md)"}
          </button>
          <button
            type="button"
            disabled={downloadingKey !== null}
            onClick={() =>
              handleDownload(
                "chapters",
                api.getExportUrl(videoId, "chapters", lang),
                `Chapters_${lang}.md`
              )
            }
            className="flex items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-100 disabled:opacity-60 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
          >
            {downloadingKey === "chapters"
              ? "Preparing..."
              : "Chapter Notes (.md)"}
          </button>
          <button
            type="button"
            disabled={downloadingKey !== null}
            onClick={() =>
              handleDownload(
                "visuals",
                api.getExportUrl(videoId, "visuals", lang),
                `Visuals_${lang}.md`
              )
            }
            className="flex items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-100 disabled:opacity-60 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
          >
            {downloadingKey === "visuals"
              ? "Preparing..."
              : "Visual Notes (.md)"}
          </button>
        </div>
      </div>

      {/* Save Personal Study Notes */}
      <div className="rounded-2xl border border-slate-200 p-5 dark:border-slate-800">
        <h3 className="mb-3 flex items-center gap-2 text-sm font-bold text-slate-900 dark:text-white">
          <BookmarkPlus className="h-4 w-4 text-indigo-500" />
          Save Personal Study Notes
        </h3>
        <form onSubmit={handleSaveNote} className="space-y-3">
          <div className="grid gap-3 sm:grid-cols-3">
            <input
              type="text"
              required
              value={noteTitle}
              onChange={(e) => setNoteTitle(e.target.value)}
              placeholder="Note title"
              className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-950 dark:text-white sm:col-span-2"
            />
            <input
              type="text"
              value={noteTimestamp}
              onChange={(e) => setNoteTimestamp(e.target.value)}
              placeholder="Timestamp (e.g. 01:15:00)"
              className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-950 dark:text-white"
            />
          </div>
          <textarea
            rows={2}
            required
            value={noteContent}
            onChange={(e) => setNoteContent(e.target.value)}
            placeholder="Write your takeaway or bookmark..."
            className="w-full rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs dark:border-slate-700 dark:bg-slate-950 dark:text-white"
          />
          <button
            type="submit"
            disabled={savingNote}
            className="rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-500 disabled:opacity-60"
          >
            {savingNote ? "Saving..." : "Save Note"}
          </button>
        </form>

        {notes.length > 0 && (
          <div className="mt-4 space-y-2">
            {notes.map((n) => (
              <div
                key={n.id}
                className="flex items-start justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs dark:border-slate-800 dark:bg-slate-950"
              >
                <div>
                  <p className="font-bold text-slate-900 dark:text-white">
                    {n.title}{" "}
                    {n.timestamp_label && (
                      <span className="font-mono text-indigo-500">
                        [{n.timestamp_label}]
                      </span>
                    )}
                  </p>
                  <p className="mt-0.5 text-slate-600 dark:text-slate-300">
                    {n.content}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={async () => {
                    await api.deleteSavedNote(videoId, n.id);
                    await loadNotes();
                  }}
                  className="text-slate-400 hover:text-rose-500"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
