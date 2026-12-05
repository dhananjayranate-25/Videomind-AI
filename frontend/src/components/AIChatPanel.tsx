"use client";

import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  Bot,
  Globe,
  Loader2,
  Send,
  Sparkles,
  User,
} from "lucide-react";
import { api, ApiError } from "@/lib/api";
import {
  SUPPORTED_LANGUAGES,
  type ChatMessageItem,
  type ChatMode,
} from "@/lib/types";

const CHAT_MODES: Array<{ key: ChatMode; label: string }> = [
  { key: "ask_anything", label: "Ask Anything" },
  { key: "simple_language", label: "Explain in Simple Language" },
  { key: "detailed", label: "Explain in Detail" },
  { key: "with_examples", label: "Explain with Examples" },
  { key: "interview_questions", label: "Generate Interview Questions" },
  { key: "mcqs", label: "Generate MCQs" },
  { key: "coding_questions", label: "Generate Coding Questions" },
  { key: "revision_notes", label: "Generate Revision Notes" },
  { key: "flashcards", label: "Generate Flashcards" },
  { key: "compare_concepts", label: "Compare Two Concepts" },
];

const QUICK_PROMPTS = [
  "Explain the entire video in simple terms",
  "Show all important concepts and definitions",
  "Give me all important interview questions",
  "Explain the last chapter",
];

