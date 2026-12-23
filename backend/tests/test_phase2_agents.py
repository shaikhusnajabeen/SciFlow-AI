"""Comprehensive Phase 2 tests: 7 agents, LLMService, LangGraph workflow, and API routes."""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.orm import sessionmaker

from app.agents import (
    REQUIRED_REPORT_SECTIONS,
    LiteratureRetriever,
    run_critic_agent,
    run_data_agent,
    run_experiment_agent,
    run_hypothesis_agent,
    run_literature_agent,
    run_report_agent,
    run_research_lead,
)
from app.api.routes import agents as agents_route
from app.core.settings import Settings
from app.services.llm_service import (
    LLMProviderError,
    LLMService,
    NoLLMProviderConfiguredError,
)
from app.workflow.graph import execute_research_workflow, route_after_critic
from app.workflow.state import AgentStatus, create_initial_state


class FakeChatClient:
    """Simple LangChain-compatible fake chat model returning queued responses or raising."""

    def __init__(self, handler):
        self._handler = handler

    def invoke(self, messages):
        result = self._handler(messages)
        if isinstance(result, Exception):
            raise result
        return SimpleNamespace(content=result)


class StubRetriever(LiteratureRetriever):
    """Deterministic stub retriever returning verified mock paper metadata."""

    def __init__(self, papers: list[dict[str, Any]]):
        self._papers = papers

    def search(self, queries: list[str], limit: int = 5) -> list[dict[str, Any]]:
        return self._papers[:limit]


def _make_base_state(**overrides) -> dict[str, Any]:
    state = create_initial_state(
        research_id=1,
        research_title="Impact of Sleep Duration on Cognitive Performance",
        research_question="How does nightly sleep duration affect working memory accuracy in adults?",
        research_description="Analyze observational sleep and working memory datasets to assess linear and non-linear associations.",
        max_revisions=2,
    )
    state.update(overrides)
    return state


def _make_mock_llm_service(route_map: dict[str, Any], providers: dict[str, str] | None = None) -> LLMService:
    """Build an LLMService wired to fake responses keyed by prompt marker."""
    creds = providers or {"GROQ_API_KEY": "gsk_test_fake_secret_key_12345"}
    cfg = Settings(
        LLM_PROVIDER="groq" if "GROQ_API_KEY" in creds else "openai",
        LLM_MAX_RETRIES=0,
        LLM_TIMEOUT_SECONDS=5.0,
        **creds,
    )

    def factory(provider, model, api_key, timeout, temperature):
        def handler(messages):
            system_text = messages[0].content
            user_text = messages[1].content
            for marker, payload in route_map.items():
                if marker in system_text or marker in user_text:
                    if callable(payload):
                        val = payload(provider, system_text, user_text)
                    else:
                        val = payload
                    if isinstance(val, Exception):
                        raise val
                    return json.dumps(val) if isinstance(val, dict) else str(val)
            raise RuntimeError(f"Unmatched mock prompt: {system_text[:60]}")

        return FakeChatClient(handler)

    return LLMService(app_settings=cfg, client_factory=factory)


def test_llm_service_no_provider_configured() -> None:
    cfg = Settings(GROQ_API_KEY="", OPENAI_API_KEY="", ANTHROPIC_API_KEY="")
    svc = LLMService(app_settings=cfg)
    assert svc.is_configured() is False
    with pytest.raises(NoLLMProviderConfiguredError):
        svc.generate_text("system", "hello")


def test_llm_service_failover_and_secret_redaction() -> None:
    secret_groq = "gsk_super_secret_token_999999"
    cfg = Settings(
        LLM_PROVIDER="groq",
        LLM_MAX_RETRIES=0,
        GROQ_API_KEY=secret_groq,
        OPENAI_API_KEY="sk_backup_token_888888",
    )

    def factory(provider, model, api_key, timeout, temperature):
        if provider == "groq":
            return FakeChatClient(lambda _m: RuntimeError(f"Rate limit 429 using {secret_groq}"))
        return FakeChatClient(lambda _m: "Backup provider succeeded.")

    svc = LLMService(app_settings=cfg, client_factory=factory)
    assert svc.get_configured_providers() == ["groq", "openai"]
    response = svc.generate_text("system", "prompt")
    assert response.provider == "openai"
    assert response.content == "Backup provider succeeded."

    # Verify all-fail raises LLMProviderError with redacted secret.
    def all_fail_factory(provider, model, api_key, timeout, temperature):
        return FakeChatClient(lambda _m: RuntimeError(f"Failure with key {secret_groq}"))

    fail_svc = LLMService(app_settings=cfg, client_factory=all_fail_factory)
    with pytest.raises(LLMProviderError) as exc_info:
        fail_svc.generate_text("system", "prompt")
    assert secret_groq not in str(exc_info.value)
    assert "[REDACTED]" in str(exc_info.value)


