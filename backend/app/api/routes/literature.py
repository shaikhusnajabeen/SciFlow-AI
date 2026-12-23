"""FastAPI endpoints for real scientific literature retrieval and storage."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import ResearchPaper
from app.schemas.phase3 import (
    LiteratureSearchRequest,
    LiteratureSearchResponse,
    ResearchPaperResponse,
)
from app.services.literature_service import get_literature_service
from app.services.research_service import get_research_project_by_id

router = APIRouter(prefix="/research", tags=["Literature"])


@router.post(
    "/{research_id}/literature/search",
    response_model=LiteratureSearchResponse,
    summary="Search OpenAlex, Crossref, and Semantic Scholar for relevant papers",
)
def search_research_literature(
    research_id: int = Path(..., gt=0),
    payload: LiteratureSearchRequest | None = None,
    db: Session = Depends(get_db),
) -> LiteratureSearchResponse:
    project = get_research_project_by_id(db, research_id)
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Research project with id {research_id} was not found.",
        )

    body = payload or LiteratureSearchRequest()
    query = (body.query or project.research_question).strip()
    if not query:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="A non-empty search query is required.",
        )

    service = get_literature_service()
    result = service.search_papers(
        query,
        sources=body.sources,
        limit_per_source=body.limit_per_source,
        max_results=body.max_results,
    )

    # Deduplicate against papers already stored for this project (by DOI or normalized title).
    existing_papers = list(
        db.scalars(select(ResearchPaper).where(ResearchPaper.research_id == research_id)).all()
    )
    existing_dois = {p.doi.lower() for p in existing_papers if p.doi}
    existing_titles = {p.title.strip().lower() for p in existing_papers if p.title}

    stored_models: list[ResearchPaper] = []
    for item in result.get("papers") or []:
        doi_val = item.get("doi")
        title_val = str(item.get("title") or "").strip()
        if not title_val:
            continue
        if (doi_val and doi_val.lower() in existing_dois) or (title_val.lower() in existing_titles):
            continue
        model = ResearchPaper(
            research_id=research_id,
            paper_id=item.get("paper_id"),
            title=title_val,
            authors=item.get("authors") or [],
            abstract=item.get("abstract"),
            publication_year=item.get("publication_year"),
            doi=doi_val,
            source=str(item.get("source") or "unknown"),
            source_url=item.get("source_url"),
            venue=item.get("venue"),
            relevance_information=item.get("relevance_information"),
        )
        db.add(model)
        stored_models.append(model)
        if doi_val:
            existing_dois.add(doi_val.lower())
        existing_titles.add(title_val.lower())

    db.commit()
    for model in stored_models:
        db.refresh(model)

    return LiteratureSearchResponse(
        query=result["query"],
        search_terms=result["search_terms"],
        sources_queried=result["sources_queried"],
        total_before_dedup=result["total_before_dedup"],
        duplicates_removed=result["duplicates_removed"],
        stored_count=len(stored_models),
        source_errors=result["source_errors"],
        papers=[ResearchPaperResponse.model_validate(m) for m in stored_models],
    )


@router.get(
    "/{research_id}/literature",
    response_model=list[ResearchPaperResponse],
    summary="Retrieve stored scientific literature for a research project",
)
def get_research_literature(
    research_id: int = Path(..., gt=0),
    db: Session = Depends(get_db),
) -> list[ResearchPaperResponse]:
    project = get_research_project_by_id(db, research_id)
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Research project with id {research_id} was not found.",
        )

    stmt = (
        select(ResearchPaper)
        .where(ResearchPaper.research_id == research_id)
        .order_by(ResearchPaper.created_at.desc(), ResearchPaper.id.desc())
    )
    papers = list(db.scalars(stmt).all())
    return [ResearchPaperResponse.model_validate(p) for p in papers]
