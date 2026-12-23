"""FastAPI routes for executing and inspecting the LangGraph multi-agent workflow."""

from __future__ import annotations

from datetime import datetime, timezone
import logging
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Path, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.settings import settings
from app.database.connection import SessionLocal, get_db
from app.database.models import AgentExecution, ResearchProject, WorkflowRun
from app.schemas.agents import (
    AgentExecutionResponse,
    AgentLogsResponse,
    WorkflowDetailResponse,
    WorkflowRunRequest,
    WorkflowRunResponse,
)
from app.services.llm_service import get_llm_service
from app.services.research_service import get_research_project_by_id
from app.services.workflow_io import load_project_workflow_inputs, persist_workflow_artifacts
from app.workflow.graph import execute_research_workflow
from app.workflow.state import AGENT_NAMES

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/research", tags=["Agents & Workflow"])


def _get_latest_workflow_run(db: Session, research_id: int) -> WorkflowRun | None:
    stmt = (
        select(WorkflowRun)
        .where(WorkflowRun.research_id == research_id)
        .order_by(WorkflowRun.id.desc())
        .limit(1)
    )
    return db.scalars(stmt).first()


def _persist_workflow_result_task(
    workflow_run_id: int,
    research_id: int,
    research_title: str,
    research_question: str,
    research_description: str,
    max_revisions: int,
    supplied_literature: list[dict[str, Any]],
    supplied_dataset: dict[str, Any] | None,
) -> None:
    """Load real DB papers & cleaned dataset, execute LangGraph, and persist all artifacts."""
    db = SessionLocal()
    try:
        run_record = db.get(WorkflowRun, workflow_run_id)
        if run_record is None:
            return

        inputs = load_project_workflow_inputs(
            db,
            research_id,
            override_literature=supplied_literature or None,
        )
        had_existing_cleaned = bool(inputs.cleaned_dataset_file_path)

        final_state = execute_research_workflow(
            research_id=research_id,
            research_title=research_title,
            research_question=research_question,
            research_description=research_description,
            max_revisions=max_revisions,
            supplied_literature=inputs.supplied_literature,
            supplied_dataset=supplied_dataset,
            dataset_id=inputs.dataset_id,
            dataset_original_filename=inputs.dataset_original_filename,
            dataset_file_path=inputs.dataset_file_path,
            cleaned_dataset_file_path=inputs.cleaned_dataset_file_path,
            cleaned_dataset_summary=inputs.cleaned_dataset_summary,
            supplied_hypothesis=inputs.supplied_hypothesis,
            significance_level=settings.DEFAULT_SIGNIFICANCE_LEVEL,
        )

        persist_workflow_artifacts(
            db,
            run_record=run_record,
            final_state=final_state,
            dataset=inputs.dataset,
            had_existing_cleaned_file=had_existing_cleaned,
        )
        db.commit()
    except Exception as exc:
        logger.exception("Background workflow run id=%s failed: %s", workflow_run_id, exc)
        db.rollback()
        failed_run = db.get(WorkflowRun, workflow_run_id)
        if failed_run is not None:
            failed_run.status = "failed"
            failed_run.errors = [f"{type(exc).__name__}: {exc}"]
            failed_run.completed_at = datetime.now(timezone.utc)
            db.commit()
    finally:
        db.close()


def _require_project(db: Session, research_id: int) -> ResearchProject:
    project = get_research_project_by_id(db, research_id)
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Research project with id {research_id} was not found.",
        )
    return project


