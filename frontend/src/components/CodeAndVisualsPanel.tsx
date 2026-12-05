"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  Code2,
  Download,
  Globe,
  Image as ImageIcon,
  Loader2,
  Play,
  SlidersHorizontal,
} from "lucide-react";
import { api } from "@/lib/api";
import {
  SUPPORTED_LANGUAGES,
  type CodeAndVisualsData,
  type ImageExtractionOptions,
} from "@/lib/types";

export function CodeAndVisualsPanel({
  videoId,
  mode,
  defaultLanguage,
}: {
  videoId: string;
  mode: "code" | "visuals";
  defaultLanguage: string;
}) {
  const [data, setData] = useState<CodeAndVisualsData | null>(null);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [codeLang, setCodeLang] = useState(defaultLanguage || "en");
  const [imageLang, setImageLang] = useState(defaultLanguage || "en");
  const [sourceSnippet, setSourceSnippet] = useState("");
  const [codeViewMode, setCodeViewMode] = useState<
    Record<string, "original" | "reconstructed" | "corrected" | "diff">
  >({});

  const [imageOptions, setImageOptions] = useState<ImageExtractionOptions>({
    extract_important_images: true,
    extract_all_visual_scenes: false,
    extract_ppt_slides: true,
    extract_diagrams: true,
    extract_programming_screenshots: true,
    extract_charts_graphs: true,
    enable_image_explanation: true,
  });

  const loadData = useCallback(
    async (cLang?: string, iLang?: string) => {
      try {
        const res = await api.getCodeAndVisuals(videoId, {
          code_lang: cLang || codeLang,
          image_lang: iLang || imageLang,
        });
        setData(res);
      } finally {
        setLoading(false);
      }
    },
    [videoId, codeLang, imageLang]
  );

  useEffect(() => {
    loadData();
  }, [loadData]);

  async function handleRunExtraction() {
    setRunning(true);
    try {
      const res = await api.analyzeCodeAndVisuals(videoId, {
        target_language: mode === "code" ? codeLang : imageLang,
        source_code_snippet: sourceSnippet.trim() || undefined,
        image_options: imageOptions,
        force_reprocess: true,
      });
      setData(res);
    } finally {
      setRunning(false);
    }
  }

  if (loading) {
    return (
      <div className="py-10 text-center text-xs text-slate-500">
        <Loader2 className="mx-auto mb-2 h-5 w-5 animate-spin text-indigo-500" />
        Extracting code blocks and visual figures...
      </div>
    );
  }

  if (mode === "code") {
    const blocks = data?.code_blocks || [];
    return (
      <div className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-slate-50 p-4 dark:border-slate-800 dark:bg-slate-950">
          <div className="flex items-center gap-2 text-xs font-medium text-slate-600 dark:text-slate-300">
            <Globe className="h-4 w-4 text-indigo-500" />
            <span>Code Explanation Language (Code stays original):</span>
            <select
              value={codeLang}
              onChange={(e) => {
                const nl = e.target.value;
                setCodeLang(nl);
                loadData(nl, imageLang);
              }}
              className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium dark:border-slate-700 dark:bg-slate-900 dark:text-white"
            >
              {SUPPORTED_LANGUAGES.map((l) => (
                <option key={l.code} value={l.code}>
                  {l.label}
                </option>
              ))}
            </select>
          </div>
          <a
            href={api.getExportDocxUrl(videoId, codeLang)}
            className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-indigo-500"
          >
            <Download className="h-3.5 w-3.5" />
            Export DOCX
          </a>
        </div>

        {/* Optional Source Code Snippet Analyzer */}
        <div className="rounded-2xl border border-slate-200 p-4 dark:border-slate-800">
          <p className="mb-2 text-xs font-bold text-slate-800 dark:text-slate-200">
            Analyze Additional / Uploaded Source Code Alongside Video
          </p>
          <textarea
            rows={4}
            value={sourceSnippet}
            onChange={(e) => setSourceSnippet(e.target.value)}
            placeholder="Paste Python, Java, React, SQL, ML, or GenAI code from the tutorial..."
            className="w-full rounded-xl border border-slate-200 bg-slate-50 p-3 font-mono text-xs text-slate-900 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
          />
          <button
            type="button"
            disabled={running}
            onClick={handleRunExtraction}
            className="mt-2 inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-500 disabled:opacity-60"
          >
            <Play className="h-3.5 w-3.5" />
            {running ? "Extracting & Explaining..." : "Extract & Explain Code"}
          </button>
        </div>

        {blocks.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-slate-300 p-8 text-center text-xs text-slate-500 dark:border-slate-800">
            No programming code detected in this video yet. Paste source code
            above or upload a tutorial video with code frames.
          </div>
        ) : (
          <div className="space-y-5">
            {blocks.map((block) => {
              const view = codeViewMode[block.id] || "original";
              const expl = block.explanation || {};
              const lbl = (expl.line_by_line_explanation as Array<{
                line_number: number;
                code_line: string;
                explanation: string;
              }>) || [];
              const io = (expl.input_output as { input?: string; output?: string }) || {};
              const displayedCode =
                view === "original"
                  ? block.original_code
                  : view === "reconstructed"
                    ? block.ai_reconstructed_code || block.original_code
                    : view === "corrected"
                      ? block.ai_corrected_code || block.original_code
                      : block.code_diff || "No differences.";

              return (
                <div
                  key={block.id}
                  className="space-y-4 rounded-2xl border border-slate-200 bg-slate-50/70 p-5 dark:border-slate-800 dark:bg-slate-950"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <h3 className="flex items-center gap-2 text-base font-bold text-slate-900 dark:text-white">
                        <Code2 className="h-4 w-4 text-indigo-500" />
                        {block.topic_name}
                      </h3>
                      <p className="text-xs text-slate-500">
                        Language: <strong>{block.programming_language}</strong> •
                        Timestamp: <code>{block.video_timestamp}</code> •
                        Source: {block.source_method}
                      </p>
                    </div>
                    {block.is_ocr_uncertain && (
                      <span className="inline-flex items-center gap-1 rounded-full bg-amber-500/15 px-2.5 py-0.5 text-xs font-semibold text-amber-500">
                        <AlertTriangle className="h-3.5 w-3.5" />
                        Uncertain OCR
                      </span>
                    )}
                  </div>

                  {/* Original vs Reconstructed vs Corrected vs Diff Switcher */}
                  <div className="inline-flex flex-wrap gap-1 rounded-xl border border-slate-200 bg-white p-1 text-xs dark:border-slate-800 dark:bg-slate-900">
                    {(
                      [
                        ["original", "Original Instructor Code"],
                        ["reconstructed", "AI Reconstructed"],
                        ["corrected", "AI Corrected"],
                        ["diff", "Diff"],
                      ] as const
                    ).map(([k, label]) => (
                      <button
                        key={k}
                        type="button"
                        onClick={() =>
                          setCodeViewMode((prev) => ({ ...prev, [block.id]: k }))
                        }
                        className={`rounded-lg px-3 py-1 font-semibold ${
                          view === k
                            ? "bg-indigo-600 text-white"
                            : "text-slate-600 dark:text-slate-300"
                        }`}
                      >
                        {label}
                      </button>
                    ))}
                  </div>

                  <pre className="overflow-x-auto rounded-xl bg-slate-900 p-4 font-mono text-xs text-emerald-300">
                    <code>{displayedCode}</code>
                  </pre>

                  {block.screenshot_download_url && (
                    <div>
                      <p className="mb-1 text-xs font-semibold text-slate-500">
                        Original Verification Screenshot ({block.video_timestamp})
                      </p>
                      {/* eslint-disable-next-line @next/next/no-img-element */}
                      <img
                        src={api.getDownloadUrl(block.screenshot_download_url)}
                        alt={block.topic_name}
                        className="max-h-56 rounded-xl border border-slate-200 object-contain dark:border-slate-800"
                      />
                    </div>
                  )}

                  <div className="grid gap-3 text-xs sm:grid-cols-2">
                    <div className="rounded-xl border border-slate-200 bg-white p-3 dark:border-slate-800 dark:bg-slate-900">
                      <span className="font-bold text-emerald-600 dark:text-emerald-400">
                        Instructor&apos;s Explanation:
                      </span>{" "}
                      {String(expl.instructors_explanation || "")}
                    </div>
                    <div className="rounded-xl border border-slate-200 bg-white p-3 dark:border-slate-800 dark:bg-slate-900">
                      <span className="font-bold text-indigo-600 dark:text-indigo-400">
                        Detailed Explanation ({codeLang.toUpperCase()}):
                      </span>{" "}
                      {String(expl.detailed_explanation || "")}
                    </div>
                    <div className="rounded-xl border border-slate-200 bg-white p-3 dark:border-slate-800 dark:bg-slate-900">
                      <span className="font-bold text-slate-500">
                        Functions &amp; Variables:
                      </span>{" "}
                      {String(expl.function_explanation || "")} |{" "}
                      {String(expl.variable_explanation || "")}
                    </div>
                    <div className="rounded-xl border border-slate-200 bg-white p-3 dark:border-slate-800 dark:bg-slate-900">
                      <span className="font-bold text-slate-500">
                        Output &amp; Flow:
                      </span>{" "}
                      {io.output || ""} • {String(expl.execution_flow || "")}
                    </div>
                  </div>

                  {lbl.length > 0 && (
                    <div className="rounded-xl border border-slate-200 bg-white p-3.5 text-xs dark:border-slate-800 dark:bg-slate-900">
                      <p className="mb-2 font-bold text-slate-800 dark:text-slate-200">
                        Line-by-Line Explanation
                      </p>
                      <ul className="space-y-1.5">
                        {lbl.map((line) => (
                          <li key={line.line_number}>
                            <code className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[11px] dark:bg-slate-800">
                              L{line.line_number}: {line.code_line}
                            </code>{" "}
                            — <span className="text-slate-600 dark:text-slate-300">{line.explanation}</span>
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>
    );
  }

  // Visuals & Image Explorer Mode
  const visuals = data?.visuals || [];
  return (
    <div className="space-y-5">
      <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4 dark:border-slate-800 dark:bg-slate-950">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <span className="flex items-center gap-1.5 text-xs font-bold text-slate-800 dark:text-slate-200">
            <SlidersHorizontal className="h-4 w-4 text-indigo-500" />
            Image Processing Options
          </span>
          <div className="flex items-center gap-2 text-xs">
            <Globe className="h-4 w-4 text-indigo-500" />
            <select
              value={imageLang}
              onChange={(e) => {
                const nl = e.target.value;
                setImageLang(nl);
                loadData(codeLang, nl);
              }}
              className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium dark:border-slate-700 dark:bg-slate-900 dark:text-white"
            >
              {SUPPORTED_LANGUAGES.map((l) => (
                <option key={l.code} value={l.code}>
                  {l.label}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="grid gap-2 text-xs sm:grid-cols-3">
          {(
            [
              ["extract_important_images", "Extract Important Images"],
              ["extract_all_visual_scenes", "Extract All Visual Scenes"],
              ["extract_ppt_slides", "Extract PPT Slides"],
              ["extract_diagrams", "Extract Diagrams & Neural Nets"],
              ["extract_programming_screenshots", "Extract Programming Screenshots"],
              ["extract_charts_graphs", "Extract Charts & Graphs"],
              ["enable_image_explanation", "Enable Image Explanation"],
            ] as const
          ).map(([key, label]) => (
            <label key={key} className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={imageOptions[key]}
                onChange={(e) =>
                  setImageOptions((prev) => ({ ...prev, [key]: e.target.checked }))
                }
                className="h-3.5 w-3.5 rounded border-slate-300 text-indigo-600"
              />
              <span>{label}</span>
            </label>
          ))}
        </div>

        <button
          type="button"
          disabled={running}
          onClick={handleRunExtraction}
          className="mt-3 inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-500 disabled:opacity-60"
        >
          <ImageIcon className="h-3.5 w-3.5" />
          {running ? "Processing Visuals..." : "Re-Extract & Explain Visuals"}
        </button>
      </div>

      {visuals.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-300 p-8 text-center text-xs text-slate-500 dark:border-slate-800">
          No unique visual frames extracted yet. Upload an authorized video file
          with video frames to inspect diagrams, slides, and screenshots.
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {visuals.map((vis) => {
            const expl = vis.explanation || {};
            const comps =
              (expl.component_wise_explanation as Array<{
                component: string;
                explanation: string;
              }>) || [];
            return (
              <div
                key={vis.id}
                className="space-y-3 rounded-2xl border border-slate-200 bg-slate-50/70 p-4 dark:border-slate-800 dark:bg-slate-950"
              >
                <div className="flex items-center justify-between text-xs">
                  <span className="font-bold text-indigo-600 dark:text-indigo-400">
                    Figure {vis.figure_number} • {vis.visual_category}
                  </span>
                  <span className="font-mono text-slate-500">
                    {vis.timestamp_formatted}
                  </span>
                </div>
                <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                  {String(expl.image_title || vis.title)}
                </h3>
                {vis.image_download_url && (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img
                    src={api.getDownloadUrl(vis.image_download_url)}
                    alt={vis.title}
                    className="h-48 w-full rounded-xl border border-slate-200 object-cover dark:border-slate-800"
                  />
                )}
                {vis.explanation_enabled && (
                  <div className="space-y-2 text-xs text-slate-700 dark:text-slate-300">
                    <p>{String(expl.detailed_explanation || "")}</p>
                    {comps.length > 0 && (
                      <ul className="space-y-1 rounded-xl bg-white p-2.5 dark:bg-slate-900">
                        {comps.map((c, i) => (
                          <li key={i}>
                            <strong>{c.component}:</strong> {c.explanation}
                          </li>
                        ))}
                      </ul>
                    )}
                    <p className="text-[11px] text-emerald-600 dark:text-emerald-400">
                      <strong>Instructor:</strong>{" "}
                      {String(expl.instructors_explanation || "")}
                    </p>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
