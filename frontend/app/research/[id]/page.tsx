"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import {
  AlertCircle,
  ArrowLeft,
  BookOpen,
  Calendar,
  Clock,
  Database,
  FileText,
  FlaskConical,
  GitBranch,
} from "lucide-react";

import { StatusBadge } from "@/components/common/StatusBadge";
import {
  fetchResearchById,
  fetchResearchDatasets,
  fetchResearchLiterature,
  fetchResearchVisualizations,
  fetchResearchWorkflow,
} from "@/services/api";
import type { ResearchProject, WorkflowDetailResponse } from "@/types";

function formatDateTime(isoDate: string): string {
  const parsed = new Date(isoDate);
  if (Number.isNaN(parsed.getTime())) return isoDate;
  return parsed.toLocaleString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export default function ResearchDetailPage() {
  const params = useParams<{ id: string }>();
  const numericId = Number(params?.id);

  const [project, setProject] = useState<ResearchProject | null>(null);
  const [workflow, setWorkflow] = useState<WorkflowDetailResponse | null>(null);
  const [counts, setCounts] = useState({ papers: 0, datasets: 0, charts: 0 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!Number.isInteger(numericId) || numericId <= 0) {
      setError("Invalid research project ID.");
      setLoading(false);
      return;
    }

    let active = true;
    setLoading(true);
    setError(null);

    Promise.all([
      fetchResearchById(numericId),
      fetchResearchLiterature(numericId),
      fetchResearchDatasets(numericId),
      fetchResearchWorkflow(numericId),
      fetchResearchVisualizations(numericId),
    ])
      .then(([proj, papers, datasets, wf, charts]) => {
        if (!active) return;
        setProject(proj);
        setWorkflow(wf);
        setCounts({
          papers: papers.length,
          datasets: datasets.length,
          charts: charts.length,
        });
      })
      .catch((err) => {
        if (!active) return;
        setError(
          err instanceof Error
            ? err.message
            : "Unable to load research project details."
        );
      })
      .finally(() => {
        if (!active) return;
        setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [numericId]);

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <Link
        href="/projects"
        className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 transition-colors hover:text-blue-700"
      >
        <ArrowLeft className="h-4 w-4" />
        Back to Research Projects
      </Link>

      {loading ? (
        <div className="space-y-4 rounded-2xl border border-slate-200/90 bg-white p-8">
          <div className="h-6 w-32 animate-pulse rounded bg-slate-100" />
          <div className="h-8 w-2/3 animate-pulse rounded bg-slate-100" />
          <div className="h-24 w-full animate-pulse rounded bg-slate-100" />
        </div>
      ) : error || !project ? (
        <div
          role="alert"
          className="flex items-start gap-3 rounded-2xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-800"
        >
          <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-rose-600" />
          <div>
            <p className="font-semibold">Unable to display project</p>
            <p className="mt-1">{error ?? "Research project was not found."}</p>
          </div>
        </div>
      ) : (
        <>
          <article className="space-y-6 rounded-2xl border border-slate-200/90 bg-white p-6 shadow-xs sm:p-8">
            <div className="space-y-3 border-b border-slate-100 pb-6">
              <div className="flex flex-wrap items-center gap-3">
                <span className="font-mono text-xs font-medium text-slate-400">
                  PROJECT #{project.id}
                </span>
                <StatusBadge status={project.status} />
                {workflow?.workflow ? (
                  <span className="rounded-full bg-purple-50 px-2.5 py-0.5 text-xs font-medium text-purple-700 ring-1 ring-inset ring-purple-600/20">
                    Workflow: {workflow.workflow.status}
                  </span>
                ) : null}
              </div>
              <h1 className="text-2xl font-bold tracking-tight text-slate-900">
                {project.title}
              </h1>
              <div className="flex flex-wrap items-center gap-5 text-xs text-slate-500">
                <span className="inline-flex items-center gap-1.5">
                  <Calendar className="h-3.5 w-3.5" />
                  Created: {formatDateTime(project.created_at)}
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <Clock className="h-3.5 w-3.5" />
                  Updated: {formatDateTime(project.updated_at)}
                </span>
              </div>
            </div>

            <section>
              <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                Research Question
              </h2>
              <p className="mt-2 rounded-xl bg-blue-50/60 p-4 text-sm font-medium leading-6 text-slate-900 ring-1 ring-inset ring-blue-100">
                {project.research_question}
              </p>
            </section>

            <section>
              <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                Description &amp; Scope
              </h2>
              <p className="mt-2 whitespace-pre-line text-sm leading-6 text-slate-700">
                {project.description}
              </p>
            </section>
          </article>

          <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
            <Link
              href={`/literature?projectId=${project.id}`}
              className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs transition-colors hover:border-blue-300"
            >
              <BookOpen className="h-5 w-5 text-purple-600" />
              <p className="mt-3 text-sm font-semibold text-slate-900">Literature</p>
              <p className="mt-0.5 text-xs text-slate-500">{counts.papers} paper(s) stored</p>
            </Link>
            <Link
              href={`/datasets?projectId=${project.id}`}
              className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs transition-colors hover:border-blue-300"
            >
              <Database className="h-5 w-5 text-blue-600" />
              <p className="mt-3 text-sm font-semibold text-slate-900">Datasets</p>
              <p className="mt-0.5 text-xs text-slate-500">{counts.datasets} CSV file(s)</p>
            </Link>
            <Link
              href={`/workflow?projectId=${project.id}`}
              className="rounded-xl border border-purple-200 bg-purple-50/40 p-4 shadow-xs transition-colors hover:border-purple-400"
            >
              <GitBranch className="h-5 w-5 text-purple-700" />
              <p className="mt-3 text-sm font-semibold text-slate-900">Agent Workflow</p>
              <p className="mt-0.5 text-xs text-slate-600">
                {workflow?.workflow ? workflow.workflow.quality_status ?? workflow.workflow.status : "Not run yet"}
              </p>
            </Link>
            <Link
              href={`/analysis?projectId=${project.id}`}
              className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs transition-colors hover:border-blue-300"
            >
              <FlaskConical className="h-5 w-5 text-blue-600" />
              <p className="mt-3 text-sm font-semibold text-slate-900">Analysis</p>
              <p className="mt-0.5 text-xs text-slate-500">{counts.charts} Plotly chart(s)</p>
            </Link>
            <Link
              href={`/reports?projectId=${project.id}`}
              className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs transition-colors hover:border-blue-300"
            >
              <FileText className="h-5 w-5 text-emerald-600" />
              <p className="mt-3 text-sm font-semibold text-slate-900">Report</p>
              <p className="mt-0.5 text-xs text-slate-500">
                {workflow?.final_report_content ? "Report ready" : "Pending run"}
              </p>
            </Link>
          </section>
        </>
      )}
    </div>
  );
}
