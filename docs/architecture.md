# System Architecture

This document reflects the **actual implemented Phase 1–5 architecture** of the AI-Powered Scientific Research Automation and Multi-Agent Collaboration Platform (`v0.3.0`).

## Three-Tier Overview

1. **Presentation Layer (`frontend/`)**
   - Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS v4, Lucide React.
   - Interactive 7-agent workflow graph via **React Flow (`@xyflow/react`)**.
   - Interactive scientific visualizations via **Plotly.js (`plotly.js-dist-min`)**.
   - Live workflow telemetry via **Server-Sent Events (SSE)** (`EventSource`).
   - Centralized typed HTTP client in `frontend/services/api.ts` configured via `NEXT_PUBLIC_API_URL`.

2. **Application Layer (`backend/app/`)**
   - FastAPI + Uvicorn + Pydantic v2 + `pydantic-settings`.
   - Security middleware (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Cache-Control: no-store` on API responses) and explicit CORS methods/headers.
   - Route modules: `health`, `dashboard`, `research`, `agents`, `literature`, `upload`, `statistics`, `experiments`.
   - Service layer: `research_service`, `llm_service` (Groq / OpenAI / Anthropic with failover & secret redaction), `literature_service` (OpenAlex / Crossref / Semantic Scholar), `dataset_service` (secure CSV validation & Pandas/NumPy/scikit-learn cleaning), `statistics_service` (SciPy / Statsmodels), `visualization_service` (Plotly JSON).
   - Multi-agent layer: 7 specialized agents coordinated by a bounded **LangGraph `StateGraph`** (`workflow/graph.py`).

3. **Data & Artifact Layer (`backend/app/database/`, `uploads/`, `reports/`)**
   - SQLAlchemy 2.0 ORM supporting SQLite (development/local) and PostgreSQL (production via `DATABASE_URL`).
   - 8 persistent tables: `research_projects`, `workflow_runs`, `agent_executions`, `research_papers`, `datasets`, `data_cleaning_records`, `experimental_results`, `visualizations`.
   - Raw CSV files are preserved untouched under `uploads/` using UUID filenames; cleaned CSVs are written separately.

## Architecture Diagram

```mermaid
flowchart TB
    subgraph Client["Presentation Layer (Next.js 15 + React 19 + TypeScript)"]
        UI["Dashboard / Projects / Literature / Datasets / Reports / Settings"]
        RF["React Flow (@xyflow/react) 7-Agent Graph"]
        PL["Plotly.js Interactive Charts"]
        API["Typed API Client (services/api.ts) + SSE EventSource"]
        UI --> API
        RF --> API
        PL --> API
    end

    subgraph Backend["Application Layer (FastAPI + LangGraph)"]
        SEC["Security Headers + CORS Middleware"]
        ROUTES["REST + SSE Routers (/api/*)"]
        LG["LangGraph StateGraph (7 Agents + Bounded Revision Loop)"]
        LLM["LLMService (Groq / OpenAI / Anthropic + Offline Fallback)"]
        LIT["LiteratureService (OpenAlex / Crossref / Semantic Scholar)"]
        DS["DatasetService (CSV Validation + Pandas/sklearn Cleaning)"]
        STAT["StatisticsService (SciPy + Statsmodels OLS)"]
        VIZ["VisualizationService (Plotly JSON)"]

        SEC --> ROUTES
        ROUTES --> LG
        ROUTES --> LIT
        ROUTES --> DS
        ROUTES --> STAT
        STAT --> VIZ
        LG --> LLM
        LG --> LIT
        LG --> DS
        LG --> STAT
        LG --> VIZ
    end

    subgraph Storage["Data Layer (SQLAlchemy 2.0)"]
        DB[("SQLite (Dev) / PostgreSQL (Prod)")]
        FILES["uploads/ (Raw & Cleaned CSVs) & reports/"]
    end

    API -- "HTTP JSON / Multipart / SSE" --> SEC
    ROUTES --> DB
    DS --> FILES
    LIT -. "HTTPS REST" .-> EXT_LIT["OpenAlex / Crossref / Semantic Scholar"]
    LLM -. "HTTPS REST" .-> EXT_LLM["Groq / OpenAI / Anthropic APIs"]
```
