import Link from "next/link";
import { ArrowUpRight, FlaskConical, Plus } from "lucide-react";

import { EmptyState } from "@/components/common/EmptyState";
import { StatusBadge } from "@/components/common/StatusBadge";
import type { ResearchProject } from "@/types";

interface RecentResearchListProps {
  projects: ResearchProject[];
  loading: boolean;
}

function formatDate(isoDate: string): string {
  const parsed = new Date(isoDate);
  if (Number.isNaN(parsed.getTime())) return isoDate;
  return parsed.toLocaleDateString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
  });
}

export function RecentResearchList({
  projects,
  loading,
}: RecentResearchListProps) {
  return (
    <section className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-xs sm:p-6">
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-slate-900">
            Recent Research Projects
          </h2>
          <p className="mt-0.5 text-xs text-slate-500">
            Live records fetched from the FastAPI backend and SQLite database
          </p>
        </div>
        <Link
          href="/research/new"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-blue-600 transition-colors hover:text-blue-700"
        >
          <Plus className="h-4 w-4" />
          Add Project
        </Link>
      </div>

      {loading ? (
        <div className="space-y-3">
          {[1, 2, 3].map((item) => (
            <div
              key={item}
              className="h-20 animate-pulse rounded-xl bg-slate-100"
            />
          ))}
        </div>
      ) : projects.length === 0 ? (
        <EmptyState
          icon={<FlaskConical className="h-6 w-6" />}
          title="No research projects yet"
          description="Create your first research project to verify end-to-end persistence between Next.js, FastAPI, and SQLite."
          action={
            <Link
              href="/research/new"
              className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-blue-700"
            >
              <Plus className="h-4 w-4" />
              Create New Research
            </Link>
          }
        />
      ) : (
        <div className="divide-y divide-slate-100">
          {projects.map((project) => (
            <Link
              key={project.id}
              href={`/research/${project.id}`}
              className="group flex flex-col gap-3 py-4 transition-colors first:pt-1 last:pb-1 sm:flex-row sm:items-start sm:justify-between"
            >
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2.5">
                  <span className="font-mono text-xs text-slate-400">
                    #{project.id}
                  </span>
                  <h3 className="truncate text-sm font-semibold text-slate-900 group-hover:text-blue-700">
                    {project.title}
                  </h3>
                  <StatusBadge status={project.status} />
                </div>
                <p className="mt-1.5 line-clamp-2 text-sm text-slate-600">
                  {project.research_question}
                </p>
              </div>
              <div className="flex shrink-0 items-center gap-3 text-xs text-slate-500 sm:pt-0.5">
                <span>{formatDate(project.created_at)}</span>
                <ArrowUpRight className="h-4 w-4 text-slate-400 transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5 group-hover:text-blue-600" />
              </div>
            </Link>
          ))}
        </div>
      )}
    </section>
  );
}
