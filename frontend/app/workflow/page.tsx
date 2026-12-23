"use client";

import Link from "next/link";
import dynamic from "next/dynamic";
import { useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  AlertCircle,
  Loader2,
  Play,
  Radio,
  RefreshCw,
  UserCheck,
} from "lucide-react";

import { ProjectSelector } from "@/components/common/ProjectSelector";
import { StatusBadge } from "@/components/common/StatusBadge";
import {
  fetchResearchAgentLogs,
  fetchResearchAgents,
  fetchResearchProjects,
  fetchResearchWorkflow,
  fetchResearcherHypothesis,
  getWorkflowStreamUrl,
  runAgentWorkflow,
} from "@/services/api";
import type {
  AgentExecutionRecord,
  AgentLogItem,
  ResearchProject,
  ResearcherHypothesisResponse,
  WorkflowDetailResponse,
  WorkflowStreamPayload,
} from "@/types";

const AgentWorkflowGraph = dynamic(
  () =>
    import("@/components/workflow/AgentWorkflowGraph").then(
      (mod) => mod.AgentWorkflowGraph
    ),
  {
    ssr: false,
    loading: () => (
      <div className="flex h-[380px] items-center justify-center rounded-2xl border border-slate-200 bg-slate-50 text-sm text-slate-500">
        Loading workflow graph...
      </div>
    ),
  }
);

