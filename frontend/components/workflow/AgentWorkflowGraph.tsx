"use client";

import "@xyflow/react/dist/style.css";

import {
  Background,
  Controls,
  Handle,
  MarkerType,
  Position,
  ReactFlow,
  type Edge,
  type Node,
  type NodeProps,
} from "@xyflow/react";
import {
  BookOpen,
  Brain,
  Database,
  FileText,
  FlaskConical,
  Lightbulb,
  ShieldCheck,
} from "lucide-react";
import { useMemo, type ComponentType } from "react";

interface AgentNodeData extends Record<string, unknown> {
  agentKey: string;
  label: string;
  description: string;
  status: string;
  duration?: number;
  selected: boolean;
}

const AGENT_META: Array<{
  key: string;
  label: string;
  description: string;
  x: number;
  y: number;
}> = [
  { key: "research_lead", label: "Research Lead Agent", description: "Topic, objectives & plan", x: 30, y: 120 },
  { key: "literature_agent", label: "Literature Agent", description: "Papers & research gaps", x: 290, y: 40 },
  { key: "data_agent", label: "Data Agent", description: "Schema & data cleaning", x: 290, y: 200 },
  { key: "hypothesis_agent", label: "Hypothesis Agent", description: "H0 / H1 & variables", x: 550, y: 120 },
  { key: "experiment_agent", label: "Experiment Agent", description: "Stats & Plotly charts", x: 810, y: 120 },
  { key: "critic_agent", label: "Critic Agent", description: "Rigor & revision gate", x: 1070, y: 120 },
  { key: "report_agent", label: "Report Agent", description: "14-section report", x: 1330, y: 120 },
];

const AGENT_ICONS: Record<string, ComponentType<{ className?: string }>> = {
  research_lead: Brain,
  literature_agent: BookOpen,
  data_agent: Database,
  hypothesis_agent: Lightbulb,
  experiment_agent: FlaskConical,
  critic_agent: ShieldCheck,
  report_agent: FileText,
};

function statusStyles(status: string): { card: string; badge: string; dot: string } {
  switch (status.toLowerCase()) {
    case "completed":
      return {
        card: "border-emerald-300 bg-emerald-50/70",
        badge: "bg-emerald-100 text-emerald-800",
        dot: "bg-emerald-500",
      };
    case "running":
      return {
        card: "border-blue-400 bg-blue-50 ring-2 ring-blue-200",
        badge: "bg-blue-100 text-blue-800",
        dot: "animate-pulse bg-blue-600",
      };
    case "failed":
      return {
        card: "border-rose-300 bg-rose-50",
        badge: "bg-rose-100 text-rose-800",
        dot: "bg-rose-500",
      };
    case "needs_revision":
      return {
        card: "border-amber-300 bg-amber-50",
        badge: "bg-amber-100 text-amber-800",
        dot: "bg-amber-500",
      };
    case "skipped":
      return {
        card: "border-purple-200 bg-purple-50/50",
        badge: "bg-purple-100 text-purple-800",
        dot: "bg-purple-500",
      };
    default:
      return {
        card: "border-slate-200 bg-white",
        badge: "bg-slate-100 text-slate-600",
        dot: "bg-slate-400",
      };
  }
}

function AgentNode({ data }: NodeProps<Node<AgentNodeData>>) {
  const Icon = AGENT_ICONS[data.agentKey] ?? Brain;
  const styles = statusStyles(data.status);

  return (
    <div
      className={`w-[210px] rounded-xl border p-3.5 shadow-xs transition-all ${styles.card} ${
        data.selected ? "ring-2 ring-blue-600 shadow-md" : ""
      }`}
    >
      <Handle type="target" position={Position.Left} className="!bg-slate-400" />
      <div className="flex items-start justify-between gap-2">
        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-white text-blue-700 shadow-xs ring-1 ring-slate-200/80">
          <Icon className="h-4 w-4" />
        </div>
        <span className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-semibold capitalize ${styles.badge}`}>
          <span className={`h-1.5 w-1.5 rounded-full ${styles.dot}`} />
          {data.status.replaceAll("_", " ")}
        </span>
      </div>
      <p className="mt-2.5 text-xs font-bold text-slate-900">{data.label}</p>
      <p className="mt-0.5 text-[11px] text-slate-600">{data.description}</p>
      {typeof data.duration === "number" ? (
        <p className="mt-2 font-mono text-[10px] text-slate-500">
          {data.duration.toFixed(3)}s
        </p>
      ) : null}
      <Handle type="source" position={Position.Right} className="!bg-slate-400" />
    </div>
  );
}

const NODE_TYPES = { agentNode: AgentNode };

interface AgentWorkflowGraphProps {
  agentStatus: Record<string, string>;
  durations: Record<string, number>;
  selectedAgent: string | null;
  onSelectAgent: (agentKey: string) => void;
}

export function AgentWorkflowGraph({
  agentStatus,
  durations,
  selectedAgent,
  onSelectAgent,
}: AgentWorkflowGraphProps) {
  const nodes: Node<AgentNodeData>[] = useMemo(
    () =>
      AGENT_META.map((meta) => ({
        id: meta.key,
        type: "agentNode",
        position: { x: meta.x, y: meta.y },
        data: {
          agentKey: meta.key,
          label: meta.label,
          description: meta.description,
          status: agentStatus[meta.key] ?? "pending",
          duration: durations[meta.key],
          selected: selectedAgent === meta.key,
        },
      })),
    [agentStatus, durations, selectedAgent]
  );

  const edges: Edge[] = useMemo(
    () => [
      { id: "e1", source: "research_lead", target: "literature_agent", animated: agentStatus.literature_agent === "running", markerEnd: { type: MarkerType.ArrowClosed } },
      { id: "e2", source: "literature_agent", target: "data_agent", animated: agentStatus.data_agent === "running", markerEnd: { type: MarkerType.ArrowClosed } },
      { id: "e3", source: "data_agent", target: "hypothesis_agent", animated: agentStatus.hypothesis_agent === "running", markerEnd: { type: MarkerType.ArrowClosed } },
      { id: "e4", source: "hypothesis_agent", target: "experiment_agent", animated: agentStatus.experiment_agent === "running", markerEnd: { type: MarkerType.ArrowClosed } },
      { id: "e5", source: "experiment_agent", target: "critic_agent", animated: agentStatus.critic_agent === "running", markerEnd: { type: MarkerType.ArrowClosed } },
      { id: "e6", source: "critic_agent", target: "report_agent", animated: agentStatus.report_agent === "running", markerEnd: { type: MarkerType.ArrowClosed } },
      {
        id: "e-revision",
        source: "critic_agent",
        target: "hypothesis_agent",
        label: "Revision loop",
        style: { stroke: "#d97706", strokeDasharray: "5,5" },
        labelStyle: { fontSize: 10, fill: "#b45309", fontWeight: 600 },
        markerEnd: { type: MarkerType.ArrowClosed, color: "#d97706" },
      },
    ],
    [agentStatus]
  );

  return (
    <div className="h-[380px] w-full overflow-hidden rounded-2xl border border-slate-200/90 bg-slate-50">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={NODE_TYPES}
        fitView
        fitViewOptions={{ padding: 0.2 }}
        onNodeClick={(_event, node) => onSelectAgent(node.id)}
        proOptions={{ hideAttribution: true }}
      >
        <Background gap={18} size={1} color="#e2e8f0" />
        <Controls showInteractive={false} />
      </ReactFlow>
    </div>
  );
}
