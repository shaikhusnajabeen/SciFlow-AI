"""Schemas for health checks and research project API endpoints."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class HealthResponse(BaseModel):
    """Response payload for ``GET /api/health``."""

    status: str = Field(..., description="Overall service status (ok or degraded).")
    app_name: str = Field(..., description="Configured application name.")
    version: str = Field(..., description="Current API version.")
    database: str = Field(..., description="Database connectivity status.")


class ResearchCreate(BaseModel):
    """Request payload for creating a new research project."""

    title: str = Field(..., min_length=3, max_length=200, description="Concise project title.")
    research_question: str = Field(
        ...,
        min_length=10,
        max_length=2000,
        description="Core scientific question to investigate.",
    )
    description: str = Field(
        ...,
        min_length=10,
        max_length=5000,
        description="Background context, scope, and objectives of the research.",
    )

    @field_validator("title", "research_question", "description", mode="before")
    @classmethod
    def strip_whitespace(cls, value: object) -> object:
        """Trim surrounding whitespace before length validation."""
        if isinstance(value, str):
            return value.strip()
        return value


class ResearchResponse(BaseModel):
    """Serialized representation of a persisted research project."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    research_question: str
    description: str
    status: str
    created_at: datetime
    updated_at: datetime
