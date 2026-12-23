"""Shared state schema and structured agent output contracts for LangGraph."""

from datetime import datetime, timezone
from enum import Enum
from typing import Any, TypedDict

from pydantic import BaseModel, Field


class AgentStatus(str, Enum):
    """Supported execution statuses for agents and workflow nodes."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"
    NEEDS_REVISION = "needs_revision"


class AgentResult(BaseModel):
    """Standard structured output envelope returned by every specialized agent."""

    agent_name: str
    status: AgentStatus
    summary: str
    output: dict[str, Any] = Field(default_factory=dict)
    errors: list[str] = Field(default_factory=list)
    execution_time: float = Field(ge=0.0, default=0.0)
    execution_mode: str = Field(default="offline")
    provider_used: str | None = None


class ExecutionLogEntry(BaseModel):
    """Structured audit log entry captured during workflow execution."""

    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    agent_name: str
    status: str
    message: str
    execution_mode: str = "offline"
    execution_time: float = 0.0
    revision_count: int = 0


class ResearchState(TypedDict, total=False):
    """Centralized shared state passed across all seven LangGraph agent nodes.

    Each node returns only the keys it owns (plus appended status/log/error lists)
    so outputs produced by earlier agents are preserved cleanly.
    """

    # Project identity & prompt inputs
    research_id: int
    research_title: str
    research_question: str
    research_description: str

    # Optional real inputs supplied for Phase 2/3 execution (no fabrication)
    supplied_literature: list[dict[str, Any]]
    supplied_dataset: dict[str, Any] | None
    dataset_id: int | None
    dataset_original_filename: str | None
    dataset_file_path: str | None
    cleaned_dataset_file_path: str | None
    cleaned_dataset_summary: dict[str, Any]
    supplied_hypothesis: dict[str, Any] | None
    significance_level: float
    visualizations: list[dict[str, Any]]
    hypothesis_evaluation: dict[str, Any]

    # Agent 1: Research Lead Agent
    research_topic: str
    research_objectives: list[str]
    execution_plan: list[dict[str, Any]]
    assigned_tasks: dict[str, str]

    # Agent 2: Literature Agent
    literature_search_queries: list[str]
    literature_results: list[dict[str, Any]]
    literature_summary: str
    research_gaps: list[str]
    literature_references: list[dict[str, Any]]

    # Agent 3: Data Agent
    dataset_information: dict[str, Any]
    cleaned_dataset_information: dict[str, Any]

    # Agent 4: Hypothesis Agent
    hypothesis: str
    null_hypothesis: str
    alternative_hypothesis: str
    hypothesis_details: dict[str, Any]

    # Agent 5: Experiment Agent
    experiment_plan: dict[str, Any]
    statistical_results: dict[str, Any]

    # Agent 6: Critic Agent
    critic_feedback: dict[str, Any]
    revision_count: int
    max_revisions: int
    quality_status: str
    revision_target: str | None

    # Agent 7: Report Agent
    final_report_content: str
    report_metadata: dict[str, Any]

    # Orchestration & telemetry tracking
    agent_status: dict[str, str]
    agent_outputs: dict[str, dict[str, Any]]
    execution_logs: list[dict[str, Any]]
    errors: list[str]
    execution_mode: str
    provider_used: str | None
    workflow_status: str


AGENT_NAMES: tuple[str, ...] = (
    "research_lead",
    "literature_agent",
    "data_agent",
    "hypothesis_agent",
    "experiment_agent",
    "critic_agent",
    "report_agent",
)


def create_initial_state(
    *,
    research_id: int,
    research_title: str,
    research_question: str,
    research_description: str,
    max_revisions: int = 2,
    supplied_literature: list[dict[str, Any]] | None = None,
    supplied_dataset: dict[str, Any] | None = None,
    dataset_id: int | None = None,
    dataset_original_filename: str | None = None,
    dataset_file_path: str | None = None,
    cleaned_dataset_file_path: str | None = None,
    cleaned_dataset_summary: dict[str, Any] | None = None,
    supplied_hypothesis: dict[str, Any] | None = None,
    significance_level: float = 0.05,
    initial_execution_mode: str = "offline",
) -> ResearchState:
    """Create a validated initial shared state dictionary for a workflow run."""
    return ResearchState(
        research_id=research_id,
        research_title=research_title,
        research_question=research_question,
        research_description=research_description,
        supplied_literature=list(supplied_literature or []),
        supplied_dataset=dict(supplied_dataset) if supplied_dataset else None,
        dataset_id=dataset_id,
        dataset_original_filename=dataset_original_filename,
        dataset_file_path=dataset_file_path,
        cleaned_dataset_file_path=cleaned_dataset_file_path,
        cleaned_dataset_summary=dict(cleaned_dataset_summary or {}),
        supplied_hypothesis=dict(supplied_hypothesis) if supplied_hypothesis else None,
        significance_level=significance_level,
        visualizations=[],
        hypothesis_evaluation={},
        research_topic="",
        research_objectives=[],
        execution_plan=[],
        assigned_tasks={},
        literature_search_queries=[],
        literature_results=[],
        literature_summary="",
        research_gaps=[],
        literature_references=[],
        dataset_information={},
        cleaned_dataset_information={},
        hypothesis="",
        null_hypothesis="",
        alternative_hypothesis="",
        hypothesis_details={},
        experiment_plan={},
        statistical_results={},
        critic_feedback={},
        revision_count=0,
        max_revisions=max(0, max_revisions),
        quality_status="pending",
        revision_target=None,
        final_report_content="",
        report_metadata={},
        agent_status={name: AgentStatus.PENDING.value for name in AGENT_NAMES},
        agent_outputs={},
        execution_logs=[],
        errors=[],
        execution_mode=initial_execution_mode,
        provider_used=None,
        workflow_status="running",
    )
