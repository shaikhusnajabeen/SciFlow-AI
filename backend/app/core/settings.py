"""Environment-driven configuration using Pydantic Settings."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables and ``.env``."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    APP_NAME: str = "Scientific Research Automation Platform"
    APP_VERSION: str = "0.3.0"
    APP_DESCRIPTION: str = (
        "Phase 3 backend featuring real scientific literature retrieval (OpenAlex, "
        "Crossref, Semantic Scholar), secure CSV dataset uploads & cleaning, SciPy/Statsmodels "
        "statistical analysis, Plotly visualizations, and integrated 7-agent LangGraph orchestration."
    )
    ENVIRONMENT: str = "development"
    API_PREFIX: str = "/api"

    # Database configuration — defaults to local SQLite; swap for PostgreSQL in production.
    DATABASE_URL: str = "sqlite:///./research_platform.db"

    # Comma-separated CORS origins for frontend clients.
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Local artifact directories reserved for datasets and generated reports.
    UPLOAD_DIR: str = "uploads"
    REPORT_DIR: str = "reports"

    # Phase 3 upload & scientific literature settings.
    MAX_UPLOAD_SIZE_MB: int = 20
    LITERATURE_TIMEOUT_SECONDS: float = 15.0
    LITERATURE_MAX_RESULTS_PER_SOURCE: int = 5
    LITERATURE_CONTACT_EMAIL: str = ""
    SEMANTIC_SCHOLAR_API_KEY: str | None = None
    DEFAULT_SIGNIFICANCE_LEVEL: float = 0.05

    # LLM provider configuration (at least one provider key is sufficient).
    LLM_PROVIDER: str = ""
    LLM_MODEL: str = ""
    LLM_TIMEOUT_SECONDS: float = 30.0
    LLM_MAX_RETRIES: int = 2
    LLM_TEMPERATURE: float = 0.2

    # Multi-agent workflow guardrails.
    MAX_WORKFLOW_REVISIONS: int = 2

    # Provider API keys (never hardcode real secrets).
    GROQ_API_KEY: str | None = None
    OPENAI_API_KEY: str | None = None
    ANTHROPIC_API_KEY: str | None = None

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse comma-separated CORS origins into a clean list."""
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def is_sqlite(self) -> bool:
        """Return True when the configured database URL targets SQLite."""
        return self.DATABASE_URL.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()


settings = get_settings()
