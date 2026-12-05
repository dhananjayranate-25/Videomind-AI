"use client";

import React from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Loader2,
  UploadCloud,
  XCircle,
} from "lucide-react";

const STATUS_MAP: Record<
  string,
  { label: string; classes: string; icon: React.ComponentType<{ className?: string }> }
> = {
  completed: {
    label: "Completed",
    classes:
      "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-500/15 dark:text-emerald-300 dark:border-emerald-500/30",
    icon: CheckCircle2,
  },
  running: {
    label: "Processing",
    classes:
      "bg-indigo-50 text-indigo-700 border-indigo-200 dark:bg-indigo-500/15 dark:text-indigo-300 dark:border-indigo-500/30",
    icon: Loader2,
  },
  processing: {
    label: "Processing",
    classes:
      "bg-indigo-50 text-indigo-700 border-indigo-200 dark:bg-indigo-500/15 dark:text-indigo-300 dark:border-indigo-500/30",
    icon: Loader2,
  },
  queued: {
    label: "Queued",
    classes:
      "bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-500/15 dark:text-amber-300 dark:border-amber-500/30",
    icon: Clock,
  },
  paused_requires_upload: {
    label: "Authorized Upload Required",
    classes:
      "bg-orange-50 text-orange-700 border-orange-200 dark:bg-orange-500/15 dark:text-orange-300 dark:border-orange-500/30",
    icon: UploadCloud,
  },
  awaiting_upload: {
    label: "Authorized Upload Required",
    classes:
      "bg-orange-50 text-orange-700 border-orange-200 dark:bg-orange-500/15 dark:text-orange-300 dark:border-orange-500/30",
    icon: UploadCloud,
  },
  failed: {
    label: "Failed",
    classes:
      "bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-500/15 dark:text-rose-300 dark:border-rose-500/30",
    icon: XCircle,
  },
};

export function StatusBadge({ status }: { status: string }) {
  const cfg = STATUS_MAP[status] || {
    label: status,
    classes:
      "bg-slate-100 text-slate-700 border-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700",
    icon: AlertTriangle,
  };
  const Icon = cfg.icon;
  const spinning = status === "running" || status === "processing";

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${cfg.classes}`}
    >
      <Icon className={`h-3.5 w-3.5 ${spinning ? "animate-spin" : ""}`} />
      {cfg.label}
    </span>
  );
}