export function AIChatPanel({
  videoId,
  defaultLanguage,
  onJumpToTimestamp,
}: {
  videoId: string;
  defaultLanguage: string;
  onJumpToTimestamp?: (timestamp: string) => void;
}) {
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessageItem[]>([]);
  const [question, setQuestion] = useState("");
  const [language, setLanguage] = useState(defaultLanguage || "en");
  const [mode, setMode] = useState<ChatMode>("ask_anything");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .listChatSessions(videoId)
      .then((sessions) => {
        if (sessions.length > 0) {
          setSessionId(sessions[0].id);
          setMessages(sessions[0].messages || []);
        }
      })
      .catch(() => undefined);
  }, [videoId]);

  async function handleAsk(e?: React.FormEvent, overridePrompt?: string) {
    if (e) e.preventDefault();
    const q = (overridePrompt ?? question).trim();
    if (!q || sending) return;
    setError(null);
    setSending(true);
    if (!overridePrompt) setQuestion("");

    try {
      const reply = await api.askVideoChat(videoId, {
        question: q,
        session_id: sessionId,
        language,
        mode,
      });
      setSessionId(reply.session_id);
      const userPlaceholder: ChatMessageItem = {
        id: `u-${Date.now()}`,
        session_id: reply.session_id,
        role: "user",
        mode,
        language,
        content: q,
        video_based_answer: null,
        additional_ai_knowledge: null,
        sources: [],
        not_found_in_video: false,
        created_at: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, userPlaceholder, reply]);
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Failed to get AI response."
      );
    } finally {
      setSending(false);
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-slate-50 p-3.5 text-xs dark:border-slate-800 dark:bg-slate-950">
        <div className="flex flex-wrap items-center gap-2">
          <Sparkles className="h-4 w-4 text-indigo-500" />
          <select
            value={mode}
            onChange={(e) => setMode(e.target.value as ChatMode)}
            className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 font-semibold dark:border-slate-700 dark:bg-slate-900 dark:text-white"
          >
            {CHAT_MODES.map((m) => (
              <option key={m.key} value={m.key}>
                {m.label}
              </option>
            ))}
          </select>
        </div>

        <div className="flex items-center gap-2">
          <Globe className="h-4 w-4 text-indigo-500" />
          <select
            value={language}
            onChange={(e) => setLanguage(e.target.value)}
            className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 font-medium dark:border-slate-700 dark:bg-slate-900 dark:text-white"
          >
            {SUPPORTED_LANGUAGES.map((l) => (
              <option key={l.code} value={l.code}>
                {l.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Quick Prompt Chips */}
      <div className="flex flex-wrap gap-1.5">
        {QUICK_PROMPTS.map((p) => (
          <button
            key={p}
            type="button"
            onClick={() => handleAsk(undefined, p)}
            className="rounded-full border border-slate-200 bg-white px-3 py-1 text-xs font-medium text-slate-600 transition hover:border-indigo-400 hover:text-indigo-600 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300"
          >
            {p}
          </button>
        ))}
      </div>

      {/* Chat History */}
      <div className="max-h-[460px] space-y-3 overflow-y-auto rounded-2xl border border-slate-200 bg-slate-50/60 p-4 dark:border-slate-800 dark:bg-slate-950">
        {messages.length === 0 ? (
          <div className="py-10 text-center text-xs text-slate-500">
            Ask any question about this video — timestamps (e.g., 02:30:00),
            code explanations, diagrams, or study flashcards.
          </div>
        ) : (
          messages.map((msg) => (
            <div
              key={msg.id}
              className={`flex gap-3 ${
                msg.role === "user" ? "justify-end" : "justify-start"
              }`}
            >
              <div
                className={`max-w-[85%] rounded-2xl p-3.5 text-xs leading-relaxed ${
                  msg.role === "user"
                    ? "bg-indigo-600 text-white"
                    : "border border-slate-200 bg-white text-slate-800 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-200"
                }`}
              >
                <div className="mb-1 flex items-center gap-1.5 text-[11px] font-bold opacity-80">
                  {msg.role === "user" ? (
                    <User className="h-3.5 w-3.5" />
                  ) : (
                    <Bot className="h-3.5 w-3.5 text-indigo-400" />
                  )}
                  <span>{msg.role === "user" ? "You" : "VideoMind AI"}</span>
                  {msg.not_found_in_video && (
                    <span className="inline-flex items-center gap-1 rounded bg-amber-500/20 px-1.5 py-0.5 text-amber-500">
                      <AlertTriangle className="h-3 w-3" />
                      Not Found in Video
                    </span>
                  )}
                </div>

                {msg.role === "assistant" && msg.video_based_answer ? (
                  <div className="space-y-2">
                    <div className="whitespace-pre-wrap">
                      <span className="font-bold text-emerald-600 dark:text-emerald-400">
                        From Video:{" "}
                      </span>
                      {msg.video_based_answer}
                    </div>
                    {msg.additional_ai_knowledge && (
                      <div className="whitespace-pre-wrap rounded-xl bg-slate-50 p-2.5 text-[11px] text-slate-600 dark:bg-slate-950 dark:text-slate-400">
                        {msg.additional_ai_knowledge}
                      </div>
                    )}
                    {msg.sources.length > 0 && (
                      <div className="flex flex-wrap gap-1.5 pt-1">
                        {msg.sources.map((src, i) => (
                          <button
                            key={i}
                            type="button"
                            onClick={() =>
                              onJumpToTimestamp?.(src.timestamp_label)
                            }
                            className="rounded-md bg-indigo-500/15 px-2 py-0.5 font-mono text-[10px] font-semibold text-indigo-600 hover:bg-indigo-500/25 dark:text-indigo-400"
                          >
                            [{src.timestamp_label}] {src.chunk_type}
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                ) : (
                  <p className="whitespace-pre-wrap">{msg.content}</p>
                )}
              </div>
            </div>
          ))
        )}
      </div>

      {error && <p className="text-xs text-rose-500">{error}</p>}

      <form onSubmit={handleAsk} className="flex gap-2">
        <input
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask about any timestamp, code block, diagram, or concept..."
          className="flex-1 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-white"
        />
        <button
          type="submit"
          disabled={sending || !question.trim()}
          className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-500 disabled:opacity-60"
        >
          {sending ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <Send className="h-4 w-4" />
          )}
          Ask
        </button>
      </form>
    </div>
  );
}
