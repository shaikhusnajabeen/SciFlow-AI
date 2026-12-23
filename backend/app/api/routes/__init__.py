"""HTTP route modules."""

from app.api.routes.agents import router as agents_router
from app.api.routes.dashboard import router as dashboard_router
from app.api.routes.experiments import router as experiments_router
from app.api.routes.health import router as health_router
from app.api.routes.hypothesis import router as hypothesis_router
from app.api.routes.literature import router as literature_router
from app.api.routes.research import router as research_router
from app.api.routes.statistics import router as statistics_router
from app.api.routes.upload import router as upload_router

__all__ = [
    "agents_router",
    "dashboard_router",
    "experiments_router",
    "health_router",
    "hypothesis_router",
    "literature_router",
    "research_router",
    "statistics_router",
    "upload_router",
]
