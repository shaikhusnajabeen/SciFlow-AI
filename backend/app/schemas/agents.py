"""Pydantic schemas for Phase 2 multi-agent workflow API endpoints."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class WorkflowRunRequest(BaseModel):
    """Optional request body when triggering a research workflow."""

    max_revisions: int | None = Field(
        default=None,
        ge=0,
        le=5,
        description="Optional override for maximum Critic revision loops (0-5).",
    )
    supplied_literature: list[dict[str, Any]] = Field(
        default_factory=list,
        description="Optional verified paper metadata dicts to summarize (never fabricated).",
    )
    supplied_dataset: dict[str, Any] | None = Field(
        default=None,
        description="Optional dataset metadata dict (name, columns, column_types, row_count, etc.).",
    )


class WorkflowRunResponse(BaseModel):
    """Response payload for triggering or inspecting a workflow execution."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    research_id: int
    status: str
    execution_mode: str
    provider_used: str | None = None
    quality_status: str | None = None
    revision_count: int
    max_revisions: int
    errors: list[str] = Field(default_factory=list)
    started_at: datetime
    completed_at: datetime | None = None


class AgentExecutionResponse(BaseModel):
    """Serialized record for a single agent execution step."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    workflow_run_id: int
    research_id: int
    agent_name: str
    status: str
    execution_mode: str
    provider_used: str | None = None
    summary: str | None = None
    output: dict[str, Any] | None = None
    error_message: str | None = None
    execution_time: float
    revision_count: int
    executed_at: datetime


class WorkflowDetailResponse(BaseModel):
    """Combined workflow execution state and report summary."""

    workflow: WorkflowRunResponse | None = None
    agent_status: dict[str, str] = Field(default_factory=dict)
    llm_provider_status: dict[str, Any] = Field(default_factory=dict)
    quality_status: str | None = None
    final_report_content: str | None = None
    report_metadata: dict[str, Any] = Field(default_factory=dict)


class AgentLogItem(BaseModel):
    """Structured execution log entry returned by ``/agent-logs``."""

    timestamp: str
    agent_name: str
    status: str
    message: str
    execution_mode: str
    execution_time: float
    revision_count: int


class AgentLogsResponse(BaseModel):
    """Response wrapper for ``GET /api/research/{research_id}/agent-logs``."""

    research_id: int
    workflow_run_id: int | None = None
    execution_mode: str | None = None
    logs: list[AgentLogItem] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
