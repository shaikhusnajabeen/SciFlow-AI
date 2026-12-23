"""Shared DB input loader and artifact persister for the 7-agent LangGraph workflow.

Used by both ``POST /api/research/{id}/run`` and ``POST /api/research/{id}/experiments/run``
so both routes load saved papers and cleaned CSV datasets consistently.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import (
    AgentExecution,
    DataCleaningRecord,
    Dataset,
    ExperimentalResult,
    ResearchPaper,
    ResearcherHypothesis,
    Visualization,
    WorkflowRun,
)
from app.workflow.state import AGENT_NAMES, ResearchState


@dataclass
class ProjectWorkflowInputs:
    """Real database-backed literature and dataset inputs for a workflow run."""

    supplied_literature: list[dict[str, Any]] = field(default_factory=list)
    dataset: Dataset | None = None
    dataset_id: int | None = None
    dataset_original_filename: str | None = None
    dataset_file_path: str | None = None
    cleaned_dataset_file_path: str | None = None
    cleaned_dataset_summary: dict[str, Any] = field(default_factory=dict)
    supplied_hypothesis: dict[str, Any] | None = None


def load_project_workflow_inputs(
    db: Session,
    research_id: int,
    *,
    dataset_id: int | None = None,
    override_literature: list[dict[str, Any]] | None = None,
) -> ProjectWorkflowInputs:
    """Load saved papers, latest/selected dataset, and existing cleaned CSV from SQLite."""
    if override_literature:
        literature_dicts = list(override_literature)
    else:
        stored_papers = list(
            db.scalars(
                select(ResearchPaper)
                .where(ResearchPaper.research_id == research_id)
                .order_by(ResearchPaper.id.asc())
            ).all()
        )
        literature_dicts = [
            {
                "paper_id": p.paper_id,
                "title": p.title,
                "authors": p.authors or [],
                "abstract": p.abstract,
                "publication_year": p.publication_year,
                "doi": p.doi,
                "source": p.source,
                "source_url": p.source_url,
                "venue": p.venue,
                "relevance_information": p.relevance_information,
            }
            for p in stored_papers
        ]

    dataset: Dataset | None = None
    if dataset_id is not None:
        candidate = db.get(Dataset, dataset_id)
        if candidate is not None and candidate.research_id == research_id:
            dataset = candidate
    else:
        dataset = db.scalars(
            select(Dataset)
            .where(Dataset.research_id == research_id)
            .order_by(Dataset.created_at.desc(), Dataset.id.desc())
            .limit(1)
        ).first()

    raw_path: str | None = None
    cleaned_path: str | None = None
    cleaned_summary: dict[str, Any] = {}
    original_filename: str | None = None

    if dataset is not None:
        original_filename = dataset.original_filename
        if dataset.file_path and Path(dataset.file_path).is_file():
            raw_path = dataset.file_path
        if dataset.cleaned_file_path and Path(dataset.cleaned_file_path).is_file():
            cleaned_path = dataset.cleaned_file_path
        latest_clean = db.scalars(
            select(DataCleaningRecord)
            .where(DataCleaningRecord.dataset_id == dataset.id)
            .order_by(DataCleaningRecord.id.desc())
            .limit(1)
        ).first()
        if latest_clean is not None and isinstance(latest_clean.cleaning_summary, dict):
            cleaned_summary = dict(latest_clean.cleaning_summary)
            if not cleaned_path and latest_clean.cleaned_file_path and Path(latest_clean.cleaned_file_path).is_file():
                cleaned_path = latest_clean.cleaned_file_path

    # Load a saved researcher-authored hypothesis ONLY when explicitly confirmed by the researcher.
    supplied_hypothesis: dict[str, Any] | None = None
    saved_hyp = db.scalars(
        select(ResearcherHypothesis)
        .where(ResearcherHypothesis.research_id == research_id)
        .limit(1)
    ).first()
    if saved_hyp is not None and bool(saved_hyp.researcher_confirmed):
        supplied_hypothesis = {
            "id": saved_hyp.id,
            "research_id": saved_hyp.research_id,
            "research_hypothesis": saved_hyp.research_hypothesis,
            "null_hypothesis": saved_hyp.null_hypothesis,
            "alternative_hypothesis": saved_hyp.alternative_hypothesis,
            "independent_variables": list(saved_hyp.independent_variables or []),
            "dependent_variable": saved_hyp.dependent_variable,
            "statistical_method": saved_hyp.statistical_method,
            "rationale": saved_hyp.rationale,
            "source": "researcher_authored",
            "generated_by_ai": False,
            "researcher_confirmed": True,
            "confirmed_at": saved_hyp.confirmed_at.isoformat() if saved_hyp.confirmed_at else None,
        }

    return ProjectWorkflowInputs(
        supplied_literature=literature_dicts,
        dataset=dataset,
        dataset_id=dataset.id if dataset else None,
        dataset_original_filename=original_filename,
        dataset_file_path=raw_path,
        cleaned_dataset_file_path=cleaned_path,
        cleaned_dataset_summary=cleaned_summary,
        supplied_hypothesis=supplied_hypothesis,
    )


def persist_workflow_artifacts(
    db: Session,
    *,
    run_record: WorkflowRun,
    final_state: ResearchState,
    dataset: Dataset | None = None,
    had_existing_cleaned_file: bool = False,
) -> tuple[ExperimentalResult, list[Visualization]]:
    """Persist agent executions, workflow state, stats results, and Plotly charts."""
    agent_outputs = dict(final_state.get("agent_outputs") or {})
    execution_logs = list(final_state.get("execution_logs") or [])
    logged_agents: set[str] = set()

    for log_item in execution_logs:
        agent_name = str(log_item.get("agent_name", "unknown"))
        logged_agents.add(agent_name)
        env = agent_outputs.get(agent_name) or {}
        errs = env.get("errors") or []
        db.add(
            AgentExecution(
                workflow_run_id=run_record.id,
                research_id=run_record.research_id,
                agent_name=agent_name,
                status=str(log_item.get("status", "unknown")),
                execution_mode=str(log_item.get("execution_mode", "offline")),
                provider_used=env.get("provider_used"),
                summary=str(log_item.get("message", "")),
                output=env.get("output") if isinstance(env.get("output"), dict) else None,
                error_message="; ".join(str(e) for e in errs) if errs else None,
                execution_time=float(log_item.get("execution_time", 0.0) or 0.0),
                revision_count=int(log_item.get("revision_count", 0) or 0),
            )
        )

    for agent_name in AGENT_NAMES:
        if agent_name not in logged_agents:
            db.add(
                AgentExecution(
                    workflow_run_id=run_record.id,
                    research_id=run_record.research_id,
                    agent_name=agent_name,
                    status=str((final_state.get("agent_status") or {}).get(agent_name, "pending")),
                    execution_mode=str(final_state.get("execution_mode", "offline")),
                    summary="Agent did not emit an execution log entry.",
                )
            )

    stat_results = dict(final_state.get("statistical_results") or {})
    exp_record = ExperimentalResult(
        research_id=run_record.research_id,
        dataset_id=dataset.id if dataset else None,
        analysis_type="workflow_experiment_run",
        results=stat_results,
    )
    db.add(exp_record)

    viz_records: list[Visualization] = []
    for chart in final_state.get("visualizations") or []:
        viz = Visualization(
            research_id=run_record.research_id,
            dataset_id=dataset.id if dataset else None,
            chart_type=str(chart.get("chart_type", "chart")),
            title=str(chart.get("title", "Chart")),
            chart_data=dict(chart.get("chart_data") or {}),
        )
        db.add(viz)
        viz_records.append(viz)

    # Preserve any pre-existing user-cleaned dataset path rather than silently overwriting it.
    if dataset and not had_existing_cleaned_file and final_state.get("cleaned_dataset_file_path"):
        dataset.cleaned_file_path = final_state["cleaned_dataset_file_path"]

    run_record.status = str(final_state.get("workflow_status", "completed"))
    run_record.execution_mode = str(final_state.get("execution_mode", "offline"))
    run_record.provider_used = final_state.get("provider_used")
    run_record.quality_status = final_state.get("quality_status")
    run_record.revision_count = int(final_state.get("revision_count", 0) or 0)
    run_record.final_report_content = final_state.get("final_report_content")
    run_record.errors = list(final_state.get("errors") or [])
    run_record.state_snapshot = {
        "research_topic": final_state.get("research_topic"),
        "research_objectives": final_state.get("research_objectives"),
        "agent_status": final_state.get("agent_status"),
        "execution_logs": execution_logs,
        "quality_status": final_state.get("quality_status"),
        "report_metadata": final_state.get("report_metadata"),
        "critic_feedback": final_state.get("critic_feedback"),
    }
    run_record.completed_at = datetime.now(timezone.utc)
    return exp_record, viz_records
