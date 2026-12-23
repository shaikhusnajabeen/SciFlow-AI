"""Minimal Phase 4 backend endpoints supporting dashboard metrics, SSE streaming, settings status, and report download."""

from __future__ import annotations

import asyncio
import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Path, status
from fastapi.responses import Response, StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.settings import settings
from app.database.connection import SessionLocal, check_db_connection, get_db
from app.database.models import (
    AgentExecution,
    Dataset,
    ExperimentalResult,
    ResearchPaper,
    ResearchProject,
    WorkflowRun,
)
from app.services.llm_service import get_llm_service
from app.services.research_service import get_research_project_by_id
from app.workflow.state import AGENT_NAMES

router = APIRouter(tags=["Dashboard & Streaming"])

TERMINAL_WORKFLOW_STATUSES = {"completed", "completed_with_warnings", "failed"}


@router.get(
    "/dashboard/summary",
    summary="Aggregate real database counts and recent activity for the dashboard",
)
def get_dashboard_summary(db: Session = Depends(get_db)) -> dict[str, Any]:
    total_projects = int(db.scalar(select(func.count(ResearchProject.id))) or 0)
    completed_projects = int(
        db.scalar(
            select(func.count(ResearchProject.id)).where(
                func.lower(ResearchProject.status) == "completed"
            )
        )
        or 0
    )
    active_projects = int(
        db.scalar(
            select(func.count(ResearchProject.id)).where(
                func.lower(ResearchProject.status) == "active"
            )
        )
        or 0
    )
    total_papers = int(db.scalar(select(func.count(ResearchPaper.id))) or 0)
    total_datasets = int(db.scalar(select(func.count(Dataset.id))) or 0)
    total_experiments = int(db.scalar(select(func.count(ExperimentalResult.id))) or 0)
    total_reports = int(
        db.scalar(
            select(func.count(WorkflowRun.id)).where(
                WorkflowRun.final_report_content.is_not(None),
                WorkflowRun.final_report_content != "",
            )
        )
        or 0
    )
    completed_workflows = int(
        db.scalar(
            select(func.count(WorkflowRun.id)).where(
                WorkflowRun.status.in_(["completed", "completed_with_warnings"])
            )
        )
        or 0
    )
    total_workflows = int(db.scalar(select(func.count(WorkflowRun.id))) or 0)

    recent_executions = list(
        db.scalars(
            select(AgentExecution)
            .order_by(AgentExecution.executed_at.desc(), AgentExecution.id.desc())
            .limit(8)
        ).all()
    )
    recent_workflows = list(
        db.scalars(
            select(WorkflowRun)
            .order_by(WorkflowRun.started_at.desc(), WorkflowRun.id.desc())
            .limit(5)
        ).all()
    )

    project_titles: dict[int, str] = {}
    project_ids = {
        *(e.research_id for e in recent_executions),
        *(w.research_id for w in recent_workflows),
    }
    if project_ids:
        for proj in db.scalars(
            select(ResearchProject).where(ResearchProject.id.in_(project_ids))
        ).all():
            project_titles[proj.id] = proj.title

    return {
        "counts": {
            "total_projects": total_projects,
            "active_projects": active_projects,
            "completed_projects": completed_projects,
            "total_literature_papers": total_papers,
            "total_datasets": total_datasets,
            "total_experiments": total_experiments,
            "total_reports": total_reports,
            "total_workflows": total_workflows,
            "completed_workflows": completed_workflows,
        },
        "recent_agent_executions": [
            {
                "id": ex.id,
                "research_id": ex.research_id,
                "research_title": project_titles.get(ex.research_id, f"Project #{ex.research_id}"),
                "workflow_run_id": ex.workflow_run_id,
                "agent_name": ex.agent_name,
                "status": ex.status,
                "execution_mode": ex.execution_mode,
                "execution_time": ex.execution_time,
                "summary": ex.summary,
                "executed_at": ex.executed_at.isoformat() if ex.executed_at else None,
            }
            for ex in recent_executions
        ],
        "recent_workflows": [
            {
                "id": wf.id,
                "research_id": wf.research_id,
                "research_title": project_titles.get(wf.research_id, f"Project #{wf.research_id}"),
                "status": wf.status,
                "execution_mode": wf.execution_mode,
                "quality_status": wf.quality_status,
                "revision_count": wf.revision_count,
                "started_at": wf.started_at.isoformat() if wf.started_at else None,
                "completed_at": wf.completed_at.isoformat() if wf.completed_at else None,
            }
            for wf in recent_workflows
        ],
        "llm_provider_status": get_llm_service().get_provider_status(),
    }


