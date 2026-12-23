# Development Plan

## Phase 1 — Foundation and System Architecture (Current)
- [x] Verify local development environment (Python, Node.js, npm, Git).
- [x] Establish modular backend, frontend, docs, uploads, reports, and tests layout.
- [x] Build FastAPI application with CORS, lifespan initialization, and versioned metadata.
- [x] Implement SQLAlchemy 2.0 SQLite persistence with PostgreSQL-ready configuration (`research_projects`).
- [x] Implement `GET /api/health`, `POST /api/research`, `GET /api/research`, `GET /api/research/{research_id}`.
- [x] Build Next.js + TypeScript + Tailwind CSS dashboard connected to FastAPI via `NEXT_PUBLIC_API_URL`.
- [x] Provide honest future-phase navigation placeholders (no fake data or non-functional buttons).
- [x] Write and execute backend automated tests and verify frontend production build.

## Phase 2 — Multi-Agent Core & Workflow Orchestration
- Implement the seven specialized agents under `backend/app/agents/`:
  1. Research Lead Agent
  2. Literature Agent
  3. Data Agent
  4. Hypothesis Agent
  5. Experiment Agent
  6. Critic Agent
  7. Report Agent
- Implement LangGraph state machine under `backend/app/workflow/`.
- Add configurable LLM provider factory supporting Groq, OpenAI, and Anthropic.
- Build interactive workflow graph visualization in the frontend using `@xyflow/react`.

## Phase 3 — Literature Review & Knowledge Pipeline
- Integrate academic search providers (e.g., arXiv, Semantic Scholar, PubMed).
- Add citation tracking, paper summarization, and structured literature review storage.

## Phase 4 — Dataset Ingestion & Automated EDA
- Enable dataset uploads to `backend/uploads/` with validation and metadata persistence.
- Implement automated descriptive statistics, missing-value profiling, and visualization endpoints.

## Phase 5 — Hypothesis, Experiments & Critic Loop
- Generate testable hypotheses linked to literature and dataset findings.
- Run reproducible statistical experiments with logged metrics and artifacts.
- Introduce automated Critic Agent review loops for methodology quality checks.

## Phase 6 — Report Synthesis & Production Hardening
- Generate structured scientific reports saved to `backend/reports/` (Markdown/PDF).
- Migrate database to PostgreSQL and add Alembic migrations.
- Add authentication, rate limiting, structured logging, CI checks, and Docker Compose orchestration.
