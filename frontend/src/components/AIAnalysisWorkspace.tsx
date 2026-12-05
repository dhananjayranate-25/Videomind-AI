"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  BookOpen,
  Bot,
  Check,
  CheckCircle2,
  Code2,
  Copy,
  Download,
  FileText,
  Globe,
  GraduationCap,
  Image as ImageIcon,
  LayoutGrid,
  Layers,
  ListChecks,
  Loader2,
  RefreshCw,
  Search,
  Sparkles,
  UserCheck,
} from "lucide-react";
import { AIChatPanel } from "@/components/AIChatPanel";
import { CodeAndVisualsPanel } from "@/components/CodeAndVisualsPanel";
import { DownloadDocumentsPanel } from "@/components/DownloadDocumentsPanel";
import { api, ApiError } from "@/lib/api";
import {
  SUPPORTED_LANGUAGES,
  type TranscriptData,
  type VideoAnalysisData,
} from "@/lib/types";

type TabId =
  | "overview"
  | "quick_summary"
  | "detailed_summary"
  | "complete_summary"
  | "full_transcript"
  | "chapter_notes"
  | "teaching_style"
  | "code_explorer"
  | "image_gallery"
  | "visual_explorer"
  | "ai_chat"
  | "download_documents";

function formatSummaryParagraphs(text?: string | null): string[] {
  const clean = (text || "").trim();
  if (!clean) return [];
  const rawBlocks = clean.split(/\n{2,}/).map((b) => b.trim()).filter(Boolean);
  const paragraphs: string[] = [];
  for (const block of rawBlocks) {
    if (block.length <= 320) {
      paragraphs.push(block);
      continue;
    }
    const sentences = block.split(/(?<=[.!?।])\s+/).filter(Boolean);
    let current = "";
    let count = 0;
    for (const s of sentences) {
      if (current && (count >= 2 || current.length + s.length > 320)) {
        paragraphs.push(current.trim());
        current = s;
        count = 1;
      } else {
        current = current ? `${current} ${s}` : s;
        count += 1;
      }
    }
    if (current.trim()) paragraphs.push(current.trim());
  }
  return paragraphs;
}

const TABS: Array<{
  id: TabId;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}> = [
  { id: "overview", label: "Overview", icon: LayoutGrid },
  { id: "quick_summary", label: "Quick Summary", icon: Sparkles },
  { id: "detailed_summary", label: "Detailed Summary", icon: FileText },
  { id: "complete_summary", label: "Complete Summary", icon: BookOpen },
  { id: "full_transcript", label: "Full Transcript", icon: ListChecks },
  { id: "chapter_notes", label: "Chapter-wise Notes", icon: Layers },
  { id: "teaching_style", label: "Instructor Teaching Style", icon: GraduationCap },
  { id: "code_explorer", label: "Code Extraction", icon: Code2 },
  { id: "image_gallery", label: "Image Gallery", icon: LayoutGrid },
  { id: "visual_explorer", label: "Image Explanations", icon: ImageIcon },
  { id: "ai_chat", label: "AI Chat", icon: Bot },
  { id: "download_documents", label: "Download Documents", icon: Download },
];

