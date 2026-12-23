"""Database-backed operations for managing research projects."""

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database.models import ResearchProject, ResearchStatus
from app.schemas.research import ResearchCreate


def create_research_project(db: Session, payload: ResearchCreate) -> ResearchProject:
    """Persist and return a new research project."""
    project = ResearchProject(
        title=payload.title,
        research_question=payload.research_question,
        description=payload.description,
        status=ResearchStatus.ACTIVE.value,
    )
    try:
        db.add(project)
        db.commit()
        db.refresh(project)
        return project
    except SQLAlchemyError:
        db.rollback()
        raise


def list_research_projects(db: Session) -> list[ResearchProject]:
    """Return all research projects ordered from newest to oldest."""
    statement = select(ResearchProject).order_by(
        ResearchProject.created_at.desc(),
        ResearchProject.id.desc(),
    )
    return list(db.scalars(statement).all())


def get_research_project_by_id(db: Session, research_id: int) -> ResearchProject | None:
    """Return a single research project by ID, or None if not found."""
    return db.get(ResearchProject, research_id)
