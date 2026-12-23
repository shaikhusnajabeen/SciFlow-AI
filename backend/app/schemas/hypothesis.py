"""Pydantic schemas for researcher-authored hypotheses (Stage 1)."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ResearcherHypothesisUpsert(BaseModel):
    """Request payload for saving or updating a project's researcher-authored hypothesis."""

    model_config = ConfigDict(extra="forbid")

    research_hypothesis: str = Field(
        ...,
        min_length=5,
        max_length=2000,
        description="Concise testable research hypothesis authored by the researcher.",
    )
    null_hypothesis: str = Field(
        ...,
        min_length=5,
        max_length=2000,
        description="Explicit null hypothesis (H0).",
    )
    alternative_hypothesis: str = Field(
        ...,
        min_length=5,
        max_length=2000,
        description="Explicit alternative hypothesis (H1).",
    )
    independent_variables: list[str] = Field(
        ...,
        min_length=1,
        max_length=25,
        description="One or more predictor/independent variable names from the dataset.",
    )
    dependent_variable: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Single outcome/dependent variable name from the dataset.",
    )
    statistical_method: str = Field(
        ...,
        min_length=2,
        max_length=255,
        description="Planned statistical test or modeling method (e.g., OLS regression, Spearman correlation).",
    )
    rationale: str = Field(
        ...,
        min_length=10,
        max_length=4000,
        description="Scientific and methodological reasoning behind the proposed hypotheses.",
    )
    researcher_confirmed: bool = Field(
        ...,
        description="Explicit confirmation status indicating whether the researcher approved this hypothesis.",
    )

    @field_validator(
        "research_hypothesis",
        "null_hypothesis",
        "alternative_hypothesis",
        "dependent_variable",
        "statistical_method",
        "rationale",
        mode="before",
    )
    @classmethod
    def strip_text_fields(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("independent_variables", mode="before")
    @classmethod
    def clean_independent_variables(cls, value: object) -> object:
        if not isinstance(value, list):
            return value
        seen: set[str] = set()
        cleaned: list[str] = []
        for item in value:
            if not isinstance(item, str):
                return value
            trimmed = item.strip()
            if not trimmed:
                raise ValueError("Independent variable names must not be empty or whitespace-only.")
            key = trimmed.lower()
            if key in seen:
                continue
            seen.add(key)
            cleaned.append(trimmed)
        return cleaned

    @model_validator(mode="after")
    def validate_variable_disjointness(self) -> ResearcherHypothesisUpsert:
        dep_lower = self.dependent_variable.lower()
        if any(var.lower() == dep_lower for var in self.independent_variables):
            raise ValueError("dependent_variable must not also be listed in independent_variables.")
        return self


class ResearcherHypothesisResponse(BaseModel):
    """Serialized representation of a saved researcher-authored hypothesis."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    research_id: int
    research_hypothesis: str
    null_hypothesis: str
    alternative_hypothesis: str
    independent_variables: list[str]
    dependent_variable: str
    statistical_method: str
    rationale: str
    source: str
    generated_by_ai: bool
    researcher_confirmed: bool
    confirmed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
