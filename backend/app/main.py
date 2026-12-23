"""FastAPI application entry point for the Scientific Research Automation Platform."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
import logging
from pathlib import Path

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import (
    agents_router,
    dashboard_router,
    experiments_router,
    health_router,
    hypothesis_router,
    literature_router,
    research_router,
    statistics_router,
    upload_router,
)
from app.core.settings import settings
from app.database.connection import init_db

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Initialize required storage directories and database tables on startup."""
    Path(settings.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
    Path(settings.REPORT_DIR).mkdir(parents=True, exist_ok=True)
    init_db()
    logger.info("Startup complete for %s v%s", settings.APP_NAME, settings.APP_VERSION)
    yield
    logger.info("Shutting down %s", settings.APP_NAME)


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    application = FastAPI(
        title=settings.APP_NAME,
        description=settings.APP_DESCRIPTION,
        version=settings.APP_VERSION,
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "Accept"],
    )

    @application.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        if request.url.path.startswith(settings.API_PREFIX) and "text/event-stream" not in response.headers.get("content-type", ""):
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    @application.exception_handler(Exception)
    async def unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled server error: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "An unexpected internal server error occurred."},
        )

    @application.get("/", tags=["Root"], summary="Platform API metadata")
    def root() -> dict[str, str]:
        return {
            "app_name": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "docs": "/docs",
            "health": f"{settings.API_PREFIX}/health",
        }

    application.include_router(health_router, prefix=settings.API_PREFIX)
    application.include_router(dashboard_router, prefix=settings.API_PREFIX)
    application.include_router(research_router, prefix=settings.API_PREFIX)
    application.include_router(hypothesis_router, prefix=settings.API_PREFIX)
    application.include_router(agents_router, prefix=settings.API_PREFIX)
    application.include_router(literature_router, prefix=settings.API_PREFIX)
    application.include_router(upload_router, prefix=settings.API_PREFIX)
    application.include_router(statistics_router, prefix=settings.API_PREFIX)
    application.include_router(experiments_router, prefix=settings.API_PREFIX)

    return application


app = create_app()
