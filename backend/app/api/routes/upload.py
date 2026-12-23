"""FastAPI endpoints for secure CSV upload, preview, and cleaning."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Path, Query, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import DataCleaningRecord, Dataset
from app.schemas.phase3 import (
    DatasetCleanRequest,
    DatasetCleanResponse,
    DatasetResponse,
)
from app.services.dataset_service import (
    DatasetValidationError,
    clean_and_save_dataset,
    load_dataframe_from_path,
    preview_dataframe,
    save_uploaded_csv,
)
from app.services.research_service import get_research_project_by_id

router = APIRouter(tags=["Datasets"])


@router.post(
    "/research/{research_id}/datasets/upload",
    response_model=DatasetResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload and validate a CSV dataset",
)
async def upload_csv_dataset(
    research_id: int = Path(..., gt=0),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> DatasetResponse:
    project = get_research_project_by_id(db, research_id)
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Research project with id {research_id} was not found.",
        )

    content = await file.read()
    try:
        saved = save_uploaded_csv(
            research_id=research_id,
            original_filename=file.filename or "dataset.csv",
            content_bytes=content,
        )
    except DatasetValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    record = Dataset(
        research_id=research_id,
        original_filename=saved["original_filename"],
        stored_filename=saved["stored_filename"],
        file_path=saved["file_path"],
        file_size_bytes=saved["file_size_bytes"],
        row_count=saved["row_count"],
        column_count=saved["column_count"],
        columns=saved["columns"],
        column_types=saved["column_types"],
        missing_values=saved["missing_values"],
        duplicate_rows=saved["duplicate_rows"],
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return DatasetResponse.model_validate(record)


@router.get(
    "/research/{research_id}/datasets",
    response_model=list[DatasetResponse],
    summary="List uploaded datasets for a research project",
)
def list_research_datasets(
    research_id: int = Path(..., gt=0),
    db: Session = Depends(get_db),
) -> list[DatasetResponse]:
    project = get_research_project_by_id(db, research_id)
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Research project with id {research_id} was not found.",
        )
    stmt = (
        select(Dataset)
        .where(Dataset.research_id == research_id)
        .order_by(Dataset.created_at.desc(), Dataset.id.desc())
    )
    return [DatasetResponse.model_validate(d) for d in db.scalars(stmt).all()]


@router.get(
    "/datasets/{dataset_id}/preview",
    summary="Preview dataset metadata and sample rows",
)
def get_dataset_preview(
    dataset_id: int = Path(..., gt=0),
    rows: int = Query(default=20, ge=1, le=100),
    use_cleaned: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    dataset = db.get(Dataset, dataset_id)
    if dataset is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset with id {dataset_id} was not found.",
        )
    target_path = (
        dataset.cleaned_file_path
        if (use_cleaned and dataset.cleaned_file_path)
        else dataset.file_path
    )
    try:
        df = load_dataframe_from_path(target_path)
        preview = preview_dataframe(df, max_rows=rows)
    except DatasetValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return {
        "dataset_id": dataset.id,
        "research_id": dataset.research_id,
        "original_filename": dataset.original_filename,
        "showing_cleaned": bool(use_cleaned and dataset.cleaned_file_path),
        **preview,
    }


@router.post(
    "/datasets/{dataset_id}/clean",
    response_model=DatasetCleanResponse,
    summary="Clean and preprocess a CSV dataset while preserving the raw original",
)
def clean_dataset_endpoint(
    dataset_id: int = Path(..., gt=0),
    payload: DatasetCleanRequest | None = None,
    db: Session = Depends(get_db),
) -> DatasetCleanResponse:
    dataset = db.get(Dataset, dataset_id)
    if dataset is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset with id {dataset_id} was not found.",
        )
    body = payload or DatasetCleanRequest()
    try:
        clean_res = clean_and_save_dataset(
            original_file_path=dataset.file_path,
            dataset_id=dataset.id,
            missing_strategy=body.missing_strategy,
            fill_value=body.fill_value,
            remove_duplicates=body.remove_duplicates,
            convert_types=body.convert_types,
            selected_columns=body.selected_columns,
            filters=[f.model_dump() for f in body.filters] if body.filters else None,
            normalize_columns=body.normalize_columns,
            normalization_method=body.normalization_method,
            encode_categorical_columns=body.encode_categorical_columns,
            encoding_method=body.encoding_method,
        )
    except DatasetValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    dataset.cleaned_file_path = clean_res["cleaned_file_path"]
    record = DataCleaningRecord(
        dataset_id=dataset.id,
        cleaning_summary=clean_res["cleaning_summary"],
        cleaned_file_path=clean_res["cleaned_file_path"],
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    return DatasetCleanResponse(
        dataset_id=dataset.id,
        cleaned_file_path=clean_res["cleaned_file_path"],
        cleaning_summary=clean_res["cleaning_summary"],
        record_id=record.id,
    )
