import type { RoadmapModule } from "@/types";

export const ROADMAP_MODULES: Record<string, RoadmapModule> = {
  "agent-workflow": {
    slug: "agent-workflow",
    title: "Agent Workflow",
    phase: "Phase 2",
    summary:
      "Visual LangGraph orchestration across the seven specialized scientific AI agents, powered by React Flow (@xyflow/react).",
    plannedAgents: [
      "Research Lead Agent",
      "Literature Agent",
      "Data Agent",
      "Hypothesis Agent",
      "Experiment Agent",
      "Critic Agent",
      "Report Agent",
    ],
    deliverables: [
      "Stateful LangGraph execution graph under backend/app/workflow/",
      "Interactive node-and-edge canvas using React Flow (@xyflow/react)",
      "Provider adapter supporting Groq, OpenAI, and Anthropic APIs",
    ],
  },
  "literature-review": {
    slug: "literature-review",
    title: "Literature Review",
    phase: "Phase 3",
    summary:
      "Automated discovery, screening, citation extraction, and synthesis of peer-reviewed papers and preprints.",
    plannedAgents: ["Literature Agent", "Research Lead Agent"],
    deliverables: [
      "Scientific paper search and metadata ingestion pipeline",
      "Structured summaries linked directly to each research project",
      "Traceable citation tables with source links",
    ],
  },
  "dataset-analysis": {
    slug: "dataset-analysis",
    title: "Dataset Analysis",
    phase: "Phase 4",
    summary:
      "Structured upload, schema validation, quality checks, and exploratory statistical analysis for research datasets.",
    plannedAgents: ["Data Agent"],
    deliverables: [
      "Dataset uploads persisted under backend/uploads/",
      "Missing-value, distribution, and correlation profiling",
      "Reproducible preprocessing logs",
    ],
  },
  hypothesis: {
    slug: "hypothesis",
    title: "Hypothesis",
    phase: "Phase 5",
    summary:
      "Testable hypothesis formulation grounded in retrieved literature findings and exploratory dataset signals.",
    plannedAgents: ["Hypothesis Agent", "Critic Agent"],
    deliverables: [
      "Null and alternative hypothesis generation",
      "Supporting evidence and assumption tracking",
      "Novelty and falsifiability review notes",
    ],
  },
  experiments: {
    slug: "experiments",
    title: "Experiments",
    phase: "Phase 5",
    summary:
      "Automated statistical experiment design, execution, metric logging, and methodological critique loops.",
    plannedAgents: ["Experiment Agent", "Critic Agent"],
    deliverables: [
      "Sandboxed statistical evaluation runners",
      "Recorded test statistics, p-values, and confidence intervals",
      "Iterative review feedback from the Critic Agent",
    ],
  },
  "research-reports": {
    slug: "research-reports",
    title: "Research Reports",
    phase: "Phase 6",
    summary:
      "Automated compilation of structured, citation-backed scientific reports ready for review and export.",
    plannedAgents: ["Report Agent", "Critic Agent"],
    deliverables: [
      "Markdown and PDF report artifacts saved under backend/reports/",
      "End-to-end provenance from question to conclusions",
      "Exportable executive and technical summaries",
    ],
  },
  settings: {
    slug: "settings",
    title: "Settings",
    phase: "Phase 6",
    summary:
      "Workspace configuration for LLM provider credentials, database migration settings, and execution guardrails.",
    plannedAgents: ["Platform Configuration"],
    deliverables: [
      "Environment-backed key status indicators (Groq, OpenAI, Anthropic)",
      "PostgreSQL migration and connection health controls",
      "Rate-limit and audit logging preferences",
    ],
  },
};
