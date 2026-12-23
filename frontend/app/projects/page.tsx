"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  BookOpen,
  Database,
  FileText,
  FlaskConical,
  FolderKanban,
  GitBranch,
  Plus,
  Search,
} from "lucide-react";

import { EmptyState } from "@/components/common/EmptyState";
import { StatusBadge } from "@/components/common/StatusBadge";
import { fetchResearchProjects } from "@/services/api";
import type { ResearchProject } from "@/types";

export default function ProjectsPage() {
  const [projects, setProjects] = useState<ResearchProject[]>([]);
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchResearchProjects()
      .then(setProjects)
      .catch((err) =>
        setError(err instanceof Error ? err.message : "Failed to load projects.")
      )
      .finally(() => setLoading(false));
  }, []);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return projects;
    return projects.filter(
      (p) =>
        p.title.toLowerCase().includes(q) ||
        p.research_question.toLowerCase().includes(q) ||
        p.description.toLowerCase().includes(q)
    );
  }, [projects, query]);

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Research Projects
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Create, browse, and launch literature, dataset, workflow, analysis, and report modules for each project.
          </p>
        </div>
        <Link
          href="/research/new"
          className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white shadow-xs hover:bg-blue-700"
        >
          <Plus className="h-4 w-4" />
          New Research Project
        </Link>
      </div>

      <div className="relative">
        <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search projects by title, question, or description..."
          className="w-full rounded-xl border border-slate-200 bg-white py-2.5 pl-10 pr-4 text-sm text-slate-900 shadow-xs placeholder:text-slate-400 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
        />
      </div>

      {error ? (
        <div role="alert" className="flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
          <span>{error}</span>
        </div>
      ) : null}

      {loading ? (
        <div className="grid gap-4 md:grid-cols-2">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="h-44 animate-pulse rounded-2xl bg-slate-200/70" />
          ))}
        </div>
      ) : filtered.length === 0 ? (
        <EmptyState
          icon={<FolderKanban className="h-6 w-6" />}
          title={projects.length === 0 ? "No research projects yet" : "No matching projects"}
          description={
            projects.length === 0
              ? "Create your first research project to start retrieving papers, uploading CSV datasets, and running the 7-agent workflow."
              : "Adjust your search query to view matching projects."
          }
          action={
            projects.length === 0 ? (
              <Link
                href="/research/new"
                className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
              >
                <Plus className="h-4 w-4" />
                Create Research Project
              </Link>
            ) : undefined
          }
        />
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {filtered.map((project) => (
            <article
              key={project.id}
              className="flex flex-col justify-between rounded-2xl border border-slate-200/90 bg-white p-5 shadow-xs transition-shadow hover:shadow-sm"
            >
              <div>
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-xs text-slate-400">
                    #{project.id}
                  </span>
                  <StatusBadge status={project.status} />
                </div>
                <Link
                  href={`/research/${project.id}`}
                  className="mt-2 block text-base font-semibold text-slate-900 hover:text-blue-700"
                >
                  {project.title}
                </Link>
                <p className="mt-1.5 line-clamp-2 text-sm text-slate-600">
                  {project.research_question}
                </p>
              </div>

              <div className="mt-5 flex flex-wrap gap-2 border-t border-slate-100 pt-4">
                <Link
                  href={`/literature?projectId=${project.id}`}
                  className="inline-flex items-center gap-1 rounded-lg bg-slate-100 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-blue-50 hover:text-blue-700"
                >
                  <BookOpen className="h-3.5 w-3.5" />
                  Literature
                </Link>
                <Link
                  href={`/datasets?projectId=${project.id}`}
                  className="inline-flex items-center gap-1 rounded-lg bg-slate-100 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-blue-50 hover:text-blue-700"
                >
                  <Database className="h-3.5 w-3.5" />
                  Datasets
                </Link>
                <Link
                  href={`/workflow?projectId=${project.id}`}
                  className="inline-flex items-center gap-1 rounded-lg bg-purple-50 px-2.5 py-1.5 text-xs font-medium text-purple-700 hover:bg-purple-100"
                >
                  <GitBranch className="h-3.5 w-3.5" />
                  Workflow
                </Link>
                <Link
                  href={`/analysis?projectId=${project.id}`}
                  className="inline-flex items-center gap-1 rounded-lg bg-slate-100 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-blue-50 hover:text-blue-700"
                >
                  <FlaskConical className="h-3.5 w-3.5" />
                  Analysis
                </Link>
                <Link
                  href={`/reports?projectId=${project.id}`}
                  className="inline-flex items-center gap-1 rounded-lg bg-slate-100 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-blue-50 hover:text-blue-700"
                >
                  <FileText className="h-3.5 w-3.5" />
                  Report
                </Link>
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
