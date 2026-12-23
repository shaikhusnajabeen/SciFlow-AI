"""FastAPI endpoints for descriptive stats, correlation, and OLS regression."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import Dataset, ExperimentalResult, Visualization
from app.schemas.phase3 import (
    CorrelationStatsRequest,
    DescriptiveStatsRequest,
    RegressionStatsRequest,
)
from app.services.dataset_service import DatasetValidationError, load_dataframe_from_path
from app.services.statistics_service import (
    StatisticalAnalysisError,
    compute_correlation_analysis,
    compute_descriptive_statistics,
    compute_ols_regression,
)
from app.services.visualization_service import (
    build_correlation_heatmap,
    build_descriptive_bar_chart,
    build_regression_diagnostics_chart,
    build_scatter_plot,
)

router = APIRouter(prefix="/datasets", tags=["Statistics"])


def _load_dataset_and_df(db: Session, dataset_id: int, use_cleaned: bool):
    dataset = db.get(Dataset, dataset_id)
    if dataset is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset with id {dataset_id} was not found.",
        )
    path = dataset.cleaned_file_path if (use_cleaned and dataset.cleaned_file_path) else dataset.file_path
    try:
        return dataset, load_dataframe_from_path(path)
    except DatasetValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post(
    "/{dataset_id}/statistics/descriptive",
    summary="Compute descriptive statistics for numeric columns",
)
def descriptive_statistics_endpoint(
    dataset_id: int = Path(..., gt=0),
    payload: DescriptiveStatsRequest | None = None,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    body = payload or DescriptiveStatsRequest()
    dataset, df = _load_dataset_and_df(db, dataset_id, body.use_cleaned)
    result = compute_descriptive_statistics(df, columns=body.columns)

    db.add(
        ExperimentalResult(
            research_id=dataset.research_id,
            dataset_id=dataset.id,
            analysis_type="descriptive_statistics",
            results=result,
        )
    )
    if result.get("columns_analyzed"):
        chart = build_descriptive_bar_chart(result)
        db.add(
            Visualization(
                research_id=dataset.research_id,
                dataset_id=dataset.id,
                chart_type=chart["chart_type"],
                title=chart["title"],
                chart_data=chart["chart_data"],
            )
        )
    db.commit()
    return result


@router.post(
    "/{dataset_id}/statistics/correlation",
    summary="Compute Pearson or Spearman correlation matrix and pairwise p-values",
)
def correlation_statistics_endpoint(
    dataset_id: int = Path(..., gt=0),
    payload: CorrelationStatsRequest | None = None,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    body = payload or CorrelationStatsRequest()
    dataset, df = _load_dataset_and_df(db, dataset_id, body.use_cleaned)
    try:
        result = compute_correlation_analysis(
            df,
            columns=body.columns,
            method=body.method,
            significance_level=body.significance_level,
        )
    except StatisticalAnalysisError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    db.add(
        ExperimentalResult(
            research_id=dataset.research_id,
            dataset_id=dataset.id,
            analysis_type=f"{result['method']}_correlation",
            results=result,
        )
    )
    heatmap = build_correlation_heatmap(result)
    db.add(
        Visualization(
            research_id=dataset.research_id,
            dataset_id=dataset.id,
            chart_type=heatmap["chart_type"],
            title=heatmap["title"],
            chart_data=heatmap["chart_data"],
        )
    )
    db.commit()
    return result


@router.post(
    "/{dataset_id}/statistics/regression",
    summary="Fit an OLS regression model with diagnostics using Statsmodels",
)
def ols_regression_endpoint(
    dataset_id: int = Path(..., gt=0),
    payload: RegressionStatsRequest = ...,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    dataset, df = _load_dataset_and_df(db, dataset_id, payload.use_cleaned)
    try:
        result = compute_ols_regression(
            df,
            dependent_variable=payload.dependent_variable,
            independent_variables=payload.independent_variables,
            missing_policy=payload.missing_policy,
            significance_level=payload.significance_level,
        )
    except StatisticalAnalysisError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    db.add(
        ExperimentalResult(
            research_id=dataset.research_id,
            dataset_id=dataset.id,
            analysis_type="ols_regression",
            results=result,
        )
    )
    diag_chart = build_regression_diagnostics_chart(result)
    db.add(
        Visualization(
            research_id=dataset.research_id,
            dataset_id=dataset.id,
            chart_type=diag_chart["chart_type"],
            title=diag_chart["title"],
            chart_data=diag_chart["chart_data"],
        )
    )
    if len(payload.independent_variables) == 1:
        x_col = payload.independent_variables[0]
        reg_line = {
            "intercept": result["coefficients"].get("const"),
            "slope": result["coefficients"].get(x_col),
        }
        scatter = build_scatter_plot(df, x_col, payload.dependent_variable, regression_line=reg_line)
        db.add(
            Visualization(
                research_id=dataset.research_id,
                dataset_id=dataset.id,
                chart_type=scatter["chart_type"],
                title=scatter["title"],
                chart_data=scatter["chart_data"],
            )
        )
    db.commit()
    return result
