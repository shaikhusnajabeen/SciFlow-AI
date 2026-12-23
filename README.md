# AI-Powered Scientific Research Automation and Multi-Agent Collaboration Platform

**Status:** Phase 5 Complete — Full-Stack, Tested, Security-Hardened, Dockerized & Documented (`backend v0.3.0`, `frontend Next.js 15`)

---

## 1. Project Overview
SciFlow AI automates the structured scientific research lifecycle using **seven specialized AI agents** orchestrated via **LangGraph**, paired with real scholarly APIs, secure CSV ingestion and cleaning, deterministic Python statistical computing, interactive **Plotly.js** charts, a live **React Flow** workflow canvas, and Server-Sent Events (**SSE**).

## 2. Problem Statement
Conducting rigorous research requires juggling separate tools for literature discovery, dataset validation, cleaning, statistical modeling, visualization, critical review, and reporting—slowing iteration and increasing risk of unreproducible or unsupported claims.

## 3. Project Objectives
- Coordinate seven specialized agents through a shared, bounded LangGraph workflow.
- Retrieve real paper metadata with DOI deduplication—never fabricating citations.
- Perform secure CSV upload, inspection, and auditable cleaning while preserving raw data.
- Execute real descriptive, correlation, and OLS regression statistics via Python libraries (never LLM arithmetic).
- Visualize workflows (React Flow) and results (Plotly.js) in a responsive Next.js dashboard.

## 4. Key Features
- Multi-provider LLM service (`Groq`, `OpenAI`, `Anthropic`) with retries, failover, secret redaction, and honest offline fallback.
- Real scholarly retrieval (`OpenAlex`, `Crossref`, `Semantic Scholar`).
- Secure CSV uploads (size limit, binary null-byte check, path-traversal guard, UUID filenames).
- Auditable Pandas/NumPy/scikit-learn cleaning (missing strategies, duplicates, safe coercion).
- Descriptive stats, Pearson/Spearman correlation, Statsmodels OLS regression + diagnostics.
- Bounded Critic revision loop preventing infinite execution.
- 14-section structured Markdown reports with download and print views.
- Live SSE workflow telemetry, Docker Compose stack, and security response headers.

## 5. Technology Stack
- **Frontend:** Next.js 15, React 19, TypeScript, Tailwind CSS v4, `@xyflow/react`, `plotly.js-dist-min`, Lucide React, SSE.
- **Backend:** Python 3.12+/3.13, FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2.0, LangGraph, LangChain, Groq/OpenAI/Anthropic SDKs, Pandas, NumPy, SciPy, Statsmodels, scikit-learn, Plotly, `httpx`.
- **Database:** SQLite (dev) / PostgreSQL-ready (prod).
- **Containerization:** Docker & Docker Compose.

## 6. System Architecture
See [docs/architecture.md](docs/architecture.md) for the three-tier architecture and Mermaid diagram.

## 7. Seven AI Agents
1. **Research Lead Agent** — Topic, objectives, task breakdown, execution plan.
2. **Literature Agent** — Search queries, real retrieval/synthesis, references.
3. **Data Agent** — CSV inspection, missing/duplicate detection, cleaning audit.
4. **Hypothesis Agent** — `H0`/`H1`, variables, statistical tests (honestly `skipped` offline).
5. **Experiment Agent** — Real Python statistical execution + Plotly charts.
6. **Critic Agent** — Rule-based + LLM quality checks & bounded revision routing.
7. **Report Agent** — 14-section report compiler flagging preliminary vs. completed state.

## 8. LangGraph Workflow
See [docs/agent-workflow.md](docs/agent-workflow.md) for the state machine and Mermaid flow diagram.

## 9. Literature Retrieval Process
OpenAlex (`abstract_inverted_index` reconstruction), Crossref (JATS markup stripping), and Semantic Scholar search with timeout/429 handling, normalized DOI/title deduplication, and title-weighted lexical relevance scoring.

