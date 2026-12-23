# Database Design

Implemented with **SQLAlchemy 2.0 ORM** (`backend/app/database/models.py`). Default local engine is SQLite (`DATABASE_URL=sqlite:///./research_platform.db`); switching `DATABASE_URL` to PostgreSQL works without rewriting models.

## Entity-Relationship Diagram

```mermaid
erDiagram
    research_projects ||--o{ workflow_runs : has
    research_projects ||--o{ agent_executions : tracks
    research_projects ||--o{ research_papers : stores
    research_projects ||--o{ datasets : owns
    research_projects ||--o{ experimental_results : records
    research_projects ||--o{ visualizations : generates
    workflow_runs ||--o{ agent_executions : contains
    datasets ||--o{ data_cleaning_records : audits
    datasets ||--o{ experimental_results : feeds
    datasets ||--o{ visualizations : renders
```

## Tables

1. **`research_projects`**: `id`, `title`, `research_question`, `description`, `status` (indexed), `created_at`, `updated_at`.
2. **`workflow_runs`**: `id`, `research_id` (FK), `status`, `execution_mode`, `provider_used`, `quality_status`, `revision_count`, `max_revisions`, `state_snapshot` (JSON), `final_report_content` (Text), `errors` (JSON), `started_at`, `completed_at`.
3. **`agent_executions`**: `id`, `workflow_run_id` (FK), `research_id` (FK), `agent_name`, `status`, `execution_mode`, `provider_used`, `summary`, `output` (JSON), `error_message`, `execution_time`, `revision_count`, `executed_at`.
4. **`research_papers`**: `id`, `research_id` (FK), `paper_id`, `title`, `authors` (JSON), `abstract`, `publication_year`, `doi` (indexed), `source`, `source_url`, `venue`, `relevance_information` (JSON), `created_at`.
5. **`datasets`**: `id`, `research_id` (FK), `original_filename`, `stored_filename` (unique), `file_path`, `cleaned_file_path`, `file_size_bytes`, `row_count`, `column_count`, `columns` (JSON), `column_types` (JSON), `missing_values` (JSON), `duplicate_rows`, `created_at`.
6. **`data_cleaning_records`**: `id`, `dataset_id` (FK), `cleaning_summary` (JSON), `cleaned_file_path`, `created_at`.
7. **`experimental_results`**: `id`, `research_id` (FK), `dataset_id` (nullable FK), `analysis_type`, `results` (JSON), `created_at`.
8. **`visualizations`**: `id`, `research_id` (FK), `dataset_id` (nullable FK), `chart_type`, `title`, `chart_data` (JSON Plotly payload), `created_at`.
