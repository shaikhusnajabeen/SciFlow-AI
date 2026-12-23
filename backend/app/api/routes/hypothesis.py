"""API endpoints for storing and retrieving researcher-authored hypotheses (Stage 1)."""

from __future__ import annotations

from datetime import datetime, timezone
import logging

from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import ResearcherHypothesis
from app.schemas.hypothesis import ResearcherHypothesisResponse, ResearcherHypothesisUpsert
from app.services.research_service import get_research_project_by_id

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/research", tags=["Hypotheses"])


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _require_project(db: Session, research_id: int) -> None:
    project = get_research_project_by_id(db, research_id)
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Research project with id {research_id} was not found.",
        )


@router.get(
    "/{research_id}/hypothesis",
    response_model=ResearcherHypothesisResponse,
    summary="Retrieve a project's saved researcher-authored hypothesis",
)
def get_researcher_hypothesis(
    research_id: int = Path(..., gt=0, description="Positive integer ID of the research project."),
    db: Session = Depends(get_db),
) -> ResearcherHypothesisResponse:
    """Fetch the saved researcher-authored hypothesis for a given research project."""
    try:
        _require_project(db, research_id)
        record = db.scalar(
            select(ResearcherHypothesis).where(ResearcherHypothesis.research_id == research_id)
        )
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        logger.exception("Database error while retrieving hypothesis for research_id=%s.", research_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve the hypothesis due to a database error.",
        ) from exc

    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No researcher-authored hypothesis has been saved for research project {research_id}.",
        )
    return ResearcherHypothesisResponse.model_validate(record)


@router.put(
    "/{research_id}/hypothesis",
    response_model=ResearcherHypothesisResponse,
    status_code=status.HTTP_200_OK,
    summary="Save or update a project's researcher-authored hypothesis",
)
def upsert_researcher_hypothesis(
    payload: ResearcherHypothesisUpsert,
    research_id: int = Path(..., gt=0, description="Positive integer ID of the research project."),
    db: Session = Depends(get_db),
) -> ResearcherHypothesisResponse:
    """Create or update the researcher-authored hypothesis for a research project.

    Always persists ``source='researcher_authored'`` and ``generated_by_ai=False``
    server-side so researcher input is never mislabeled as AI-generated.
    """
    try:
        _require_project(db, research_id)
        record = db.scalar(
            select(ResearcherHypothesis).where(ResearcherHypothesis.research_id == research_id)
        )
        now = _utc_now()
        if record is None:
            record = ResearcherHypothesis(
                research_id=research_id,
                research_hypothesis=payload.research_hypothesis,
                null_hypothesis=payload.null_hypothesis,
                alternative_hypothesis=payload.alternative_hypothesis,
                independent_variables=list(payload.independent_variables),
                dependent_variable=payload.dependent_variable,
                statistical_method=payload.statistical_method,
                rationale=payload.rationale,
                source="researcher_authored",
                generated_by_ai=False,
                researcher_confirmed=payload.researcher_confirmed,
                confirmed_at=now if payload.researcher_confirmed else None,
            )
            db.add(record)
        else:
            was_confirmed = bool(record.researcher_confirmed)
            record.research_hypothesis = payload.research_hypothesis
            record.null_hypothesis = payload.null_hypothesis
            record.alternative_hypothesis = payload.alternative_hypothesis
            record.independent_variables = list(payload.independent_variables)
            record.dependent_variable = payload.dependent_variable
            record.statistical_method = payload.statistical_method
            record.rationale = payload.rationale
            # Enforce provenance server-side on every update.
            record.source = "researcher_authored"
            record.generated_by_ai = False
            record.researcher_confirmed = payload.researcher_confirmed
            if payload.researcher_confirmed:
                record.confirmed_at = record.confirmed_at if was_confirmed and record.confirmed_at else now
            else:
                record.confirmed_at = None
            record.updated_at = now

        db.commit()
        db.refresh(record)
        return ResearcherHypothesisResponse.model_validate(record)
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("Database error while saving hypothesis for research_id=%s.", research_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to save the hypothesis due to a database error.",
        ) from exc
