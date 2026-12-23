# Deployment Guide

## 1. Local Containerized Deployment (Docker Compose)

Files provided at repository root:
- `docker-compose.yml`
- `backend/Dockerfile` + `backend/.dockerignore` (non-root `appuser`, Python 3.12-slim, built-in healthcheck)
- `frontend/Dockerfile` + `frontend/.dockerignore` (3-stage standalone Next.js build, non-root `nextjs` user)
- `.env.production.example`

```powershell
copy .env.production.example .env
# Edit .env with your desired CORS_ORIGINS, LLM_PROVIDER, API key, etc.
docker compose up --build -d
docker compose ps
```

Persistent Docker volumes:
- `sciflow_db` → `/app/data` (SQLite file when `DATABASE_URL` uses SQLite)
- `sciflow_uploads` → `/app/uploads` (uploaded & cleaned CSV datasets)
- `sciflow_reports` → `/app/reports` (future exported artifacts)

> **Note:** Docker was not installed on the development machine where Phase 5 was authored, so container builds/runs must be executed once Docker Desktop is available.

## 2. Cloud Hosting Options

- **Backend (FastAPI):** Render, Railway, Fly.io, Google Cloud Run, or any Docker-capable host. Run `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
- **Frontend (Next.js):** Vercel, Netlify, or containerized Node (`node server.js`). Set `NEXT_PUBLIC_API_URL` to your deployed HTTPS backend URL at **build time**.

## 3. Production Database & Storage Considerations

- **SQLite limitation:** Local SQLite files do not scale across multiple container replicas and may reset on ephemeral cloud filesystems. For production, use managed **PostgreSQL** (`DATABASE_URL=postgresql+psycopg://USER:PASSWORD@HOST:5432/research_platform`) and add `psycopg[binary]` to `backend/requirements.txt`.
- **File storage limitation:** Local `uploads/` and `reports/` directories are ephemeral on serverless hosts. For multi-instance deployments, migrate CSV storage to S3 / Google Cloud Storage / Cloudflare R2.

## 4. Required Production Environment Variables

| Variable | Side | Purpose |
| :--- | :--- | :--- |
| `NEXT_PUBLIC_API_URL` | Frontend | Public HTTPS URL of FastAPI backend (no trailing slash) |
| `CORS_ORIGINS` | Backend | Exact comma-separated frontend origins allowed by CORS |
| `DATABASE_URL` | Backend | PostgreSQL connection URL (or SQLite path on persistent volume) |
| `LLM_PROVIDER` | Backend | `groq`, `openai`, or `anthropic` (blank = auto-detect / offline) |
| `LLM_MODEL` | Backend | Optional model override |
| `GROQ_API_KEY` / `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` | Backend | At least one key for LLM mode; never commit to Git |
| `LITERATURE_CONTACT_EMAIL` | Backend | Optional polite-pool email for OpenAlex & Crossref |
| `SEMANTIC_SCHOLAR_API_KEY` | Backend | Optional key for higher Semantic Scholar rate limits |
| `MAX_UPLOAD_SIZE_MB` | Backend | CSV upload cap (default `20`) |
| `MAX_WORKFLOW_REVISIONS` | Backend | Critic loop guardrail (default `2`) |