export function AIAnalysisWorkspace({
  videoId,
  defaultLanguage,
  onSeekToSeconds,
}: {
  videoId: string;
  defaultLanguage: string;
  onSeekToSeconds?: (seconds: number) => void;
}) {
  const [activeTab, setActiveTab] = useState<TabId>("overview");
  const [analysis, setAnalysis] = useState<VideoAnalysisData | null>(null);
  const [transcript, setTranscript] = useState<TranscriptData | null>(null);
  const [loading, setLoading] = useState(true);
  const [translating, setTranslating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [summaryLang, setSummaryLang] = useState(defaultLanguage || "en");
  const [transcriptLang, setTranscriptLang] = useState(defaultLanguage || "en");
  const [chapterLang, setChapterLang] = useState(defaultLanguage || "en");
  const [teachingStyleKey, setTeachingStyleKey] = useState("instructor_sequence");
  const [transcriptViewMode, setTranscriptViewMode] = useState<
    "both" | "original" | "translated"
  >("both");
  const [transcriptSearch, setTranscriptSearch] = useState("");
  const [copiedSummary, setCopiedSummary] = useState(false);
  const [highlightTimestamp, setHighlightTimestamp] = useState<string | null>(null);

  const loadAnalysis = useCallback(
    async (sLang?: string, cLang?: string) => {
      const targetS = sLang || summaryLang;
      const cacheKey = `vm_analysis_${videoId}_${targetS}`;
      try {
        if (typeof window !== "undefined" && !sLang) {
          const cachedRaw = window.localStorage.getItem(cacheKey);
          if (cachedRaw) {
            setAnalysis(JSON.parse(cachedRaw));
            setLoading(false);
          }
        }
      } catch {
        // ignore storage parse error
      }
      try {
        const data = await api.getVideoAnalysis(videoId, {
          summary_lang: targetS,
          chapter_lang: cLang || chapterLang,
        });
        setAnalysis(data);
        setError(null);
        try {
          if (typeof window !== "undefined") {
            window.localStorage.setItem(cacheKey, JSON.stringify(data));
          }
        } catch {
          // ignore storage quota error
        }
      } catch (err) {
        setError(
          err instanceof ApiError
            ? err.message
            : "Could not load AI understanding analysis."
        );
      } finally {
        setLoading(false);
      }
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [videoId]
  );

  const loadTranscript = useCallback(
    async (tLang?: string) => {
      try {
        const data = await api.getVideoTranscript(
          videoId,
          tLang || transcriptLang
        );
        setTranscript(data);
      } catch {
        // Ignore if transcript not yet ready
      }
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [videoId]
  );

  useEffect(() => {
    loadAnalysis();
    loadTranscript();
  }, [loadAnalysis, loadTranscript]);

  async function handleSummaryLangChange(newLang: string) {
    setSummaryLang(newLang);
    setTranslating(true);
    try {
      await api.translateVideoSection(videoId, "summary", newLang);
      await loadAnalysis(newLang, chapterLang);
    } finally {
      setTranslating(false);
    }
  }

  async function handleChapterLangChange(newLang: string) {
    setChapterLang(newLang);
    setTranslating(true);
    try {
      await api.translateVideoSection(videoId, "chapter_notes", newLang);
      await loadAnalysis(summaryLang, newLang);
    } finally {
      setTranslating(false);
    }
  }

  async function handleTranscriptLangChange(newLang: string) {
    setTranscriptLang(newLang);
    setTranslating(true);
    try {
      await api.translateVideoSection(videoId, "transcript", newLang);
      await loadTranscript(newLang);
    } finally {
      setTranslating(false);
    }
  }

  async function handleConvertAllToLanguage(newLang: string) {
    setSummaryLang(newLang);
    setTranscriptLang(newLang);
    setChapterLang(newLang);
    setTranslating(true);
    try {
      // Translate summary first so the UI updates immediately without waiting for 100+ transcript lines
      await api.translateVideoSection(videoId, "summary", newLang);
      await loadAnalysis(newLang, newLang);
    } finally {
      setTranslating(false);
    }
    // Load transcript & chapter translations in background without locking buttons
    api.translateVideoSection(videoId, "chapter_notes", newLang).catch(() => {});
    loadTranscript(newLang);
  }

  async function handleReprocess() {
    setTranslating(true);
    try {
      const updated = await api.runAiAnalysis(videoId, {
        target_language: summaryLang,
        force_reprocess: true,
      });
      setAnalysis(updated);
      await loadTranscript(transcriptLang);
    } finally {
      setTranslating(false);
    }
  }

  if (loading) {
    return (
      <div className="rounded-3xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500 dark:border-slate-800 dark:bg-slate-900">
        <Loader2 className="mx-auto mb-2 h-6 w-6 animate-spin text-indigo-500" />
        Loading saved video summary &amp; analysis...
      </div>
    );
  }

  if (error || !analysis) {
    return (
      <div className="rounded-3xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-700 dark:border-rose-500/30 dark:bg-rose-500/10 dark:text-rose-300">
        {error || "AI Analysis unavailable."}
      </div>
    );
  }

  const summaries = analysis.summaries || {};
  const teaching = analysis.teaching || {};
  const teachingTopics = teaching.topics || [];
  const styleViews = teaching.style_views || {};
  const availableStyles = teaching.available_styles || {};

  return (
    <section className="space-y-5 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900/80">
      {/* Section 2 Header & Completeness Coverage Bar */}
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-200 pb-4 dark:border-slate-800">
        <div>
          <h2 className="flex items-center gap-2 text-lg font-bold text-slate-900 dark:text-white">
            <Sparkles className="h-5 w-5 text-indigo-500" />
            Complete AI Understanding &amp; Multilingual Learning
          </h2>
          <div className="mt-1 flex flex-wrap items-center gap-3 text-xs text-slate-500 dark:text-slate-400">
            <span className="inline-flex items-center gap-1">
              {analysis.is_complete ? (
                <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />
              ) : (
                <AlertTriangle className="h-3.5 w-3.5 text-amber-500" />
              )}
              Coverage: {analysis.coverage_percent.toFixed(1)}% (
              {analysis.covered_segments}/{analysis.total_expected_segments}{" "}
              segments)
            </span>
            <span>Detected Language: {analysis.detected_language.toUpperCase()}</span>
            {analysis.preserved_technical_terms.length > 0 && (
              <span>
                Preserved Technical Terms:{" "}
                {analysis.preserved_technical_terms.slice(0, 6).join(", ")}
              </span>
            )}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center gap-1.5 rounded-xl border border-indigo-200 bg-indigo-50/70 px-2.5 py-1 text-xs dark:border-indigo-500/30 dark:bg-indigo-500/10">
            <Globe className="h-3.5 w-3.5 text-indigo-500" />
            <span className="font-semibold text-indigo-700 dark:text-indigo-300">
              Summary Language:
            </span>
            <select
              aria-label="Convert all sections to language"
              value={summaryLang}
              disabled={translating}
              onChange={(e) => handleConvertAllToLanguage(e.target.value)}
              className="rounded-lg border border-indigo-200 bg-white px-2 py-0.5 text-xs font-semibold text-slate-900 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
            >
              {SUPPORTED_LANGUAGES.map((l) => (
                <option key={l.code} value={l.code}>
                  {l.label}
                </option>
              ))}
            </select>
          </div>
          <button
            type="button"
            onClick={() => setActiveTab("ai_chat")}
            className={`inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-semibold shadow-sm transition ${
              activeTab === "ai_chat"
                ? "bg-cyan-600 text-white"
                : "border border-cyan-500/40 bg-cyan-500/10 text-cyan-600 hover:bg-cyan-500/20 dark:text-cyan-300"
            }`}
          >
            <Bot className="h-3.5 w-3.5" />
            Ask AI Chat
          </button>
          <a
            href={api.getExportUrl(videoId, "docx", summaryLang, [
              "overview",
              "summaries",
              "conclusion",
            ])}
            download
            className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white shadow-sm hover:bg-emerald-500"
          >
            <Download className="h-3.5 w-3.5" />
            Summary DOCX ({summaryLang.toUpperCase()})
          </a>
          <a
            href={api.getExportUrl(videoId, "pdf", summaryLang, [
              "overview",
              "summaries",
              "conclusion",
            ])}
            download
            className="inline-flex items-center gap-1.5 rounded-xl bg-cyan-600 px-3 py-1.5 text-xs font-semibold text-white shadow-sm hover:bg-cyan-500"
          >
            <Download className="h-3.5 w-3.5" />
            Summary PDF ({summaryLang.toUpperCase()})
          </a>
          <a
            href={api.getExportUrl(videoId, "docx", summaryLang)}
            download
            className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white shadow-sm hover:bg-indigo-500"
          >
            <Download className="h-3.5 w-3.5" />
            Complete DOCX ({summaryLang.toUpperCase()})
          </a>
          <button
            type="button"
            disabled={translating}
            onClick={handleReprocess}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-60 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
          >
            <RefreshCw
              className={`h-3.5 w-3.5 ${translating ? "animate-spin" : ""}`}
            />
            {translating ? "Updating..." : "Refresh AI Analysis"}
          </button>
        </div>
      </div>

      {/* 7 Mandatory Tabs */}
      <div className="flex flex-wrap gap-1.5 border-b border-slate-200 pb-3 dark:border-slate-800">
        {TABS.map((tab) => {
          const Icon = tab.icon;
          const active = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => setActiveTab(tab.id)}
              className={`inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-semibold transition ${
                active
                  ? "bg-indigo-600 text-white shadow-sm"
                  : "bg-slate-100 text-slate-700 hover:bg-slate-200 dark:bg-slate-800/80 dark:text-slate-300 dark:hover:bg-slate-800"
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
              {tab.label}
            </button>
          );
        })}
      </div>

      {/* Per-Section Language Controls */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-slate-50 px-4 py-2.5 text-xs dark:border-slate-800 dark:bg-slate-950">
        <div className="flex items-center gap-2 font-medium text-slate-600 dark:text-slate-300">
          <Globe className="h-4 w-4 text-indigo-500" />
          <span>Output Language Switcher:</span>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          {activeTab !== "full_transcript" && activeTab !== "chapter_notes" && (
            <label className="flex items-center gap-1.5">
              <span className="text-slate-500">Summary &amp; Teaching:</span>
              <select
                value={summaryLang}
                onChange={(e) => handleSummaryLangChange(e.target.value)}
                className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium dark:border-slate-700 dark:bg-slate-900 dark:text-white"
              >
                {SUPPORTED_LANGUAGES.map((l) => (
                  <option key={l.code} value={l.code}>
                    {l.label}
                  </option>
                ))}
              </select>
            </label>
          )}
          {activeTab === "full_transcript" && (
            <label className="flex items-center gap-1.5">
              <span className="text-slate-500">Transcript Translation:</span>
              <select
                value={transcriptLang}
                onChange={(e) => handleTranscriptLangChange(e.target.value)}
                className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium dark:border-slate-700 dark:bg-slate-900 dark:text-white"
              >
                {SUPPORTED_LANGUAGES.map((l) => (
                  <option key={l.code} value={l.code}>
                    {l.label}
                  </option>
                ))}
              </select>
            </label>
          )}
          {activeTab === "chapter_notes" && (
            <label className="flex items-center gap-1.5">
              <span className="text-slate-500">Chapter Notes:</span>
              <select
                value={chapterLang}
                onChange={(e) => handleChapterLangChange(e.target.value)}
                className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium dark:border-slate-700 dark:bg-slate-900 dark:text-white"
              >
                {SUPPORTED_LANGUAGES.map((l) => (
                  <option key={l.code} value={l.code}>
                    {l.label}
                  </option>
                ))}
              </select>
            </label>
          )}
        </div>
      </div>

      {/* TAB 0: Overview */}
      {activeTab === "overview" && (
        <div className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-4">
            <div className="rounded-2xl border border-slate-200 p-4 dark:border-slate-800">
              <p className="text-xs text-slate-500">Coverage</p>
              <p className="mt-1 text-2xl font-bold text-emerald-500">
                {analysis.coverage_percent.toFixed(1)}%
              </p>
            </div>
            <div className="rounded-2xl border border-slate-200 p-4 dark:border-slate-800">
              <p className="text-xs text-slate-500">Chapters</p>
              <p className="mt-1 text-2xl font-bold text-slate-900 dark:text-white">
                {analysis.chapters.length}
              </p>
            </div>
            <div className="rounded-2xl border border-slate-200 p-4 dark:border-slate-800">
              <p className="text-xs text-slate-500">Transcript Utterances</p>
              <p className="mt-1 text-2xl font-bold text-slate-900 dark:text-white">
                {transcript?.total_utterances ?? 0}
              </p>
            </div>
            <div className="rounded-2xl border border-slate-200 p-4 dark:border-slate-800">
              <p className="text-xs text-slate-500">Interview Q&amp;A</p>
              <p className="mt-1 text-2xl font-bold text-slate-900 dark:text-white">
                {(summaries.interview_preparation || []).length}
              </p>
            </div>
          </div>
          <div className="rounded-2xl border border-slate-200 bg-slate-50/70 p-5 text-sm leading-relaxed text-slate-800 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-200">
            <div className="mb-2 flex items-center justify-between">
              <span className="text-xs font-bold uppercase text-indigo-500">
                Executive Overview
              </span>
              <button
                type="button"
                onClick={() => {
                  navigator.clipboard?.writeText(summaries.quick_summary || "");
                  setCopiedSummary(true);
                  setTimeout(() => setCopiedSummary(false), 1800);
                }}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-semibold dark:border-slate-700"
              >
                {copiedSummary ? (
                  <Check className="h-3.5 w-3.5 text-emerald-500" />
                ) : (
                  <Copy className="h-3.5 w-3.5" />
                )}
                {copiedSummary ? "Copied" : "Copy Summary"}
              </button>
            </div>
            <div className="space-y-3">
              {summaries.quick_summary ? (
                formatSummaryParagraphs(summaries.quick_summary).map((para, i) => (
                  <p key={i} className="leading-relaxed">
                    {para}
                  </p>
                ))
              ) : (
                <p>No overview generated yet.</p>
              )}
            </div>
          </div>

          {summaries.complete_summary && (
            <div className="rounded-2xl border border-slate-200 bg-slate-50/70 p-5 text-sm leading-relaxed text-slate-800 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-200">
              <p className="mb-3 text-xs font-bold uppercase text-cyan-500">
                Start-to-End Chronological Summary
              </p>
              <div className="space-y-3">
                {formatSummaryParagraphs(summaries.complete_summary).map((para, i) => (
                  <p key={i} className="leading-relaxed">
                    {para}
                  </p>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* TAB 1: Quick Summary */}
      {activeTab === "quick_summary" && (
        <div className="space-y-4">
          <div className="space-y-3 rounded-2xl border border-slate-200 bg-slate-50/70 p-5 text-sm leading-relaxed text-slate-800 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-200">
            {summaries.quick_summary ? (
              formatSummaryParagraphs(summaries.quick_summary).map((para, i) => (
                <p key={i} className="leading-relaxed">
                  {para}
                </p>
              ))
            ) : (
              <p>No quick summary generated yet.</p>
            )}
          </div>

          {summaries.important_points && (
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="rounded-2xl border border-slate-200 p-4 dark:border-slate-800">
                <h3 className="mb-2 text-xs font-bold uppercase tracking-wide text-indigo-500">
                  Key Definitions
                </h3>
                <ul className="space-y-1 text-xs text-slate-600 dark:text-slate-300">
                  {(summaries.important_points.definitions || []).map((d, i) => (
                    <li key={i}>• {d}</li>
                  ))}
                  {(!summaries.important_points.definitions ||
                    summaries.important_points.definitions.length === 0) && (
                    <li className="text-slate-400">No explicit definitions detected.</li>
                  )}
                </ul>
              </div>
              <div className="rounded-2xl border border-slate-200 p-4 dark:border-slate-800">
                <h3 className="mb-2 text-xs font-bold uppercase tracking-wide text-cyan-500">
                  Conclusions &amp; Takeaways
                </h3>
                <ul className="space-y-1 text-xs text-slate-600 dark:text-slate-300">
                  {(summaries.important_points.conclusions || []).map((c, i) => (
                    <li key={i}>• {c}</li>
                  ))}
                </ul>
              </div>
            </div>
          )}
        </div>
      )}

      {/* TAB 2: Detailed Summary */}
      {activeTab === "detailed_summary" && (
        <div className="space-y-4">
          <div className="space-y-3 rounded-2xl border border-slate-200 bg-slate-50/70 p-5 text-sm leading-relaxed text-slate-800 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-200">
            {summaries.detailed_summary ? (
              formatSummaryParagraphs(summaries.detailed_summary).map((para, i) => (
                <p key={i} className="leading-relaxed">
                  {para}
                </p>
              ))
            ) : (
              <p>No detailed summary available.</p>
            )}
          </div>

          {summaries.topic_wise_summary &&
            summaries.topic_wise_summary.length > 0 && (
              <div className="space-y-3">
                <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                  Topic-wise Grouping
                </h3>
                <div className="grid gap-3 sm:grid-cols-2">
                  {summaries.topic_wise_summary.map((grp, idx) => (
                    <div
                      key={idx}
                      className="rounded-2xl border border-slate-200 p-4 dark:border-slate-800"
                    >
                      <p className="mb-2 text-xs font-bold uppercase text-indigo-500">
                        {grp.topic_group}
                      </p>
                      <ul className="space-y-2 text-xs text-slate-700 dark:text-slate-300">
                        {grp.items.map((item, j) => (
                          <li key={j}>
                            <span className="font-mono text-[11px] text-slate-400">
                              [{item.timestamp}]
                            </span>{" "}
                            <strong>{item.title}:</strong> {item.summary}
                          </li>
                        ))}
                      </ul>
                    </div>
                  ))}
                </div>
              </div>
            )}
        </div>
      )}

      {/* TAB 3: Complete Summary + Study Notes */}
      {activeTab === "complete_summary" && (
        <div className="space-y-6">
          <div>
            <h3 className="mb-2 text-sm font-bold text-slate-900 dark:text-white">
              Chronological Beginning-to-End Summary
            </h3>
            <div className="space-y-3 rounded-2xl border border-slate-200 bg-slate-50/70 p-5 text-sm leading-relaxed text-slate-800 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-200">
              {summaries.complete_summary ? (
                formatSummaryParagraphs(summaries.complete_summary).map((para, i) => (
                  <p key={i} className="leading-relaxed">
                    {para}
                  </p>
                ))
              ) : (
                <p>No complete summary available.</p>
              )}
            </div>
          </div>

          {summaries.study_notes && summaries.study_notes.length > 0 && (
            <div>
              <h3 className="mb-2 text-sm font-bold text-slate-900 dark:text-white">
                Structured Study Notes
              </h3>
              <div className="space-y-3">
                {summaries.study_notes.map((note, idx) => (
                  <div
                    key={idx}
                    className="whitespace-pre-wrap rounded-2xl border border-slate-200 p-4 text-xs leading-relaxed text-slate-700 dark:border-slate-800 dark:text-slate-300"
                  >
                    {note}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* TAB 4: Full Transcript (Original + Translated + Search + Jump to Timestamp) */}
      {activeTab === "full_transcript" && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="relative min-w-[220px] flex-1">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-3.5 w-3.5 text-slate-400" />
              <input
                type="text"
                value={transcriptSearch}
                onChange={(e) => setTranscriptSearch(e.target.value)}
                placeholder="Search transcript or timestamp..."
                className="w-full rounded-xl border border-slate-200 bg-white py-1.5 pl-8 pr-3 text-xs dark:border-slate-800 dark:bg-slate-950 dark:text-white"
              />
            </div>
            <div className="text-xs text-slate-500 dark:text-slate-400">
              Utterances: <strong>{transcript?.total_utterances ?? 0}</strong> •
              Coverage: <strong>{transcript?.coverage_percent ?? 0}%</strong> •
              Unclear Segments: <strong>{transcript?.unclear_count ?? 0}</strong>
            </div>
            <div className="inline-flex rounded-xl border border-slate-200 p-0.5 text-xs dark:border-slate-800">
              {(["both", "original", "translated"] as const).map((mode) => (
                <button
                  key={mode}
                  type="button"
                  onClick={() => setTranscriptViewMode(mode)}
                  className={`rounded-lg px-3 py-1 font-semibold capitalize ${
                    transcriptViewMode === mode
                      ? "bg-indigo-600 text-white"
                      : "text-slate-600 dark:text-slate-300"
                  }`}
                >
                  {mode}
                </button>
              ))}
            </div>
          </div>

          {!transcript || transcript.segments.length === 0 ? (
            <div className="rounded-2xl border border-dashed border-slate-300 p-8 text-center text-xs text-slate-500 dark:border-slate-800">
              No spoken transcript utterances found for this video.
            </div>
          ) : (
            <div className="max-h-[540px] space-y-2.5 overflow-y-auto pr-1">
              {transcript.segments
                .filter((u) => {
                  if (!transcriptSearch.trim()) return true;
                  const q = transcriptSearch.toLowerCase();
                  return (
                    u.original_text.toLowerCase().includes(q) ||
                    (u.translated_text || "").toLowerCase().includes(q) ||
                    u.start_timestamp.includes(q)
                  );
                })
                .map((u) => (
                <div
                  key={u.id}
                  className={`rounded-2xl border p-3.5 text-xs ${
                    highlightTimestamp && u.start_timestamp === highlightTimestamp
                      ? "border-indigo-500 bg-indigo-500/10"
                      : "border-slate-200 bg-slate-50/60 dark:border-slate-800 dark:bg-slate-950"
                  }`}
                >
                  <div className="mb-1 flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() => onSeekToSeconds?.(u.start_seconds)}
                        title="Jump player to timestamp"
                        className="rounded bg-indigo-500/15 px-2 py-0.5 font-mono font-semibold text-indigo-600 hover:bg-indigo-500/25 dark:text-indigo-400"
                      >
                        {u.start_timestamp} → {u.end_timestamp}
                      </button>
                      <span className="font-semibold text-slate-800 dark:text-slate-200">
                        {u.speaker_label}
                      </span>
                      {u.is_unclear && (
                        <span className="rounded bg-amber-500/15 px-2 py-0.5 font-semibold text-amber-600 dark:text-amber-400">
                          Unclear Speech
                        </span>
                      )}
                    </div>
                    <span className="text-[11px] text-slate-400">
                      Conf: {Math.round(u.confidence * 100)}%
                    </span>
                  </div>

                  {(transcriptViewMode === "both" ||
                    transcriptViewMode === "original") && (
                    <p className="text-slate-800 dark:text-slate-200">
                      <span className="font-semibold text-slate-500">
                        [{u.original_language.toUpperCase()}]:{" "}
                      </span>
                      {u.original_text}
                    </p>
                  )}

                  {(transcriptViewMode === "both" ||
                    transcriptViewMode === "translated") &&
                    u.translated_text && (
                      <p className="mt-1 text-indigo-700 dark:text-indigo-300">
                        <span className="font-semibold">
                          [{transcript.target_language.toUpperCase()}]:{" "}
                        </span>
                        {u.translated_text}
                      </p>
                    )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* TAB 5: Chapter-wise Notes */}
      {activeTab === "chapter_notes" && (
        <div className="space-y-4">
          {analysis.chapters.map((ch) => (
            <div
              key={ch.id}
              className="rounded-2xl border border-slate-200 bg-slate-50/70 p-5 dark:border-slate-800 dark:bg-slate-950"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-base font-bold text-slate-900 dark:text-white">
                  Chapter {ch.chapter_index + 1}: {ch.title}
                </h3>
                <div className="flex items-center gap-2 text-xs">
                  <button
                    type="button"
                    onClick={() => onSeekToSeconds?.(ch.start_seconds)}
                    title="Jump player to chapter start"
                    className="rounded-md bg-indigo-500/15 px-2.5 py-0.5 font-mono font-semibold text-indigo-600 hover:bg-indigo-500/25 dark:text-indigo-400"
                  >
                    {ch.start_timestamp} – {ch.end_timestamp}
                  </button>
                  <span className="rounded-md bg-slate-200 px-2 py-0.5 capitalize text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                    {ch.chapter_type}
                  </span>
                </div>
              </div>
              <p className="mt-3 text-sm leading-relaxed text-slate-700 dark:text-slate-300">
                {ch.detailed_explanation}
              </p>

              {ch.important_points.length > 0 && (
                <div className="mt-3">
                  <p className="text-xs font-bold uppercase text-slate-500">
                    Important Points
                  </p>
                  <ul className="mt-1 space-y-1 text-xs text-slate-600 dark:text-slate-400">
                    {ch.important_points.map((pt, i) => (
                      <li key={i}>• {pt}</li>
                    ))}
                  </ul>
                </div>
              )}

              {ch.related_questions.length > 0 && (
                <div className="mt-3 rounded-xl border border-slate-200 bg-white p-3 text-xs dark:border-slate-800 dark:bg-slate-900">
                  <p className="font-bold text-indigo-600 dark:text-indigo-400">
                    Chapter Check-in Question:
                  </p>
                  <p className="mt-1 font-medium text-slate-800 dark:text-slate-200">
                    Q: {ch.related_questions[0].question}
                  </p>
                  <p className="mt-0.5 text-slate-600 dark:text-slate-400">
                    A: {ch.related_questions[0].answer}
                  </p>
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {/* TAB 6: Instructor Teaching Style */}
      {activeTab === "teaching_style" && (
        <div className="space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Reconstructed chronologically with strict attribution between{" "}
              <strong>Instructor&apos;s Original Explanation</strong> and{" "}
              <strong>AI&apos;s Additional Explanation / Simplified Example</strong>.
            </p>
            <select
              value={teachingStyleKey}
              onChange={(e) => setTeachingStyleKey(e.target.value)}
              className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-semibold dark:border-slate-700 dark:bg-slate-950 dark:text-white"
            >
              {Object.entries(availableStyles).map(([key, label]) => (
                <option key={key} value={key}>
                  {label}
                </option>
              ))}
            </select>
          </div>

          {styleViews[teachingStyleKey] && (
            <div className="whitespace-pre-wrap rounded-2xl border border-indigo-200 bg-indigo-50/40 p-5 text-sm leading-relaxed text-slate-800 dark:border-indigo-500/30 dark:bg-indigo-500/10 dark:text-slate-200">
              {styleViews[teachingStyleKey].narrative}
            </div>
          )}

          <div className="space-y-4">
            {teachingTopics.map((topic) => (
              <div
                key={topic.topic_index}
                className="rounded-2xl border border-slate-200 bg-slate-50/70 p-5 dark:border-slate-800 dark:bg-slate-950"
              >
                <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                  <h3 className="flex items-center gap-2 text-base font-bold text-slate-900 dark:text-white">
                    <UserCheck className="h-4 w-4 text-emerald-500" />
                    Topic {topic.topic_index + 1}: {topic.topic_title}
                  </h3>
                  <span className="font-mono text-xs font-semibold text-indigo-500">
                    {topic.start_timestamp} → {topic.end_timestamp}
                  </span>
                </div>

                <div className="grid gap-2.5 text-xs sm:grid-cols-2">
                  <div className="rounded-xl border border-slate-200 bg-white p-3 dark:border-slate-800 dark:bg-slate-900">
                    <span className="font-bold text-slate-500">
                      1. Introduced:
                    </span>{" "}
                    {topic.what_teacher_introduced}
                  </div>
                  <div className="rounded-xl border border-slate-200 bg-white p-3 dark:border-slate-800 dark:bg-slate-900">
                    <span className="font-bold text-slate-500">
                      2. Why Introduced:
                    </span>{" "}
                    {topic.why_teacher_introduced}
                  </div>
                  <div className="rounded-xl border border-slate-200 bg-white p-3 dark:border-slate-800 dark:bg-slate-900">
                    <span className="font-bold text-slate-500">
                      3. Teacher&apos;s Definition:
                    </span>{" "}
                    {topic.teachers_definition}
                  </div>
                  <div className="rounded-xl border border-slate-200 bg-white p-3 dark:border-slate-800 dark:bg-slate-900">
                    <span className="font-bold text-slate-500">
                      5. Teacher&apos;s Examples:
                    </span>{" "}
                    {topic.teachers_examples}
                  </div>
                  <div className="rounded-xl border border-slate-200 bg-white p-3 dark:border-slate-800 dark:bg-slate-900">
                    <span className="font-bold text-slate-500">
                      6. Practical Demo:
                    </span>{" "}
                    {topic.teachers_practical_demo}
                  </div>
                  <div className="rounded-xl border border-slate-200 bg-white p-3 dark:border-slate-800 dark:bg-slate-900">
                    <span className="font-bold text-slate-500">
                      7–8. Teacher Q&amp;A:
                    </span>{" "}
                    {topic.teachers_questions} → {topic.teachers_answers}
                  </div>
                </div>

                <div className="mt-3 space-y-2 text-xs">
                  <div className="rounded-xl border border-emerald-200 bg-emerald-50/60 p-3 dark:border-emerald-500/30 dark:bg-emerald-500/10">
                    <span className="font-bold text-emerald-700 dark:text-emerald-300">
                      4. Instructor&apos;s Original Explanation:
                    </span>{" "}
                    {topic.instructor_original_explanation}
                  </div>
                  <div className="rounded-xl border border-indigo-200 bg-indigo-50/60 p-3 dark:border-indigo-500/30 dark:bg-indigo-500/10">
                    <span className="font-bold text-indigo-700 dark:text-indigo-300">
                      AI&apos;s Additional Explanation:
                    </span>{" "}
                    {topic.ai_additional_explanation}
                  </div>
                  <div className="rounded-xl border border-cyan-200 bg-cyan-50/60 p-3 dark:border-cyan-500/30 dark:bg-cyan-500/10">
                    <span className="font-bold text-cyan-700 dark:text-cyan-300">
                      AI&apos;s Simplified Example:
                    </span>{" "}
                    {topic.ai_simplified_example}
                  </div>
                  <p className="text-[11px] font-medium text-slate-500">
                    9. Connection to Next Topic: {topic.connection_to_next_topic}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* TAB 8: Programming Code Extraction (kept mounted for instant 0ms tab switching) */}
      <div className={activeTab === "code_explorer" ? "block" : "hidden"}>
        <CodeAndVisualsPanel
          videoId={videoId}
          mode="code"
          defaultLanguage={summaryLang}
        />
      </div>

      {/* TAB 9 & 10: Image Gallery & Image Explanations (kept mounted for instant 0ms tab switching) */}
      <div
        className={
          activeTab === "image_gallery" || activeTab === "visual_explorer"
            ? "block"
            : "hidden"
        }
      >
        <CodeAndVisualsPanel
          videoId={videoId}
          mode="visuals"
          defaultLanguage={summaryLang}
        />
      </div>

      {/* TAB 11: AI Video Chat (kept mounted for instant 0ms tab switching & chat history preservation) */}
      <div className={activeTab === "ai_chat" ? "block" : "hidden"}>
        <AIChatPanel
          videoId={videoId}
          defaultLanguage={summaryLang}
          onJumpToTimestamp={(ts) => {
            setHighlightTimestamp(ts);
            setTranscriptSearch(ts);
            const parts = ts.split(":").map(Number);
            if (parts.length === 3 && !parts.some(Number.isNaN)) {
              onSeekToSeconds?.(parts[0] * 3600 + parts[1] * 60 + parts[2]);
            }
            setActiveTab("full_transcript");
          }}
        />
      </div>

      {/* TAB 12: Download Documents & Saved Notes (kept mounted for instant 0ms tab switching) */}
      <div className={activeTab === "download_documents" ? "block" : "hidden"}>
        <DownloadDocumentsPanel
          videoId={videoId}
          defaultLanguage={summaryLang}
        />
      </div>
    </section>
  );
}
