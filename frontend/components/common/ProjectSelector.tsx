"use client";

import Link from "next/link";
import { FolderKanban, Plus } from "lucide-react";

import type { ResearchProject } from "@/types";

interface ProjectSelectorProps {
  projects: ResearchProject[];
  selectedId: number | null;
  onSelect: (id: number) => void;
  loading?: boolean;
}

export function ProjectSelector({
  projects,
  selectedId,
  onSelect,
  loading = false,
}: ProjectSelectorProps) {
  if (loading) {
    return (
      <div className="h-12 w-full animate-pulse rounded-xl bg-slate-200/70" />
    );
  }

  if (projects.length === 0) {
    return (
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-dashed border-slate-300 bg-white px-4 py-3 text-sm text-slate-600">
        <span className="flex items-center gap-2">
          <FolderKanban className="h-4 w-4 text-slate-400" />
          No research projects found yet. Create one to begin.
        </span>
        <Link
          href="/research/new"
          className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-700"
        >
          <Plus className="h-3.5 w-3.5" />
          Create Research Project
        </Link>
      </div>
    );
  }

  return (
    <div className="flex flex-wrap items-center gap-3 rounded-xl border border-slate-200/90 bg-white px-4 py-3 shadow-xs">
      <label
        htmlFor="active-project-selector"
        className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-500"
      >
        <FolderKanban className="h-4 w-4 text-blue-600" />
        Active Project
      </label>
      <select
        id="active-project-selector"
        value={selectedId ?? ""}
        onChange={(e) => onSelect(Number(e.target.value))}
        className="min-w-[240px] flex-1 rounded-lg border border-slate-300 bg-slate-50 px-3 py-1.5 text-sm font-medium text-slate-900 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
      >
        {projects.map((p) => (
          <option key={p.id} value={p.id}>
            #{p.id} — {p.title}
          </option>
        ))}
      </select>
      {selectedId ? (
        <Link
          href={`/research/${selectedId}`}
          className="text-xs font-semibold text-blue-600 hover:text-blue-700"
        >
          Open Workspace →
        </Link>
      ) : null}
    </div>
  );
}
