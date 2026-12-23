"""Research project CRUD API endpoints (Phase 1 foundation)."""

import logging

from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.schemas.research import ResearchCreate, ResearchResponse
from app.services.research_service import (
    create_research_project,
    get_research_project_by_id,
    list_research_projects,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/research", tags=["Research"])


@router.post(
    "",
    response_model=ResearchResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new research project",
)
def create_research(
    payload: ResearchCreate,
    db: Session = Depends(get_db),
) -> ResearchResponse:
    """Validate and persist a new scientific research project."""
    try:
        project = create_research_project(db, payload)
        return ResearchResponse.model_validate(project)
    except SQLAlchemyError as exc:
        logger.exception("Database error while creating research project.")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to create research project due to a database error.",
        ) from exc


@router.get(
    "",
    response_model=list[ResearchResponse],
    summary="List all research projects",
)
def get_all_research(db: Session = Depends(get_db)) -> list[ResearchResponse]:
    """Retrieve all stored research projects ordered from newest to oldest."""
    try:
        projects = list_research_projects(db)
        return [ResearchResponse.model_validate(project) for project in projects]
    except SQLAlchemyError as exc:
        logger.exception("Database error while listing research projects.")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve research projects due to a database error.",
        ) from exc


@router.get(
    "/{research_id}",
    response_model=ResearchResponse,
    summary="Get a single research project",
)
def get_research_by_id(
    research_id: int = Path(..., gt=0, description="Positive integer ID of the research project."),
    db: Session = Depends(get_db),
) -> ResearchResponse:
    """Retrieve details for an individual research project."""
    try:
        project = get_research_project_by_id(db, research_id)
    except SQLAlchemyError as exc:
        logger.exception("Database error while fetching research project id=%s.", research_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve the requested research project due to a database error.",
        ) from exc

    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Research project with id {research_id} was not found.",
        )
    return ResearchResponse.model_validate(project)