def test_research_lead_offline_and_llm() -> None:
    state = _make_base_state()
    offline_update = run_research_lead(state, llm_service=LLMService(Settings(GROQ_API_KEY="", OPENAI_API_KEY="", ANTHROPIC_API_KEY="")))
    assert offline_update["research_topic"]
    assert len(offline_update["research_objectives"]) >= 4
    assert len(offline_update["execution_plan"]) == 6
    assert offline_update["agent_status"]["research_lead"] == AgentStatus.COMPLETED.value

    mock_llm = _make_mock_llm_service(
        {
            "Research Lead Agent": {
                "research_topic": "Sleep & Working Memory",
                "research_objectives": ["Quantify association", "Control confounders"],
                "execution_plan": [
                    {"step": 1, "agent": "literature_agent", "objective": "Search studies", "depends_on": ["research_lead"]}
                ],
                "assigned_tasks": {"literature_agent": "Search studies"},
                "research_status": "planned",
            }
        }
    )
    llm_update = run_research_lead(_make_base_state(), llm_service=mock_llm)
    assert llm_update["research_topic"] == "Sleep & Working Memory"
    assert llm_update["provider_used"] == "groq"
    assert llm_update["execution_mode"] == "llm"


def test_literature_agent_no_fabrication_and_retriever() -> None:
    empty_state = _make_base_state()
    empty_update = run_literature_agent(empty_state)
    assert empty_update["literature_results"] == []
    assert empty_update["literature_references"] == []
    assert "pending" in empty_update["literature_summary"].lower()
    assert len(empty_update["literature_search_queries"]) >= 1

    real_papers = [
        {
            "title": "Sample Provided Paper",
            "authors": ["A. Researcher"],
            "year": 2024,
            "source": "example_db",
            "abstract": "Investigates sleep duration and memory scores.",
        }
    ]
    update = run_literature_agent(empty_state, retriever=StubRetriever(real_papers))
    assert len(update["literature_results"]) == 1
    assert update["literature_references"][0]["title"] == "Sample Provided Paper"


def test_data_agent_pending_and_metadata_inspection() -> None:
    pending = run_data_agent(_make_base_state())
    assert pending["dataset_information"]["available"] is False
    assert pending["dataset_information"]["dataset_status"] == "pending_upload"

    with_meta = _make_base_state(
        supplied_dataset={
            "name": "sleep_study.csv",
            "row_count": 250,
            "columns": ["participant_id", "sleep_duration_hours", "working_memory_score", "age"],
            "column_types": {
                "participant_id": "int",
                "sleep_duration_hours": "float",
                "working_memory_score": "float",
                "age": "int",
            },
            "missing_values": {"sleep_duration_hours": 4, "working_memory_score": 0},
            "duplicate_rows": 2,
        }
    )
    inspected = run_data_agent(with_meta)
    info = inspected["dataset_information"]
    assert info["available"] is True
    assert info["row_count"] == 250
    assert "sleep_duration_hours" in info["relevant_variables"]
    assert any("missing" in obs.lower() for obs in info["data_quality_observations"])
    assert any("duplicate" in obs.lower() for obs in info["data_quality_observations"])


def test_hypothesis_and_experiment_agents_structured_outputs() -> None:
    # Offline mode honestly skips LLM hypothesis generation.
    offline_llm = LLMService(Settings(GROQ_API_KEY="", OPENAI_API_KEY="", ANTHROPIC_API_KEY=""))
    h_off = run_hypothesis_agent(_make_base_state(), llm_service=offline_llm)
    assert h_off["agent_status"]["hypothesis_agent"] == AgentStatus.SKIPPED.value
    assert h_off["hypothesis_details"]["validation_status"] == "unvalidated_pending_experiment"

    mock_llm = _make_mock_llm_service(
        {
            "Hypothesis Agent": {
                "research_hypothesis": "Longer nightly sleep duration is associated with higher working memory accuracy.",
                "null_hypothesis": "H0: There is no association between sleep duration and working memory accuracy.",
                "alternative_hypothesis": "H1: There is a non-zero association between sleep duration and working memory accuracy.",
                "independent_variables": ["sleep_duration_hours"],
                "dependent_variables": ["working_memory_score"],
                "suggested_statistical_methods": ["Pearson correlation", "OLS regression"],
                "reasoning": "Prior cognitive science theory motivates testing linear and quadratic effects.",
            },
            "Experiment Agent": {
                "overview": "Test linear and quadratic association adjusting for age.",
                "statistical_methods": ["Pearson correlation", "OLS regression"],
                "required_variables": ["sleep_duration_hours", "working_memory_score", "age"],
                "analysis_steps": ["Check assumptions", "Fit OLS model"],
                "expected_outputs": ["Correlation table", "Regression diagnostics"],
            },
        }
    )
    h_llm = run_hypothesis_agent(_make_base_state(), llm_service=mock_llm)
    assert h_llm["agent_status"]["hypothesis_agent"] == AgentStatus.COMPLETED.value
    assert h_llm["hypothesis_details"]["validation_status"] == "unvalidated_pending_experiment"

    exp_state = {**_make_base_state(), **h_llm}
    exp = run_experiment_agent(exp_state, llm_service=mock_llm)
    assert exp["experiment_plan"]["plan_type"] == "llm_designed"
    assert exp["statistical_results"]["execution_status"] == "not_executed_phase_2"
    assert exp["statistical_results"]["p_values"] is None


