"use client";

import type { ResearchStatus } from "@/types";

interface StatusBadgeProps {
  status: ResearchStatus | string;
}

const STATUS_STYLES: Record<string, string> = {
  active:
    "bg-blue-50 text-blue-700 ring-1 ring-inset ring-blue-600/20",
  completed:
    "bg-emerald-50 text-emerald-700 ring-1 ring-inset ring-emerald-600/20",
  draft:
    "bg-slate-100 text-slate-700 ring-1 ring-inset ring-slate-500/20",
  archived:
    "bg-purple-50 text-purple-700 ring-1 ring-inset ring-purple-600/20",
};

export function StatusBadge({ status }: StatusBadgeProps) {
  const normalized = status.toLowerCase();
  const styles =
    STATUS_STYLES[normalized] ??
    "bg-slate-100 text-slate-700 ring-1 ring-inset ring-slate-500/20";

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium capitalize ${styles}`}
    >
      <span
        className={`h-1.5 w-1.5 rounded-full ${
          normalized === "active"
            ? "bg-blue-600"
            : normalized === "completed"
            ? "bg-emerald-600"
            : normalized === "archived"
            ? "bg-purple-600"
            : "bg-slate-500"
        }`}
      />
      {status}
    </span>
  );
}
