# API Documentation

Base URL (local): `http://localhost:8000`
Interactive OpenAPI Docs: `http://localhost:8000/docs`

## System & Dashboard
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/` | Root metadata + links to `/docs` and `/api/health` |
| `GET` | `/api/health` | Application name, version (`0.3.0`), overall status, and DB connectivity (`200` / `503`) |
| `GET` | `/api/dashboard/summary` | Real SQLite counts (projects, papers, datasets, experiments, reports, workflows), recent agent executions & workflows |
| `GET` | `/api/settings/status` | Non-secret config status (DB dialect, LLM mode/priority, upload/revision limits, literature sources) |

## Research Projects
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/research` | Create project (`title`, `research_question`, `description`) -> `201` |
| `GET` | `/api/research` | List all research projects (newest first) |
| `GET` | `/api/research/{research_id}` | Fetch single project (`404` missing, `422` invalid ID) |

## Multi-Agent Workflow & SSE
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/research/{research_id}/run` | Queue 7-agent LangGraph workflow via `BackgroundTasks` -> `202` |
| `GET` | `/api/research/{research_id}/agents` | List per-agent execution records & outputs for latest run |
| `GET` | `/api/research/{research_id}/workflow` | Latest workflow metadata, agent status map, LLM status, report preview |
| `GET` | `/api/research/{research_id}/agent-logs` | Ordered execution logs & errors |
| `GET` | `/api/research/{research_id}/workflow/stream` | Server-Sent Events (`text/event-stream`) emitting `workflow_update` and `complete` |
| `GET` | `/api/research/{research_id}/report/download` | Download latest generated report as `.md` attachment |

## Scientific Literature
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/research/{research_id}/literature/search` | Search OpenAlex, Crossref, Semantic Scholar; dedup & store papers |
| `GET` | `/api/research/{research_id}/literature` | List stored papers for project |

## Datasets & Cleaning
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/research/{research_id}/datasets/upload` | Multipart CSV upload with validation, size limit, binary check, UUID storage -> `201` |
| `GET` | `/api/research/{research_id}/datasets` | List uploaded datasets for project |
| `GET` | `/api/datasets/{dataset_id}/preview` | Preview metadata + sample rows (`?rows=20&use_cleaned=false`) |
| `POST` | `/api/datasets/{dataset_id}/clean` | Execute explicit cleaning pass & save separate CSV + audit record |

## Statistics, Experiments & Visualizations
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/datasets/{dataset_id}/statistics/descriptive` | Mean, median, mode, min, max, range, variance, SD, Q1, Q3, IQR + bar chart |
| `POST` | `/api/datasets/{dataset_id}/statistics/correlation` | Pearson or Spearman matrix, p-values, causation disclaimer + heatmap |
| `POST` | `/api/datasets/{dataset_id}/statistics/regression` | Statsmodels OLS regression, CIs, diagnostics, warnings + residual/scatter charts |
| `POST` | `/api/research/{research_id}/experiments/run` | Execute full 7-agent pipeline using real uploaded CSV & stored papers |
| `GET` | `/api/research/{research_id}/experiments` | List stored experimental/statistical result records |
| `GET` | `/api/research/{research_id}/visualizations` | List JSON-compatible Plotly chart records |