def test_critic_agent_rejects_unsupported_claims_and_caps_revisions() -> None:
    bad_state = _make_base_state(
        hypothesis="Sleep duration is already proven to boost memory.",
        null_hypothesis="H0: No effect.",
        alternative_hypothesis="H1: Positive effect.",
        hypothesis_details={"generation_status": "llm_draft_generated"},
        experiment_plan={"statistical_methods": ["OLS regression"]},
        statistical_results={"execution_status": "not_executed_phase_2"},
        revision_count=0,
        max_revisions=2,
    )
    critique = run_critic_agent(bad_state)
    assert critique["critic_feedback"]["revision_required"] is True
    assert critique["critic_feedback"]["revision_target"] == "hypothesis_agent"
    assert critique["revision_count"] == 1
    assert route_after_critic({**bad_state, **critique}) == "hypothesis_agent"

    # At max revisions, must stop looping and route to report_agent.
    capped_state = {**bad_state, "revision_count": 2, "max_revisions": 2}
    capped_critique = run_critic_agent(capped_state)
    assert capped_critique["critic_feedback"]["revision_required"] is False
    assert capped_critique["quality_status"] == "max_revisions_reached"
    assert route_after_critic({**capped_state, **capped_critique}) == "report_agent"


def test_report_agent_contains_all_14_sections() -> None:
    state = _make_base_state(
        research_topic="Sleep and Memory",
        research_objectives=["Obj 1"],
        literature_summary="Literature retrieval is pending.",
        experiment_plan={"overview": "Template", "statistical_methods": ["OLS"], "analysis_steps": ["Step 1"], "expected_outputs": ["Table"]},
        statistical_results={"execution_status": "not_executed_phase_2", "notes": "Not run yet."},
        critic_feedback={"quality_status": "incomplete_pending_inputs", "evaluation_summary": "Pending inputs.", "identified_weaknesses": [], "suggested_improvements": []},
    )
    rep = run_report_agent(state)
    markdown = rep["final_report_content"]
    assert "PRELIMINARY RESEARCH REPORT" in markdown
    for section in REQUIRED_REPORT_SECTIONS:
        assert f"## {section}" in markdown
    assert rep["report_metadata"]["report_type"] == "preliminary_report"


def test_full_langgraph_workflow_offline_and_state_preservation() -> None:
    offline_llm = LLMService(Settings(GROQ_API_KEY="", OPENAI_API_KEY="", ANTHROPIC_API_KEY=""))
    final_state = execute_research_workflow(
        research_id=42,
        research_title="Urban Green Spaces and Air Quality",
        research_question="Does urban tree canopy density reduce PM2.5 concentrations?",
        research_description="Compare neighborhood canopy coverage against air-quality station logs.",
        llm_service=offline_llm,
        max_revisions=2,
    )
    assert final_state["research_id"] == 42
    assert final_state["execution_mode"] == "offline"
    assert final_state["workflow_status"] in {"completed", "completed_with_warnings"}
    assert final_state["quality_status"] == "incomplete_pending_inputs"
    assert len(final_state["agent_outputs"]) == 7
    assert "PRELIMINARY RESEARCH REPORT" in final_state["final_report_content"]
    assert len(final_state["execution_logs"]) >= 7