function WorkflowContent() {
  const searchParams = useSearchParams();
  const initialId = Number(searchParams.get("projectId")) || null;

  const [projects, setProjects] = useState<ResearchProject[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(initialId);
  const [workflow, setWorkflow] = useState<WorkflowDetailResponse | null>(null);
  const [agents, setAgents] = useState<AgentExecutionRecord[]>([]);
  const [logs, setLogs] = useState<AgentLogItem[]>([]);
  const [savedHypothesis, setSavedHypothesis] =
    useState<ResearcherHypothesisResponse | null>(null);
  const [selectedAgentKey, setSelectedAgentKey] = useState<string | null>("research_lead");

  const [loadingProjects, setLoadingProjects] = useState(true);
  const [starting, setStarting] = useState(false);
  const [streamState, setStreamState] = useState<"idle" | "live" | "closed">("idle");
  const [error, setError] = useState<string | null>(null);

  const eventSourceRef = useRef<EventSource | null>(null);

  const closeStream = useCallback(() => {
    if (eventSourceRef.current) {
      eventSourceRef.current.close();
      eventSourceRef.current = null;
    }
  }, []);

  const loadWorkflowData = useCallback(async (projectId: number) => {
    try {
      const [wf, ag, lg, hyp] = await Promise.all([
        fetchResearchWorkflow(projectId),
        fetchResearchAgents(projectId),
        fetchResearchAgentLogs(projectId),
        fetchResearcherHypothesis(projectId).catch(() => null),
      ]);
      setWorkflow(wf);
      setAgents(ag);
      setLogs(lg.logs);
      setSavedHypothesis(hyp);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to fetch workflow state.");
    }
  }, []);

  const openStream = useCallback(
    (projectId: number) => {
      closeStream();
      setStreamState("live");
      const source = new EventSource(getWorkflowStreamUrl(projectId));
      eventSourceRef.current = source;

      const handlePayload = (event: MessageEvent<string>, isTerminal: boolean) => {
        try {
          const payload = JSON.parse(event.data) as WorkflowStreamPayload;
          setWorkflow((prev) => ({
            workflow: payload.has_run
              ? {
                  id: payload.workflow_run_id ?? 0,
                  research_id: projectId,
                  status: payload.status,
                  execution_mode: payload.execution_mode,
                  provider_used: payload.provider_used ?? null,
                  quality_status: payload.quality_status,
                  revision_count: payload.revision_count,
                  max_revisions: payload.max_revisions ?? 2,
                  errors: payload.errors,
                  started_at: prev?.workflow?.started_at ?? new Date().toISOString(),
                  completed_at: isTerminal ? new Date().toISOString() : null,
                }
              : null,
            agent_status: payload.agent_status,
            llm_provider_status: prev?.llm_provider_status ?? {
              configured: false,
              preferred_provider: null,
              active_provider_order: [],
              configured_model_override: null,
              timeout_seconds: 30,
              max_retries: 2,
              execution_mode: payload.execution_mode,
            },
            quality_status: payload.quality_status,
            final_report_content: prev?.final_report_content ?? null,
            report_metadata: prev?.report_metadata ?? {},
          }));
          setLogs(payload.execution_logs);
          if (isTerminal) {
            setStreamState("closed");
            source.close();
            eventSourceRef.current = null;
            void loadWorkflowData(projectId);
          }
        } catch {
          // Ignore malformed SSE frame.
        }
      };

      source.addEventListener("workflow_update", (e) =>
        handlePayload(e as MessageEvent<string>, false)
      );
      source.addEventListener("complete", (e) =>
        handlePayload(e as MessageEvent<string>, true)
      );
      source.onerror = () => {
        setStreamState("closed");
        source.close();
        eventSourceRef.current = null;
      };
    },
    [closeStream, loadWorkflowData]
  );

  useEffect(() => {
    fetchResearchProjects()
      .then((list) => {
        setProjects(list);
        if (!initialId && list.length > 0) setSelectedId(list[0].id);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load projects."))
      .finally(() => setLoadingProjects(false));
    return () => closeStream();
  }, [initialId, closeStream]);

  useEffect(() => {
    if (!selectedId) return;
    closeStream();
    setStreamState("idle");
    void loadWorkflowData(selectedId);
  }, [selectedId, loadWorkflowData, closeStream]);

  const handleRunWorkflow = async () => {
    if (!selectedId) return;
    setStarting(true);
    setError(null);
    try {
      await runAgentWorkflow(selectedId);
      openStream(selectedId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start workflow.");
    } finally {
      setStarting(false);
    }
  };

  const agentStatus = workflow?.agent_status ?? {};
  const durations = useMemo(() => {
    const map: Record<string, number> = {};
    for (const rec of agents) {
      map[rec.agent_name] = rec.execution_time;
    }
    return map;
  }, [agents]);

  const selectedRecord = useMemo(() => {
    if (!selectedAgentKey) return null;
    const matches = agents.filter((a) => a.agent_name === selectedAgentKey);
    return matches.length > 0 ? matches[matches.length - 1] : null;
  }, [agents, selectedAgentKey]);

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            AI Agent Workflow
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Interactive LangGraph visualization of all seven specialized AI agents with live Server-Sent Events (SSE) status streaming.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {streamState === "live" ? (
            <span className="inline-flex items-center gap-1.5 rounded-full bg-blue-50 px-3 py-1 text-xs font-semibold text-blue-700 ring-1 ring-inset ring-blue-200">
              <Radio className="h-3.5 w-3.5 animate-pulse" />
              SSE Live
            </span>
          ) : null}
          {selectedId ? (
            <>
              <button
                type="button"
                onClick={() => void loadWorkflowData(selectedId)}
                className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                <RefreshCw className="h-4 w-4" />
                Refresh
              </button>
              <button
                type="button"
                onClick={() => void handleRunWorkflow()}
                disabled={starting}
                className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-purple-600 px-5 py-2 text-sm font-semibold text-white shadow-sm hover:opacity-95 disabled:opacity-60"
              >
                {starting ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Starting...
                  </>
                ) : (
                  <>
                    <Play className="h-4 w-4" />
                    Run Research Workflow
                  </>
                )}
              </button>
            </>
          ) : null}
        </div>
      </div>

      <ProjectSelector
        projects={projects}
        selectedId={selectedId}
        onSelect={setSelectedId}
        loading={loadingProjects}
      />

      {error ? (
        <div role="alert" className="flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
          <span>{error}</span>
        </div>
      ) : null}

      {workflow?.workflow ? (
        <div className="flex flex-wrap items-center gap-4 rounded-xl border border-slate-200 bg-white px-4 py-3 text-xs text-slate-700 shadow-xs">
          <span className="flex items-center gap-2">
            <strong>Status:</strong> <StatusBadge status={workflow.workflow.status} />
          </span>
          <span>
            <strong>Execution Mode:</strong>{" "}
            <span className="rounded bg-slate-100 px-2 py-0.5 font-mono">
              {workflow.workflow.execution_mode}
            </span>
          </span>
          <span>
            <strong>Quality Status:</strong> {workflow.quality_status ?? "pending"}
          </span>
          <span>
            <strong>Revisions:</strong> {workflow.workflow.revision_count} / {workflow.workflow.max_revisions}
          </span>
        </div>
      ) : null}

      {selectedId ? (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200/90 bg-white px-4 py-3 text-xs shadow-xs">
          <div className="flex flex-wrap items-center gap-2.5 text-slate-700">
            <UserCheck className="h-4 w-4 shrink-0 text-blue-600" />
            <strong className="text-slate-900">Hypothesis Provenance:</strong>
            {savedHypothesis ? (
              <span
                className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ring-1 ring-inset ${
                  savedHypothesis.researcher_confirmed
                    ? "bg-emerald-50 text-emerald-800 ring-emerald-200"
                    : "bg-blue-50 text-blue-800 ring-blue-200"
                }`}
              >
                {savedHypothesis.researcher_confirmed
                  ? "Researcher-authored · Confirmed (not AI-generated)"
                  : "Researcher-authored · Draft (Unconfirmed — workflow will skip)"}
              </span>
            ) : agents.find((a) => a.agent_name === "hypothesis_agent")?.output?.generated_by_ai === true ? (
              <span className="rounded-full bg-purple-50 px-2.5 py-0.5 text-[11px] font-semibold text-purple-800 ring-1 ring-inset ring-purple-200">
                AI-generated (Unvalidated Draft)
              </span>
            ) : (
              <span className="rounded-full bg-amber-50 px-2.5 py-0.5 text-[11px] font-semibold text-amber-800 ring-1 ring-inset ring-amber-200">
                Not yet supplied
              </span>
            )}
          </div>
          <Link
            href={`/analysis?projectId=${selectedId}`}
            className="font-semibold text-blue-600 hover:text-blue-700"
          >
            {savedHypothesis ? "Review / Edit Hypothesis →" : "Author Hypothesis →"}
          </Link>
        </div>
      ) : null}

      <AgentWorkflowGraph
        agentStatus={agentStatus}
        durations={durations}
        selectedAgent={selectedAgentKey}
        onSelectAgent={setSelectedAgentKey}
      />

      <div className="grid gap-6 lg:grid-cols-2">
        <section className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-xs">
          <h2 className="text-base font-semibold text-slate-900">
            Selected Agent Inspector
          </h2>
          {!selectedAgentKey ? (
            <p className="mt-3 text-sm text-slate-500">Click any node in the graph to inspect its execution output.</p>
          ) : !selectedRecord ? (
            <p className="mt-3 text-sm text-slate-500">
              No execution record stored yet for{" "}
              <strong className="capitalize">{selectedAgentKey.replaceAll("_", " ")}</strong>. Click{" "}
              <strong>Run Research Workflow</strong> above to execute LangGraph.
            </p>
          ) : (
            <div className="mt-4 space-y-3 text-sm">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="font-semibold capitalize text-slate-900">
                  {selectedRecord.agent_name.replaceAll("_", " ")}
                </p>
                <StatusBadge status={selectedRecord.status} />
              </div>
              <p className="text-xs text-slate-500">
                Mode: {selectedRecord.execution_mode} · Duration: {selectedRecord.execution_time.toFixed(4)}s · Revision: {selectedRecord.revision_count}
              </p>
              {selectedRecord.agent_name === "hypothesis_agent" ? (
                <div className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-700">
                  <strong>Provenance:</strong>{" "}
                  {selectedRecord.output?.generation_status === "researcher_authored" &&
                  selectedRecord.output?.generated_by_ai === false
                    ? "Researcher-authored (not AI-generated)"
                    : selectedRecord.output?.generated_by_ai === true
                    ? "AI-generated draft (unvalidated)"
                    : "Not yet supplied (skipped offline)"}
                </div>
              ) : null}
              <p className="rounded-xl bg-slate-50 p-3 text-xs leading-5 text-slate-700">
                {selectedRecord.summary ?? "No summary recorded."}
              </p>
              {selectedRecord.error_message ? (
                <div className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
                  <strong>Errors:</strong> {selectedRecord.error_message}
                </div>
              ) : null}
              {selectedRecord.output ? (
                <div>
                  <p className="mb-1.5 text-xs font-semibold uppercase tracking-wider text-slate-400">
                    Structured Output
                  </p>
                  <pre className="max-h-72 overflow-auto rounded-xl bg-slate-900 p-3 text-[11px] leading-5 text-slate-100">
                    {JSON.stringify(selectedRecord.output, null, 2)}
                  </pre>
                </div>
              ) : null}
            </div>
          )}
        </section>

        <section className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-xs">
          <h2 className="text-base font-semibold text-slate-900">
            Execution Logs ({logs.length})
          </h2>
          {logs.length === 0 ? (
            <p className="mt-3 text-sm text-slate-500">
              No logs recorded yet for this project.
            </p>
          ) : (
            <div className="mt-3 max-h-[420px] space-y-2.5 overflow-y-auto pr-1">
              {logs.map((entry, idx) => (
                <div
                  key={`${entry.agent_name}-${idx}`}
                  className="rounded-xl border border-slate-100 bg-slate-50/70 p-3 text-xs"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold capitalize text-slate-800">
                      {entry.agent_name.replaceAll("_", " ")}
                    </span>
                    <StatusBadge status={entry.status} />
                  </div>
                  <p className="mt-1 text-slate-600">{entry.message}</p>
                  <p className="mt-1 font-mono text-[10px] text-slate-400">
                    {entry.execution_mode} · {entry.execution_time.toFixed(3)}s · rev {entry.revision_count}
                  </p>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}

export default function WorkflowPage() {
  return (
    <Suspense fallback={<div className="p-8 text-sm text-slate-500">Loading workflow module...</div>}>
      <WorkflowContent />
    </Suspense>
  );
}
