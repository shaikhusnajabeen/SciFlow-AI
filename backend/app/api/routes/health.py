"""Health check API endpoint."""

from fastapi import APIRouter, status
from fastapi.responses import JSONResponse

from app.core.settings import settings
from app.database.connection import check_db_connection
from app.schemas.research import HealthResponse

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Check API and database health",
)
def health_check() -> HealthResponse | JSONResponse:
    """Return application metadata and database connectivity status."""
    db_connected = check_db_connection()
    payload = HealthResponse(
        status="ok" if db_connected else "degraded",
        app_name=settings.APP_NAME,
        version=settings.APP_VERSION,
        database="connected" if db_connected else "disconnected",
    )
    if not db_connected:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=payload.model_dump(),
        )
    return payload
