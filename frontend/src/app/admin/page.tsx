"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Cpu,
  RefreshCw,
  Save,
  ShieldCheck,
} from "lucide-react";
import { useApp } from "@/context/AppContext";
import { api } from "@/lib/api";
import type { AdminAPIUsageResponse, APIProviderUsage } from "@/lib/types";

export default function AdminPage() {
  const { user, loadingAuth } = useApp();
  const [usage, setUsage] = useState<AdminAPIUsageResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [editingLimits, setEditingLimits] = useState<
    Record<string, { req: number; tok: number }>
  >({});
  const [savingProvider, setSavingProvider] = useState<string | null>(null);
  const [routingMode, setRoutingMode] = useState("gemini_first");
  const [geminiModel, setGeminiModel] = useState("gemini-3.1-flash-lite");
  const [openaiModel, setOpenaiModel] = useState("gpt-4o-mini");
  const [savingRouting, setSavingRouting] = useState(false);
  const [routingSavedMsg, setRoutingSavedMsg] = useState<string | null>(null);
  const [testingApis, setTestingApis] = useState(false);
  const [apiTestResult, setApiTestResult] = useState<{
    gemini: { configured: boolean; working: boolean; model: string; latency_ms: number | null; detail: string };
    openai: { configured: boolean; working: boolean; model: string; latency_ms: number | null; detail: string };
  } | null>(null);

  const loadUsage = useCallback(async () => {
    if (!user) return;
    try {
      const [data, routing] = await Promise.all([
        api.getAdminApiUsage(),
        api.getAdminAIRouting().catch(() => null),
      ]);
      setUsage(data);
      if (routing) {
        setRoutingMode(routing.primary_provider);
        setGeminiModel(routing.gemini_model);
        setOpenaiModel(routing.openai_model);
      }
      const map: Record<string, { req: number; tok: number }> = {};
      for (const p of data.providers) {
        map[p.provider] = {
          req: p.requests_limit_daily,
          tok: p.tokens_limit_daily,
        };
      }
      setEditingLimits(map);
    } finally {
      setLoading(false);
    }
  }, [user]);

  useEffect(() => {
    if (!loadingAuth && user) {
      loadUsage();
    } else if (!loadingAuth) {
      setLoading(false);
    }
  }, [loadingAuth, user, loadUsage]);

  async function handleSaveRouting() {
    setSavingRouting(true);
    setRoutingSavedMsg(null);
    try {
      await api.updateAdminAIRouting({
        primary_provider: routingMode,
        gemini_model: geminiModel,
        openai_model: openaiModel,
      });
      setRoutingSavedMsg("AI model & auto-failover preference saved!");
      setTimeout(() => setRoutingSavedMsg(null), 3000);
    } finally {
      setSavingRouting(false);
    }
  }

  async function handleTestAPIs() {
    setTestingApis(true);
    try {
      const res = await api.testAdminAPIs();
      setApiTestResult(res);
    } finally {
      setTestingApis(false);
    }
  }

  async function handleSaveLimit(provider: string) {
    const vals = editingLimits[provider];
    if (!vals) return;
    setSavingProvider(provider);
    try {
      await api.updateAdminApiLimits({
        provider,
        requests_limit_daily: vals.req,
        tokens_limit_daily: vals.tok,
      });
      await loadUsage();
    } finally {
      setSavingProvider(null);
    }
  }

  if (!loadingAuth && !user) {
    return (
      <div className="rounded-3xl border border-slate-200 bg-white p-10 text-center dark:border-slate-800 dark:bg-slate-900">
        <h1 className="text-xl font-bold">Sign in to view Admin API Usage</h1>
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
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-bold text-slate-900 dark:text-white">
            <ShieldCheck className="h-6 w-6 text-indigo-500" />
            Admin — API Usage &amp; Remaining Quota
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Track exact requests, tokens used, and remaining daily quota for
            Gemini, OpenAI, YouTube, and Translation APIs.
          </p>
        </div>
        <button
          type="button"
          onClick={loadUsage}
          className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-200"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh Usage
        </button>
      </div>

      {usage?.note && (
        <div className="rounded-2xl border border-indigo-200 bg-indigo-50/60 px-4 py-3 text-xs text-indigo-800 dark:border-indigo-500/30 dark:bg-indigo-500/10 dark:text-indigo-200">
          {usage.note}
        </div>
      )}

      {loading ? (
        <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500 dark:border-slate-800 dark:bg-slate-900">
          Loading API usage statistics...
        </div>
      ) : (
        <>
          {/* AI Model Switcher & Auto-Failover */}
          <div className="rounded-3xl border border-indigo-200 bg-white p-6 shadow-sm dark:border-indigo-500/30 dark:bg-slate-900/80">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-bold text-slate-900 dark:text-white">
                  AI Model Switcher &amp; Auto-Failover (Gemini ↔ OpenAI)
                </h2>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Choose which AI model runs first. In auto-failover mode, if Gemini fails or times out, it automatically shifts to OpenAI (and vice versa).
                </p>
              </div>
              {routingSavedMsg && (
                <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 px-3 py-1 text-xs font-semibold text-emerald-500">
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  {routingSavedMsg}
                </span>
              )}
            </div>
            <div className="mt-4 grid gap-3 sm:grid-cols-4">
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-600 dark:text-slate-300">
                  Provider Priority
                </label>
                <select
                  value={routingMode}
                  onChange={(e) => setRoutingMode(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-semibold dark:border-slate-700 dark:bg-slate-950 dark:text-white"
                >
                  <option value="gemini_first">Gemini First → Auto-shift OpenAI</option>
                  <option value="openai_first">OpenAI First → Auto-shift Gemini</option>
                  <option value="gemini_only">Gemini Only</option>
                  <option value="openai_only">OpenAI Only</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-600 dark:text-slate-300">
                  Gemini Model
                </label>
                <select
                  value={geminiModel}
                  onChange={(e) => setGeminiModel(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-semibold dark:border-slate-700 dark:bg-slate-950 dark:text-white"
                >
                  <option value="gemini-3.1-flash-lite">gemini-3.1-flash-lite (Fast)</option>
                  <option value="gemini-flash-lite-latest">gemini-flash-lite-latest</option>
                  <option value="gemini-flash-latest">gemini-flash-latest</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-600 dark:text-slate-300">
                  OpenAI Model
                </label>
                <select
                  value={openaiModel}
                  onChange={(e) => setOpenaiModel(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-semibold dark:border-slate-700 dark:bg-slate-950 dark:text-white"
                >
                  <option value="gpt-4o-mini">gpt-4o-mini (Fast)</option>
                  <option value="gpt-4.1-mini">gpt-4.1-mini</option>
                  <option value="gpt-4o">gpt-4o</option>
                </select>
              </div>
              <div className="flex items-end gap-2">
                <button
                  type="button"
                  disabled={savingRouting}
                  onClick={handleSaveRouting}
                  className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-xl bg-indigo-600 px-3 py-2 text-xs font-semibold text-white hover:bg-indigo-500 disabled:opacity-60"
                >
                  <Save className="h-3.5 w-3.5" />
                  {savingRouting ? "Saving..." : "Save"}
                </button>
                <button
                  type="button"
                  disabled={testingApis}
                  onClick={handleTestAPIs}
                  className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-xl border border-cyan-500/40 bg-cyan-500/10 px-3 py-2 text-xs font-semibold text-cyan-600 hover:bg-cyan-500/20 disabled:opacity-60 dark:text-cyan-300"
                >
                  <Activity className="h-3.5 w-3.5" />
                  {testingApis ? "Testing..." : "Test Both APIs"}
                </button>
              </div>
            </div>

            {apiTestResult && (
              <div className="mt-4 grid gap-3 sm:grid-cols-2">
                {(["gemini", "openai"] as const).map((prov) => {
                  const info = apiTestResult[prov];
                  return (
                    <div
                      key={prov}
                      className={`rounded-2xl border p-3.5 text-xs ${
                        info.working
                          ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300"
                          : "border-rose-500/30 bg-rose-500/10 text-rose-700 dark:text-rose-300"
                      }`}
                    >
                      <div className="flex items-center justify-between font-bold uppercase">
                        <span>
                          {prov} ({info.model})
                        </span>
                        <span>
                          {info.working
                            ? `WORKING ✓ (${info.latency_ms}ms)`
                            : "NOT WORKING ✕"}
                        </span>
                      </div>
                      <p className="mt-1 break-all opacity-90">{info.detail}</p>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          {/* Provider Quota Cards */}
          <div className="grid gap-5 md:grid-cols-2">
            {(usage?.providers || []).map((p: APIProviderUsage) => {
              const reqPct =
                p.requests_limit_daily > 0
                  ? Math.min(
                      100,
                      (p.requests_used_today / p.requests_limit_daily) * 100
                    )
                  : 0;
              const tokPct =
                p.tokens_limit_daily > 0
                  ? Math.min(
                      100,
                      (p.tokens_used_today / p.tokens_limit_daily) * 100
                    )
                  : 0;
              const lim = editingLimits[p.provider] || {
                req: p.requests_limit_daily,
                tok: p.tokens_limit_daily,
              };

              return (
                <div
                  key={p.provider}
                  className="space-y-4 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900/80"
                >
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2.5">
                      <Cpu className="h-5 w-5 text-indigo-500" />
                      <h2 className="text-lg font-bold uppercase text-slate-900 dark:text-white">
                        {p.provider}
                      </h2>
                    </div>
                    {p.configured ? (
                      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-xs font-semibold text-emerald-500">
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        Configured
                      </span>
                    ) : (
                      <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-500 dark:bg-slate-800 dark:text-slate-400">
                        Not Configured
                      </span>
                    )}
                  </div>

                  {/* Requests Bar */}
                  <div className="space-y-1 text-xs">
                    <div className="flex justify-between">
                      <span className="text-slate-500 dark:text-slate-400">
                        Requests Today:{" "}
                        <strong className="text-slate-900 dark:text-white">
                          {p.requests_used_today.toLocaleString()}
                        </strong>{" "}
                        / {p.requests_limit_daily.toLocaleString()}
                      </span>
                      <span className="font-semibold text-emerald-500">
                        Remaining: {p.requests_remaining_today.toLocaleString()}
                      </span>
                    </div>
                    <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
                      <div
                        className="h-full rounded-full bg-gradient-to-r from-indigo-500 to-cyan-400"
                        style={{ width: `${reqPct}%` }}
                      />
                    </div>
                  </div>

                  {/* Tokens Bar (for Gemini / OpenAI) */}
                  {p.tokens_limit_daily > 0 && (
                    <div className="space-y-1 text-xs">
                      <div className="flex justify-between">
                        <span className="text-slate-500 dark:text-slate-400">
                          Tokens Today:{" "}
                          <strong className="text-slate-900 dark:text-white">
                            {p.tokens_used_today.toLocaleString()}
                          </strong>{" "}
                          / {p.tokens_limit_daily.toLocaleString()}
                        </span>
                        <span className="font-semibold text-cyan-500">
                          Remaining:{" "}
                          {(p.tokens_remaining_today ?? 0).toLocaleString()}
                        </span>
                      </div>
                      <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
                        <div
                          className="h-full rounded-full bg-gradient-to-r from-emerald-500 to-cyan-400"
                          style={{ width: `${tokPct}%` }}
                        />
                      </div>
                      <p className="text-[11px] text-slate-400">
                        Input: {p.input_tokens_today.toLocaleString()} • Output:{" "}
                        {p.output_tokens_today.toLocaleString()}
                      </p>
                    </div>
                  )}

                  <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3 text-xs text-slate-500 dark:border-slate-800">
                    <span>
                      All-Time: {p.total_requests_all_time.toLocaleString()} reqs •{" "}
                      {p.total_tokens_all_time.toLocaleString()} tokens
                    </span>
                    {p.errors_today > 0 && (
                      <span className="inline-flex items-center gap-1 font-semibold text-rose-500">
                        <AlertTriangle className="h-3.5 w-3.5" />
                        {p.errors_today} errors today
                      </span>
                    )}
                  </div>

                  {/* Adjustable Daily Quota Limits */}
                  <div className="flex flex-wrap items-end gap-2 rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs dark:border-slate-800 dark:bg-slate-950">
                    <div className="flex-1">
                      <label className="mb-1 block text-[11px] text-slate-500">
                        Daily Req Limit
                      </label>
                      <input
                        type="number"
                        min={1}
                        value={lim.req}
                        onChange={(e) =>
                          setEditingLimits((prev) => ({
                            ...prev,
                            [p.provider]: { ...lim, req: Number(e.target.value) },
                          }))
                        }
                        className="w-full rounded-lg border border-slate-200 bg-white px-2.5 py-1 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
                      />
                    </div>
                    <div className="flex-1">
                      <label className="mb-1 block text-[11px] text-slate-500">
                        Daily Token Limit
                      </label>
                      <input
                        type="number"
                        min={0}
                        value={lim.tok}
                        onChange={(e) =>
                          setEditingLimits((prev) => ({
                            ...prev,
                            [p.provider]: { ...lim, tok: Number(e.target.value) },
                          }))
                        }
                        className="w-full rounded-lg border border-slate-200 bg-white px-2.5 py-1 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
                      />
                    </div>
                    <button
                      type="button"
                      disabled={savingProvider === p.provider}
                      onClick={() => handleSaveLimit(p.provider)}
                      className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-3 py-1.5 font-semibold text-white hover:bg-indigo-500 disabled:opacity-60"
                    >
                      <Save className="h-3.5 w-3.5" />
                      {savingProvider === p.provider ? "Saving..." : "Update"}
                    </button>
                  </div>
                </div>
              );
            })}
          </div>

          {/* Recent API Call Logs */}
          <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900/80">
            <h2 className="mb-4 flex items-center gap-2 text-base font-bold text-slate-900 dark:text-white">
              <Activity className="h-4 w-4 text-indigo-500" />
              Recent API Call Logs ({usage?.recent_logs.length ?? 0})
            </h2>
            {!usage?.recent_logs.length ? (
              <p className="text-xs text-slate-500">
                No external API calls recorded yet. Analyze a video or ask AI
                Chat to see live usage here.
              </p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-200 text-slate-500 dark:border-slate-800">
                    <tr>
                      <th className="py-2 pr-4">Provider</th>
                      <th className="py-2 pr-4">Model</th>
                      <th className="py-2 pr-4">Operation</th>
                      <th className="py-2 pr-4">Tokens</th>
                      <th className="py-2 pr-4">Status</th>
                      <th className="py-2">Time</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                    {usage.recent_logs.map((log) => (
                      <tr key={log.id}>
                        <td className="py-2 pr-4 font-semibold uppercase">
                          {log.provider}
                        </td>
                        <td className="py-2 pr-4 font-mono">{log.model_name}</td>
                        <td className="py-2 pr-4">{log.operation}</td>
                        <td className="py-2 pr-4">
                          {log.total_tokens.toLocaleString()}
                        </td>
                        <td className="py-2 pr-4">
                          <span
                            className={`rounded-full px-2 py-0.5 font-semibold ${
                              log.status === "success"
                                ? "bg-emerald-500/15 text-emerald-500"
                                : "bg-rose-500/15 text-rose-500"
                            }`}
                          >
                            {log.status}
                          </span>
                        </td>
                        <td className="py-2 text-slate-400">
                          {new Date(log.created_at).toLocaleTimeString()}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