@router.post(
    "/{research_id}/run",
    response_model=WorkflowRunResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Start the multi-agent research workflow",
)
def run_research_agents(
    background_tasks: BackgroundTasks,
    research_id: int = Path(..., gt=0, description="Positive integer ID of the research project."),
    payload: WorkflowRunRequest | None = None,
    db: Session = Depends(get_db),
) -> WorkflowRunResponse:
    """Queue and execute the 7-agent LangGraph workflow using saved project literature and datasets."""
    project = _require_project(db, research_id)
    body = payload or WorkflowRunRequest()
    llm_status = get_llm_service().get_provider_status()
    effective_max_revisions = (
        settings.MAX_WORKFLOW_REVISIONS if body.max_revisions is None else body.max_revisions
    )

    run_record = WorkflowRun(
        research_id=project.id,
        status="running",
        execution_mode=llm_status["execution_mode"],
        max_revisions=effective_max_revisions,
        errors=[],
    )
    db.add(run_record)
    db.commit()
    db.refresh(run_record)

    background_tasks.add_task(
        _persist_workflow_result_task,
        workflow_run_id=run_record.id,
        research_id=project.id,
        research_title=project.title,
        research_question=project.research_question,
        research_description=project.description,
        max_revisions=effective_max_revisions,
        supplied_literature=body.supplied_literature,
        supplied_dataset=body.supplied_dataset,
    )
    return WorkflowRunResponse.model_validate(run_record)


@router.get(
    "/{research_id}/agents",
    response_model=list[AgentExecutionResponse],
    summary="Retrieve agent execution records for the latest workflow run",
)
def get_research_agents(
    research_id: int = Path(..., gt=0, description="Positive integer ID of the research project."),
    db: Session = Depends(get_db),
) -> list[AgentExecutionResponse]:
    """Return all recorded agent execution statuses and outputs for a project's latest run."""
    _require_project(db, research_id)
    latest_run = _get_latest_workflow_run(db, research_id)
    if latest_run is None:
        return []

    stmt = (
        select(AgentExecution)
        .where(AgentExecution.workflow_run_id == latest_run.id)
        .order_by(AgentExecution.id.asc())
    )
    records = list(db.scalars(stmt).all())
    return [AgentExecutionResponse.model_validate(rec) for rec in records]


@router.get(
    "/{research_id}/workflow",
    response_model=WorkflowDetailResponse,
    summary="Retrieve workflow execution state and report summary",
)
def get_research_workflow(
    research_id: int = Path(..., gt=0, description="Positive integer ID of the research project."),
    db: Session = Depends(get_db),
) -> WorkflowDetailResponse:
    """Return workflow metadata, per-agent status map, LLM provider status, and report preview."""
    _require_project(db, research_id)
    llm_status = get_llm_service().get_provider_status()
    latest_run = _get_latest_workflow_run(db, research_id)

    if latest_run is None:
        return WorkflowDetailResponse(
            workflow=None,
            agent_status={name: "pending" for name in AGENT_NAMES},
            llm_provider_status=llm_status,
        )

    snapshot = latest_run.state_snapshot or {}
    return WorkflowDetailResponse(
        workflow=WorkflowRunResponse.model_validate(latest_run),
        agent_status=dict(snapshot.get("agent_status") or {name: "pending" for name in AGENT_NAMES}),
        llm_provider_status=llm_status,
        quality_status=latest_run.quality_status,
        final_report_content=latest_run.final_report_content,
        report_metadata=dict(snapshot.get("report_metadata") or {}),
    )


@router.get(
    "/{research_id}/agent-logs",
    response_model=AgentLogsResponse,
    summary="Retrieve structured agent execution logs",
)
def get_research_agent_logs(
    research_id: int = Path(..., gt=0, description="Positive integer ID of the research project."),
    db: Session = Depends(get_db),
) -> AgentLogsResponse:
    """Return ordered structured logs and errors from the latest workflow run."""
    _require_project(db, research_id)
    latest_run = _get_latest_workflow_run(db, research_id)
    if latest_run is None:
        return AgentLogsResponse(
            research_id=research_id,
            workflow_run_id=None,
            execution_mode=None,
            logs=[],
            errors=[],
        )

    snapshot = latest_run.state_snapshot or {}
    return AgentLogsResponse(
        research_id=research_id,
        workflow_run_id=latest_run.id,
        execution_mode=latest_run.execution_mode,
        logs=list(snapshot.get("execution_logs") or []),
        errors=list(latest_run.errors or []),
    )