## 10. Dataset Processing Process
Original CSVs are validated, stored under UUID filenames in `backend/uploads/`, and never overwritten. Cleaning runs explicitly with audit summaries persisted in `data_cleaning_records`.

## 11. Statistical Analysis Methods
- **Descriptive:** Count, mean, median, mode, min, max, range, variance, SD, Q1, Q3, IQR.
- **Correlation:** Pearson & Spearman matrices, p-values, cautious strength labels, causation disclaimer.
- **OLS Regression:** Coefficients, SE, t/p-values, 95% CI, `R²`, Adj. `R²`, Jarque-Bera, Durbin-Watson, Breusch-Pagan, condition number, and assumption warnings.

## 12. Frontend Functionality
Routes: `/`, `/projects`, `/research/new`, `/research/[id]`, `/literature`, `/datasets`, `/workflow`, `/analysis`, `/reports`, `/settings`.

## 13. Database Structure
8 SQLAlchemy tables documented with an ER diagram in [docs/database-design.md](docs/database-design.md).

## 14. Installation Instructions (Windows PowerShell)
```powershell
cd scientific-research-platform\backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env

cd ..\frontend
npm.cmd install
copy .env.example .env.local
```

## 15. Environment Variable Setup
- `frontend/.env.local`: `NEXT_PUBLIC_API_URL=http://localhost:8000`
- `backend/.env`: `DATABASE_URL`, `CORS_ORIGINS`, optional `GROQ_API_KEY` / `OPENAI_API_KEY` / `ANTHROPIC_API_KEY`, `LLM_PROVIDER`, `LLM_MODEL`, `MAX_UPLOAD_SIZE_MB`, `MAX_WORKFLOW_REVISIONS`, `LITERATURE_CONTACT_EMAIL`, `SEMANTIC_SCHOLAR_API_KEY`.
- Production template: `.env.production.example`.

## 16. Backend Startup Instructions
```powershell
cd scientific-research-platform\backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```
API Base: http://localhost:8000 · Swagger Docs: http://localhost:8000/docs

## 17. Frontend Startup Instructions
```powershell
cd scientific-research-platform\frontend
npm.cmd run dev
```
Dashboard: http://localhost:3000

## 18. Testing Instructions
```powershell
cd scientific-research-platform\backend
.\.venv\Scripts\python.exe -m pytest -v

cd ..\frontend
npm.cmd run type-check
npm.cmd run build
```
See [docs/testing-report.md](docs/testing-report.md) for actual recorded results.

## 19. Docker Instructions
```powershell
copy .env.production.example .env
docker compose up --build -d
```
See [docs/deployment-guide.md](docs/deployment-guide.md) (note: Docker was unavailable in the development environment, so container execution was not verified locally).

## 20. Deployment Instructions
Detailed Render/Railway/Vercel + PostgreSQL guidance is in [docs/deployment-guide.md](docs/deployment-guide.md).

## 21. API Documentation
Full endpoint reference in [docs/api-documentation.md](docs/api-documentation.md).

## 22. Additional Guides & Academic Pack
- [docs/user-guide.md](docs/user-guide.md)
- [docs/presentation-and-viva.md](docs/presentation-and-viva.md) (project explanation, demo script, 32 viva Q&As)

## 23. Known Limitations
- Upgrade `next@15.2.4` to a patched 15.x release (**CVE-2025-66478**).
- No user authentication / RBAC yet (single-workspace academic prototype).
- SQLite and local `uploads/` are intended for single-instance/local use; use PostgreSQL + object storage for multi-instance production.
- Local `.venv` currently reuses Anaconda's scientific packages (`include-system-site-packages = true`) due to an earlier DNS outage during `pip install`.
- Docker builds were not executed on this machine because `docker` is not installed.

## 24. Future Enhancements
- Authentication & multi-user workspaces, Alembic migrations, PDF report export, richer hypothesis editing UI, and cloud object storage for datasets.