@router.get(
    "/settings/status",
    summary="Return non-secret backend configuration and health status",
)
def get_settings_status() -> dict[str, Any]:
    return {
        "app_name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.ENVIRONMENT,
        "database": {
            "dialect": "sqlite" if settings.is_sqlite else "postgresql",
            "connected": check_db_connection(),
        },
        "llm_provider_status": get_llm_service().get_provider_status(),
        "limits": {
            "max_upload_size_mb": settings.MAX_UPLOAD_SIZE_MB,
            "max_workflow_revisions": settings.MAX_WORKFLOW_REVISIONS,
            "default_significance_level": settings.DEFAULT_SIGNIFICANCE_LEVEL,
            "literature_timeout_seconds": settings.LITERATURE_TIMEOUT_SECONDS,
            "literature_max_results_per_source": settings.LITERATURE_MAX_RESULTS_PER_SOURCE,
        },
        "literature_sources": {
            "openalex": True,
            "crossref": True,
            "semantic_scholar": True,
            "semantic_scholar_key_configured": bool(settings.SEMANTIC_SCHOLAR_API_KEY),
            "polite_contact_email_configured": bool(settings.LITERATURE_CONTACT_EMAIL),
        },
    }


@router.get(
    "/research/{research_id}/report/download",
    summary="Download the latest generated research report as Markdown",
)
def download_research_report(
    research_id: int = Path(..., gt=0),
    db: Session = Depends(get_db),
) -> Response:
    project = get_research_project_by_id(db, research_id)
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Research project with id {research_id} was not found.",
        )

    latest_run = db.scalars(
        select(WorkflowRun)
        .where(
            WorkflowRun.research_id == research_id,
            WorkflowRun.final_report_content.is_not(None),
            WorkflowRun.final_report_content != "",
        )
        .order_by(WorkflowRun.id.desc())
        .limit(1)
    ).first()

    if latest_run is None or not latest_run.final_report_content:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No generated report exists for this research project yet.",
        )

    filename = f"research_project_{research_id}_report.md"
    return Response(
        content=latest_run.final_report_content,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _read_workflow_snapshot(research_id: int) -> dict[str, Any]:
    db = SessionLocal()
    try:
        latest_run = db.scalars(
            select(WorkflowRun)
            .where(WorkflowRun.research_id == research_id)
            .order_by(WorkflowRun.id.desc())
            .limit(1)
        ).first()
        if latest_run is None:
            return {
                "has_run": False,
                "workflow_run_id": None,
                "status": "pending",
                "execution_mode": get_llm_service().get_provider_status()["execution_mode"],
                "quality_status": None,
                "revision_count": 0,
                "agent_status": {name: "pending" for name in AGENT_NAMES},
                "execution_logs": [],
                "errors": [],
                "has_report": False,
            }
        snapshot = latest_run.state_snapshot or {}
        return {
            "has_run": True,
            "workflow_run_id": latest_run.id,
            "status": latest_run.status,
            "execution_mode": latest_run.execution_mode,
            "provider_used": latest_run.provider_used,
            "quality_status": latest_run.quality_status,
            "revision_count": latest_run.revision_count,
            "max_revisions": latest_run.max_revisions,
            "agent_status": dict(snapshot.get("agent_status") or {name: "pending" for name in AGENT_NAMES}),
            "execution_logs": list(snapshot.get("execution_logs") or []),
            "errors": list(latest_run.errors or []),
            "has_report": bool(latest_run.final_report_content),
            "started_at": latest_run.started_at.isoformat() if latest_run.started_at else None,
            "completed_at": latest_run.completed_at.isoformat() if latest_run.completed_at else None,
        }
    finally:
        db.close()


@router.get(
    "/research/{research_id}/workflow/stream",
    summary="Stream real database-backed workflow & agent status updates via SSE",
)
async def stream_research_workflow(
    research_id: int = Path(..., gt=0),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    project = get_research_project_by_id(db, research_id)
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Research project with id {research_id} was not found.",
        )

    async def event_generator():
        last_serialized = ""
        # Bound stream lifetime cleanly (max ~90s per connection; client EventSource can reconnect safely).
        for _ in range(90):
            snapshot = _read_workflow_snapshot(research_id)
            serialized = json.dumps(snapshot, sort_keys=True)
            if serialized != last_serialized:
                event_name = (
                    "complete"
                    if snapshot["has_run"] and snapshot["status"] in TERMINAL_WORKFLOW_STATUSES
                    else "workflow_update"
                )
                yield f"event: {event_name}\ndata: {serialized}\n\n"
                last_serialized = serialized
                if event_name == "complete":
                    return
            else:
                yield ": keepalive\n\n"
            await asyncio.sleep(1.0)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