def test_full_langgraph_workflow_conditional_revision_loop_bounded() -> None:
    critic_calls = {"count": 0}
    hypothesis_calls = {"count": 0}

    def hyp_handler(_provider, _sys, _user):
        hypothesis_calls["count"] += 1
        return {
            "research_hypothesis": f"Draft hypothesis revision {hypothesis_calls['count']}.",
            "null_hypothesis": "H0: No relationship.",
            "alternative_hypothesis": "H1: Non-zero relationship.",
            "independent_variables": ["x"],
            "dependent_variables": ["y"],
            "suggested_statistical_methods": ["OLS regression"],
            "reasoning": "Refined after feedback.",
        }

    def critic_handler(_provider, _sys, _user):
        critic_calls["count"] += 1
        # Always ask for revision to prove max_revisions strictly bounds execution.
        return {
            "quality_status": "needs_revision",
            "evaluation_summary": f"Needs refinement pass {critic_calls['count']}.",
            "identified_weaknesses": ["Tighten operational definition."],
            "suggested_improvements": ["Clarify measurement scale."],
            "revision_required": True,
            "revision_target": "hypothesis_agent",
        }

    mock_llm = _make_mock_llm_service(
        {
            "Research Lead Agent": {
                "research_topic": "Test Topic",
                "research_objectives": ["Objective A"],
                "execution_plan": [{"step": 1, "agent": "literature_agent", "objective": "Search", "depends_on": []}],
                "assigned_tasks": {"literature_agent": "Search"},
                "research_status": "planned",
            },
            "Literature Agent": {
                "search_queries": ["query one"],
                "literature_summary": "Literature retrieval is pending.",
                "research_gaps": ["Need real papers."],
            },
            "Hypothesis Agent": hyp_handler,
            "Experiment Agent": {
                "overview": "Run OLS after validation.",
                "statistical_methods": ["OLS regression"],
                "required_variables": ["x", "y"],
                "analysis_steps": ["Step 1"],
                "expected_outputs": ["Coefficients table"],
            },
            "Critic Agent": critic_handler,
        }
    )

    final_state = execute_research_workflow(
        research_id=7,
        research_title="Bounded Revision Loop Test",
        research_question="Does variable X predict outcome Y under linear assumptions?",
        research_description="Unit test verifying bounded LangGraph revision routing.",
        llm_service=mock_llm,
        max_revisions=2,
    )

    # Initial pass + 2 revisions = exactly 3 calls each; never loops infinitely.
    assert hypothesis_calls["count"] == 3
    assert critic_calls["count"] == 3
    assert final_state["revision_count"] == 2
    assert final_state["quality_status"] == "max_revisions_reached"
    assert final_state["agent_status"]["report_agent"] == AgentStatus.COMPLETED.value


def test_phase2_api_endpoints_integration(client: TestClient, test_engine, monkeypatch: pytest.MonkeyPatch) -> None:
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    monkeypatch.setattr(agents_route, "SessionLocal", TestingSessionLocal)
    monkeypatch.setattr(
        agents_route,
        "get_llm_service",
        lambda: LLMService(Settings(GROQ_API_KEY="", OPENAI_API_KEY="", ANTHROPIC_API_KEY="")),
    )
    monkeypatch.setattr(
        "app.workflow.graph.get_llm_service",
        lambda: LLMService(Settings(GROQ_API_KEY="", OPENAI_API_KEY="", ANTHROPIC_API_KEY="")),
    )

    # Invalid / nonexistent project IDs
    assert client.post("/api/research/9999/run").status_code == 404
    assert client.get("/api/research/0/agents").status_code == 422

    # Create a real Phase 1 research project
    created = client.post(
        "/api/research",
        json={
            "title": "API Workflow Integration Project",
            "research_question": "How does study spacing affect long-term recall retention?",
            "description": "Verify end-to-end persistence of LangGraph agent executions and logs.",
        },
    ).json()
    research_id = created["id"]

    # Before running, endpoints return clean empty/pending states
    assert client.get(f"/api/research/{research_id}/agents").json() == []
    initial_wf = client.get(f"/api/research/{research_id}/workflow").json()
    assert initial_wf["workflow"] is None
    assert initial_wf["llm_provider_status"]["execution_mode"] == "offline"

    # Trigger workflow (BackgroundTasks finishes before TestClient returns)
    run_resp = client.post(
        f"/api/research/{research_id}/run",
        json={
            "supplied_dataset": {
                "name": "spacing_trials.csv",
                "row_count": 120,
                "columns": ["spacing_days", "recall_score"],
                "column_types": {"spacing_days": "int", "recall_score": "float"},
                "missing_values": {"spacing_days": 0, "recall_score": 1},
                "duplicate_rows": 0,
            }
        },
    )
    assert run_resp.status_code == 202
    assert run_resp.json()["research_id"] == research_id

    # Verify workflow state, persisted agent records, and logs
    wf = client.get(f"/api/research/{research_id}/workflow").json()
    assert wf["workflow"]["status"] in {"completed", "completed_with_warnings"}
    assert wf["workflow"]["execution_mode"] == "offline"
    assert "PRELIMINARY RESEARCH REPORT" in wf["final_report_content"]

    agents_list = client.get(f"/api/research/{research_id}/agents").json()
    agent_names = {item["agent_name"] for item in agents_list}
    assert {
        "research_lead",
        "literature_agent",
        "data_agent",
        "hypothesis_agent",
        "experiment_agent",
        "critic_agent",
        "report_agent",
    }.issubset(agent_names)

    logs_resp = client.get(f"/api/research/{research_id}/agent-logs").json()
    assert logs_resp["workflow_run_id"] == wf["workflow"]["id"]
    assert len(logs_resp["logs"]) >= 7
