"""Pydantic request and response schemas for Phase 3 endpoints."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class LiteratureSearchRequest(BaseModel):
    query: str | None = Field(default=None, max_length=500, description="Optional override; defaults to project research_question.")
    sources: list[str] = Field(
        default_factory=lambda: ["openalex", "crossref", "semantic_scholar"],
        description="Sources to query (openalex, crossref, semantic_scholar).",
    )
    limit_per_source: int = Field(default=5, ge=1, le=20)
    max_results: int = Field(default=15, ge=1, le=50)


class ResearchPaperResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    research_id: int
    paper_id: str | None = None
    title: str
    authors: list[str] | None = None
    abstract: str | None = None
    publication_year: int | None = None
    doi: str | None = None
    source: str
    source_url: str | None = None
    venue: str | None = None
    relevance_information: dict[str, Any] | None = None
    created_at: datetime


class LiteratureSearchResponse(BaseModel):
    query: str
    search_terms: list[str]
    sources_queried: list[str]
    total_before_dedup: int
    duplicates_removed: int
    stored_count: int
    source_errors: dict[str, str] = Field(default_factory=dict)
    papers: list[ResearchPaperResponse]


class DatasetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    research_id: int
    original_filename: str
    stored_filename: str
    file_path: str
    cleaned_file_path: str | None = None
    file_size_bytes: int
    row_count: int
    column_count: int
    columns: list[str] | None = None
    column_types: dict[str, str] | None = None
    missing_values: dict[str, int] | None = None
    duplicate_rows: int
    created_at: datetime


class DatasetFilterRule(BaseModel):
    column: str
    op: str = Field(..., description="One of: eq, neq, gt, gte, lt, lte, contains")
    value: Any


class DatasetCleanRequest(BaseModel):
    missing_strategy: str = Field(
        default="none",
        description="One of: none, drop_rows, mean, median, mode, constant",
    )
    fill_value: Any = None
    remove_duplicates: bool = True
    convert_types: bool = True
    selected_columns: list[str] | None = None
    filters: list[DatasetFilterRule] | None = None
    normalize_columns: list[str] | None = None
    normalization_method: str = Field(default="standard", description="standard or minmax")
    encode_categorical_columns: list[str] | None = None
    encoding_method: str = Field(default="one_hot", description="one_hot or label")


class DatasetCleanResponse(BaseModel):
    dataset_id: int
    cleaned_file_path: str
    cleaning_summary: dict[str, Any]
    record_id: int


class DescriptiveStatsRequest(BaseModel):
    columns: list[str] | None = None
    use_cleaned: bool = True


class CorrelationStatsRequest(BaseModel):
    columns: list[str] | None = None
    method: str = Field(default="pearson", description="pearson or spearman")
    significance_level: float = Field(default=0.05, gt=0.0, lt=1.0)
    use_cleaned: bool = True


class RegressionStatsRequest(BaseModel):
    dependent_variable: str
    independent_variables: list[str] = Field(..., min_length=1)
    missing_policy: str = Field(default="drop", description="drop or raise")
    significance_level: float = Field(default=0.05, gt=0.0, lt=1.0)
    use_cleaned: bool = True


class ExperimentalRunRequest(BaseModel):
    dataset_id: int | None = None
    use_literature_api: bool = False
    significance_level: float = Field(default=0.05, gt=0.0, lt=1.0)
    max_revisions: int | None = Field(default=None, ge=0, le=5)


class ExperimentalResultResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    research_id: int
    dataset_id: int | None = None
    analysis_type: str
    results: dict[str, Any]
    created_at: datetime


class VisualizationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    research_id: int
    dataset_id: int | None = None
    chart_type: str
    title: str
    chart_data: dict[str, Any]
    created_at: datetime
