"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  AlertCircle,
  BookOpen,
  CheckCircle2,
  Database,
  FileText,
  FlaskConical,
  FolderKanban,
  GitBranch,
  RefreshCw,
} from "lucide-react";

import { StatusBadge } from "@/components/common/StatusBadge";
import { RecentResearchList } from "@/components/dashboard/RecentResearchList";
import { StatCard } from "@/components/dashboard/StatCard";
import { WelcomeBanner } from "@/components/dashboard/WelcomeBanner";
import {
  API_BASE_URL,
  fetchDashboardSummary,
  fetchResearchProjects,
} from "@/services/api";
import type { DashboardSummary, ResearchProject } from "@/types";

export default function DashboardPage() {
  const [projects, setProjects] = useState<ResearchProject[]>([]);
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [projData, sumData] = await Promise.all([
        fetchResearchProjects(),
        fetchDashboardSummary(),
      ]);
      setProjects(projData);
      setSummary(sumData);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : `Failed to fetch dashboard data from ${API_BASE_URL}.`
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const counts = summary?.counts;

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <WelcomeBanner />

      {error ? (
        <div
          role="alert"
          className="flex flex-col gap-3 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3.5 text-sm text-rose-800 sm:flex-row sm:items-center sm:justify-between"
        >
          <div className="flex items-start gap-2.5">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
            <div>
              <p className="font-semibold">Backend connection issue</p>
              <p className="mt-0.5 text-rose-700">{error}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => void loadAll()}
            className="inline-flex shrink-0 items-center justify-center gap-1.5 rounded-lg bg-white px-3 py-1.5 text-xs font-semibold text-rose-700 shadow-xs ring-1 ring-inset ring-rose-200 transition-colors hover:bg-rose-100"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Retry
          </button>
        </div>
      ) : null}

      <section
        aria-label="Platform summary metrics"
        className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3"
      >
        <StatCard
          label="Total Research Projects"
          value={loading ? "—" : counts?.total_projects ?? projects.length}
          helperText={`${counts?.active_projects ?? 0} active`}
          icon={<FolderKanban className="h-5 w-5" />}
          accent="blue"
        />
        <StatCard
          label="Completed Projects"
          value={loading ? "—" : counts?.completed_projects ?? 0}
          helperText={`${counts?.completed_workflows ?? 0} of ${counts?.total_workflows ?? 0} workflows finished`}
          icon={<CheckCircle2 className="h-5 w-5" />}
          accent="emerald"
        />
        <StatCard
          label="Literature Papers"
          value={loading ? "—" : counts?.total_literature_papers ?? 0}
          helperText="Retrieved from OpenAlex, Crossref, S2"
          icon={<BookOpen className="h-5 w-5" />}
          accent="purple"
        />
        <StatCard
          label="Datasets Uploaded"
          value={loading ? "—" : counts?.total_datasets ?? 0}
          helperText="Validated CSV files in uploads/"
          icon={<Database className="h-5 w-5" />}
          accent="blue"
        />
        <StatCard
          label="Experiments Performed"
          value={loading ? "—" : counts?.total_experiments ?? 0}
          helperText="Saved stats & pipeline results"
          icon={<FlaskConical className="h-5 w-5" />}
          accent="purple"
        />
        <StatCard
          label="Reports Generated"
          value={loading ? "—" : counts?.total_reports ?? 0}
          helperText="Structured 14-section reports"
          icon={<FileText className="h-5 w-5" />}
          accent="emerald"
        />
      </section>

      <div className="grid gap-6 xl:grid-cols-3">
        <div className="xl:col-span-2">
          <RecentResearchList projects={projects} loading={loading} />
        </div>

        <section className="space-y-6">
          <div className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-xs">
            <div className="flex items-center justify-between">
              <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
                <GitBranch className="h-4 w-4 text-purple-600" />
                LLM &amp; Workflow Mode
              </h2>
              <span
                className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                  summary?.llm_provider_status.configured
                    ? "bg-emerald-50 text-emerald-700"
                    : "bg-amber-50 text-amber-700"
                }`}
              >
                {loading
                  ? "Checking"
                  : summary?.llm_provider_status.configured
                  ? "LLM Ready"
                  : "Offline Fallback"}
              </span>
            </div>
            <p className="mt-2 text-xs leading-5 text-slate-600">
              {summary?.llm_provider_status.configured
                ? `Active provider priority: ${summary.llm_provider_status.active_provider_order.join(", ")}.`
                : "No LLM API key detected on the backend. Multi-agent workflows run honestly in offline fallback mode."}
            </p>
            <div className="mt-4 flex flex-wrap gap-2">
              <Link
                href="/workflow"
                className="rounded-lg bg-purple-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-purple-700"
              >
                Open Workflow Graph
              </Link>
              <Link
                href="/settings"
                className="rounded-lg bg-slate-100 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-200"
              >
                View Status
              </Link>
            </div>
          </div>

          <div className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-xs">
            <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
              <Activity className="h-4 w-4 text-blue-600" />
              Recent Agent Executions
            </h2>
            {loading ? (
              <div className="mt-4 space-y-2.5">
                {[1, 2, 3].map((i) => (
                  <div key={i} className="h-12 animate-pulse rounded-lg bg-slate-100" />
                ))}
              </div>
            ) : !summary || summary.recent_agent_executions.length === 0 ? (
              <p className="mt-3 text-xs text-slate-500">
                No agent executions recorded yet. Run the workflow on a research project to inspect live activity.
              </p>
            ) : (
              <div className="mt-3 divide-y divide-slate-100">
                {summary.recent_agent_executions.slice(0, 6).map((ex) => (
                  <Link
                    key={ex.id}
                    href={`/workflow?projectId=${ex.research_id}`}
                    className="block py-2.5 text-xs transition-colors hover:bg-slate-50"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold capitalize text-slate-800">
                        {ex.agent_name.replaceAll("_", " ")}
                      </span>
                      <StatusBadge status={ex.status} />
                    </div>
                    <p className="mt-1 truncate text-slate-500">
                      {ex.research_title} · {ex.execution_time.toFixed(2)}s
                    </p>
                  </Link>
                ))}
              </div>
            )}
          </div>
        </section>
      </div>
    </div>
  );
}
