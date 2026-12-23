"use client";

import { useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  Download,
  FileText,
  Loader2,
  Play,
  Printer,
} from "lucide-react";

import { EmptyState } from "@/components/common/EmptyState";
import { ProjectSelector } from "@/components/common/ProjectSelector";
import { MarkdownReport } from "@/components/reports/MarkdownReport";
import {
  fetchResearchProjects,
  fetchResearchWorkflow,
  getReportDownloadUrl,
  runFullExperiment,
} from "@/services/api";
import type { ResearchProject, WorkflowDetailResponse } from "@/types";

function ReportsContent() {
  const searchParams = useSearchParams();
  const initialId = Number(searchParams.get("projectId")) || null;

  const [projects, setProjects] = useState<ResearchProject[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(initialId);
  const [workflow, setWorkflow] = useState<WorkflowDetailResponse | null>(null);
  const [loadingProjects, setLoadingProjects] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchResearchProjects()
      .then((list) => {
        setProjects(list);
        if (!initialId && list.length > 0) setSelectedId(list[0].id);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load projects."))
      .finally(() => setLoadingProjects(false));
  }, [initialId]);

  const loadReport = useCallback(async (projectId: number) => {
    setError(null);
    try {
      const wf = await fetchResearchWorkflow(projectId);
      setWorkflow(wf);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load report.");
    }
  }, []);

  useEffect(() => {
    if (selectedId) {
      void loadReport(selectedId);
    }
  }, [selectedId, loadReport]);

  const handleGenerate = async () => {
    if (!selectedId) return;
    setGenerating(true);
    setError(null);
    try {
      await runFullExperiment(selectedId, {});
      await loadReport(selectedId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Report generation failed.");
    } finally {
      setGenerating(false);
    }
  };

  const reportContent = workflow?.final_report_content;
  const meta = workflow?.report_metadata;

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 print:hidden">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Research Reports
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            View, print, and download the real 14-section report compiled by the Report Agent from verified workflow state.
          </p>
        </div>

        {selectedId ? (
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => void handleGenerate()}
              disabled={generating}
              className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-60"
            >
              {generating ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Generating...
                </>
              ) : (
                <>
                  <Play className="h-4 w-4" />
                  Generate Report
                </>
              )}
            </button>
            {reportContent ? (
              <>
                <a
                  href={getReportDownloadUrl(selectedId)}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
                >
                  <Download className="h-4 w-4" />
                  Download .md
                </a>
                <button
                  type="button"
                  onClick={() => window.print()}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
                >
                  <Printer className="h-4 w-4" />
                  Print
                </button>
              </>
            ) : null}
          </div>
        ) : null}
      </div>

      <div className="print:hidden">
        <ProjectSelector
          projects={projects}
          selectedId={selectedId}
          onSelect={setSelectedId}
          loading={loadingProjects}
        />
      </div>

      {error ? (
        <div role="alert" className="flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800 print:hidden">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
          <span>{error}</span>
        </div>
      ) : null}

      {!reportContent ? (
        <EmptyState
          icon={<FileText className="h-6 w-6" />}
          title="No report generated yet"
          description="Click Generate Report above (or run the AI Agent Workflow) to assemble a preliminary or completed 14-section report from real backend outputs."
        />
      ) : (
        <article className="rounded-2xl border border-slate-200/90 bg-white p-6 shadow-xs print:border-0 print:p-0 print:shadow-none sm:p-10">
          {meta?.report_type === "preliminary_report" ? (
            <div className="mb-6 rounded-xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900">
              <strong>Preliminary Report Notice:</strong>{" "}
              {meta.hypothesis_source === "researcher_authored" &&
              meta.hypothesis_generated_by_ai === false
                ? "Includes confirmed researcher-authored (not AI-generated) H0 and H1 hypotheses. Documented statistical or dataset-scope limitations apply; interpret findings as exploratory."
                : meta.incomplete_sections &&
                  meta.incomplete_sections.length === 1 &&
                  meta.incomplete_sections[0].toLowerCase().includes("hypothesis")
                ? "Literature retrieval, dataset cleaning, and statistical analyses are completed, but researcher-authored H0 and H1 hypotheses remain pending."
                : meta.incomplete_sections && meta.incomplete_sections.length > 0
                ? `Completed sections use real backend data. Pending item(s): ${meta.incomplete_sections.join("; ")}.`
                : "This report is marked preliminary while pending researcher review."}
            </div>
          ) : null}

          <MarkdownReport content={reportContent} />
        </article>
      )}
    </div>
  );
}

export default function ReportsPage() {
  return (
    <Suspense fallback={<div className="p-8 text-sm text-slate-500">Loading reports module...</div>}>
      <ReportsContent />
    </Suspense>
  );
}
