"""FastAPI endpoints for running full experiments and retrieving results/visualizations."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.settings import settings
from app.database.connection import get_db
from app.database.models import (
    Dataset,
    ExperimentalResult,
    Visualization,
    WorkflowRun,
)
from app.schemas.phase3 import (
    ExperimentalResultResponse,
    ExperimentalRunRequest,
    VisualizationResponse,
)
from app.services.literature_service import MultiSourceLiteratureRetriever
from app.services.research_service import get_research_project_by_id
from app.services.workflow_io import load_project_workflow_inputs, persist_workflow_artifacts
from app.workflow.graph import execute_research_workflow

router = APIRouter(prefix="/research", tags=["Experiments & Visualizations"])


@router.post(
    "/{research_id}/experiments/run",
    summary="Execute the full 7-agent experimental pipeline with real literature/dataset inputs",
)
def run_experiment_pipeline(
    research_id: int = Path(..., gt=0),
    payload: ExperimentalRunRequest | None = None,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    project = get_research_project_by_id(db, research_id)
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Research project with id {research_id} was not found.",
        )

    body = payload or ExperimentalRunRequest()

    if body.dataset_id is not None:
        candidate = db.get(Dataset, body.dataset_id)
        if candidate is None or candidate.research_id != research_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Dataset with id {body.dataset_id} was not found for research project {research_id}.",
            )

    inputs = load_project_workflow_inputs(db, research_id, dataset_id=body.dataset_id)
    had_existing_cleaned = bool(inputs.cleaned_dataset_file_path)

    retriever = (
        MultiSourceLiteratureRetriever()
        if (body.use_literature_api and not inputs.supplied_literature)
        else None
    )
    effective_max_revisions = (
        settings.MAX_WORKFLOW_REVISIONS if body.max_revisions is None else body.max_revisions
    )

    final_state = execute_research_workflow(
        research_id=project.id,
        research_title=project.title,
        research_question=project.research_question,
        research_description=project.description,
        retriever=retriever,
        max_revisions=effective_max_revisions,
        supplied_literature=inputs.supplied_literature,
        dataset_id=inputs.dataset_id,
        dataset_original_filename=inputs.dataset_original_filename,
        dataset_file_path=inputs.dataset_file_path,
        cleaned_dataset_file_path=inputs.cleaned_dataset_file_path,
        cleaned_dataset_summary=inputs.cleaned_dataset_summary,
        supplied_hypothesis=inputs.supplied_hypothesis,
        significance_level=body.significance_level,
    )

    run_record = WorkflowRun(
        research_id=project.id,
        status=str(final_state.get("workflow_status", "completed")),
        execution_mode=str(final_state.get("execution_mode", "offline")),
        max_revisions=effective_max_revisions,
        errors=[],
    )
    db.add(run_record)
    db.flush()

    exp_record, viz_records = persist_workflow_artifacts(
        db,
        run_record=run_record,
        final_state=final_state,
        dataset=inputs.dataset,
        had_existing_cleaned_file=had_existing_cleaned,
    )

    db.commit()
    db.refresh(run_record)
    db.refresh(exp_record)

    stat_results = dict(final_state.get("statistical_results") or {})
    return {
        "workflow_run_id": run_record.id,
        "experiment_result_id": exp_record.id,
        "status": run_record.status,
        "quality_status": run_record.quality_status,
        "execution_mode": run_record.execution_mode,
        "dataset_id": inputs.dataset_id,
        "literature_count": len(final_state.get("literature_results") or []),
        "visualization_count": len(viz_records),
        "statistical_execution_status": stat_results.get("execution_status"),
        "hypothesis_evaluation": final_state.get("hypothesis_evaluation") or {},
        "errors": run_record.errors or [],
        "final_report_content": run_record.final_report_content,
    }


@router.get(
    "/{research_id}/experiments",
    response_model=list[ExperimentalResultResponse],
    summary="Retrieve stored experimental and statistical results",
)
def get_research_experiments(
    research_id: int = Path(..., gt=0),
    db: Session = Depends(get_db),
) -> list[ExperimentalResultResponse]:
    project = get_research_project_by_id(db, research_id)
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Research project with id {research_id} was not found.",
        )
    stmt = (
        select(ExperimentalResult)
        .where(ExperimentalResult.research_id == research_id)
        .order_by(ExperimentalResult.created_at.desc(), ExperimentalResult.id.desc())
    )
    return [ExperimentalResultResponse.model_validate(r) for r in db.scalars(stmt).all()]


@router.get(
    "/{research_id}/visualizations",
    response_model=list[VisualizationResponse],
    summary="Retrieve generated Plotly visualization payloads",
)
def get_research_visualizations(
    research_id: int = Path(..., gt=0),
    db: Session = Depends(get_db),
) -> list[VisualizationResponse]:
    project = get_research_project_by_id(db, research_id)
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Research project with id {research_id} was not found.",
        )
    stmt = (
        select(Visualization)
        .where(Visualization.research_id == research_id)
        .order_by(Visualization.created_at.desc(), Visualization.id.desc())
    )
    return [VisualizationResponse.model_validate(v) for v in db.scalars(stmt).all()]
