# Testing & Verification Report

## Automated Backend Tests (`pytest -v`)

Executed with:
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

**Result:** **32 passed, 5 warnings, 0 failures in 6.39s** (Python 3.13.9, pytest 8.4.2).

### Breakdown by Test File

#### Phase 1 — Foundation & Database (`tests/test_api.py` — 10 passed)
- `test_health_endpoint_ok`
- `test_health_endpoint_degraded_when_db_down`
- `test_database_connectivity_and_schema`
- `test_root_endpoint`
- `test_list_research_initially_empty`
- `test_create_and_retrieve_research_project`
- `test_list_research_returns_newest_first`
- `test_get_nonexistent_research_returns_404`
- `test_create_research_validation_errors`
- `test_get_research_invalid_id_returns_422`

#### Phase 2 — Seven AI Agents & LangGraph (`tests/test_phase2_agents.py` — 11 passed)
- `test_llm_service_no_provider_configured`
- `test_llm_service_failover_and_secret_redaction`
- `test_research_lead_offline_and_llm`
- `test_literature_agent_no_fabrication_and_retriever`
- `test_data_agent_pending_and_metadata_inspection`
- `test_hypothesis_and_experiment_agents_structured_outputs`
- `test_critic_agent_rejects_unsupported_claims_and_caps_revisions`
- `test_report_agent_contains_all_14_sections`
- `test_full_langgraph_workflow_offline_and_state_preservation`
- `test_full_langgraph_workflow_conditional_revision_loop_bounded`
- `test_phase2_api_endpoints_integration`

#### Phase 3 — Literature, Datasets, Statistics & Plotly (`tests/test_phase3.py` — 6 passed)
- `test_literature_service_parses_dedups_and_handles_missing_metadata`
- `test_literature_service_handles_api_failure_and_empty_results`
- `test_dataset_upload_validation_and_cleaning`
- `test_descriptive_correlation_and_ols_statistics`
- `test_plotly_visualizations_generation`
- `test_phase3_api_and_langgraph_end_to_end`

#### Phase 5 — E2E & Security (`tests/test_phase5_e2e_security.py` — 5 passed)
- `test_security_headers_and_no_secret_leak`
- `test_upload_security_rejects_binary_and_oversize_and_traversal`
- `test_sql_injection_strings_stored_safely`
- `test_failed_agent_node_terminates_safely`
- `test_full_e2e_physical_activity_and_sleep_quality`

### Warnings Recorded
5 expected `statsmodels` warnings triggered solely by the exact noiseless 6-row synthetic test line `y = 2x + 1` in `test_phase3.py` (`omni_normtest` `< 8` observations and zero residual divide-by-zero in moment calc). No application warnings or errors.

## Blocked / Skipped / Mocked Items
- **Paid LLM API calls (Groq / OpenAI / Anthropic):** Not executed live (no API keys configured); tested via mocked LangChain chat clients + live offline fallback mode.
- **Live external scholarly API calls (OpenAlex / Crossref / Semantic Scholar):** Mocked via `httpx.MockTransport` inside automated tests; live queries work when internet is reachable.
- **Docker container build/run:** Skipped because `docker` is not installed on this development machine.
- **Interactive browser DOM clicks / visual inspection:** Not automated; SSR HTTP `200` checks, TypeScript checks, and production build were executed.
