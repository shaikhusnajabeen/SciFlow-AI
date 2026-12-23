"""Regression tests verifying /run loads real saved papers and pre-cleaned CSV datasets."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.orm import sessionmaker

from app.api.routes import agents as agents_route
from app.core.settings import Settings, settings
from app.database.models import Dataset, ResearchPaper
from app.services.llm_service import LLMService
from app.workflow.graph import execute_research_workflow
from app.workflow.state import AgentStatus


def _seed_project_with_papers_and_cleaned_csv(client: TestClient, db_session, tmp_path: Path):
    proj = client.post(
        "/api/research",
        json={
            "title": "Early Disease Detection Study",
            "research_question": "How can patient health data improve early disease risk prediction?",
            "description": "Regression test reproducing Project #1 manual testing workflow.",
        },
    ).json()
    rid = proj["id"]

    # Seed 2 real-shaped saved papers (1 OpenAlex + 1 Crossref)
    for idx, src in enumerate(("openalex", "crossref"), start=1):
        db_session.add(
            ResearchPaper(
                research_id=rid,
                paper_id=f"{src}-paper-{idx}",
                title=f"Early Disease Detection Paper {idx}",
                authors=[f"Author {idx}"],
                abstract=f"Evaluates machine learning models for disease risk ({src}).",
                publication_year=2024,
                doi=f"10.1000/disease.{idx}",
                source=src,
                source_url=f"https://doi.org/10.1000/disease.{idx}",
                venue="Health Informatics Journal",
                relevance_information={"relevance_score": 0.9, "abstract_available": True},
            )
        )
    db_session.commit()

    # Upload 12-row CSV with 1 duplicate row and 1 missing cholesterol value
    csv_bytes = (
        "patient_id,age,blood_pressure,cholesterol,glucose,disease_risk\n"
        "P01,45,125,210,95,0.2\n"
        "P02,50,130,220,102,0.4\n"
        "P03,55,138,,110,0.6\n"
        "P04,60,142,240,120,0.8\n"
        "P05,40,118,195,90,0.1\n"
        "P06,48,128,215,99,0.35\n"
        "P07,52,134,225,108,0.55\n"
        "P08,58,140,235,115,0.75\n"
        "P09,43,122,200,92,0.25\n"
        "P10,47,126,215,98,0.3\n"
        "P10,47,126,215,98,0.3\n"
        "P11,62,145,250,128,0.9\n"
    ).encode("utf-8")

    up = client.post(
        f"/api/research/{rid}/datasets/upload",
        files={"file": ("sample_health_dataset.csv", csv_bytes, "text/csv")},
    )
    assert up.status_code == 201
    did = up.json()["id"]

    # Clean dataset with median imputation + duplicate removal (12 -> 11 rows)
    clean_resp = client.post(
        f"/api/datasets/{did}/clean",
        json={"missing_strategy": "median", "remove_duplicates": True, "convert_types": True},
    )
    assert clean_resp.status_code == 200
    cleaned_path = clean_resp.json()["cleaned_file_path"]
    assert clean_resp.json()["cleaning_summary"]["original_row_count"] == 12
    assert clean_resp.json()["cleaning_summary"]["final_row_count"] == 11
    return rid, did, cleaned_path


def test_run_endpoint_loads_saved_papers_and_existing_cleaned_dataset(
    client: TestClient,
    test_engine,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path / "uploads"))
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    monkeypatch.setattr(agents_route, "SessionLocal", TestingSessionLocal)
    offline_llm = LLMService(Settings(GROQ_API_KEY="", OPENAI_API_KEY="", ANTHROPIC_API_KEY=""))
    monkeypatch.setattr(agents_route, "get_llm_service", lambda: offline_llm)
    monkeypatch.setattr("app.workflow.graph.get_llm_service", lambda: offline_llm)

    with TestingSessionLocal() as session:
        rid, did, original_cleaned_path = _seed_project_with_papers_and_cleaned_csv(
            client, session, tmp_path
        )

    # Call POST /api/research/{id}/run with empty body (exact call made by /workflow UI)
    run_resp = client.post(f"/api/research/{rid}/run", json={})
    assert run_resp.status_code == 202

    # Ensure existing user-cleaned dataset path was NOT overwritten by a fresh re-clean
    with TestingSessionLocal() as session:
        ds = session.get(Dataset, did)
        assert ds is not None
        assert ds.cleaned_file_path == original_cleaned_path

    agents = client.get(f"/api/research/{rid}/agents").json()
    by_name = {a["agent_name"]: a for a in agents}

    # 1. Literature Agent used the 2 saved DB papers
    lit_out = by_name["literature_agent"]["output"]
    assert lit_out["paper_count"] == 2
    assert lit_out["retrieval_status"] == "sources_reviewed"

    # 2. Data Agent loaded the EXISTING cleaned 11-row CSV (preserving median imputation!)
    data_out = by_name["data_agent"]["output"]
    assert data_out["dataset_information"]["available"] is True
    assert data_out["dataset_information"]["dataset_status"] == "cleaned_loaded"
    assert data_out["dataset_information"]["source_version"] == "cleaned_csv"
    assert data_out["dataset_information"]["original_row_count"] == 12
    assert data_out["dataset_information"]["row_count"] == 11
    assert data_out["dataset_information"]["missing_values"]["cholesterol"] == 0
    assert any(
        "median" in t.lower()
        for t in data_out["cleaned_dataset_information"]["transformations_performed"]
    )

    # 3. Hypothesis Agent stays honestly skipped offline
    assert by_name["hypothesis_agent"]["status"] == AgentStatus.SKIPPED.value

    # 4. Experiment Agent executed real Python stats on the CLEANED 11-row CSV
    exp_out = by_name["experiment_agent"]["output"]
    stats_res = exp_out["statistical_results"]
    assert stats_res["execution_status"] == "executed"
    assert stats_res["data_source_used"] == "cleaned_csv"
    assert stats_res["row_count_analyzed"] == 11
    assert stats_res["descriptive_statistics"]["summary"]["cholesterol"]["count"] == 11
    assert exp_out["visualization_count"] >= 5

    # 5. Persistence checks: /experiments and /visualizations populated from /run!
    assert len(client.get(f"/api/research/{rid}/experiments").json()) == 1
    assert len(client.get(f"/api/research/{rid}/visualizations").json()) >= 5

    # 6. Report Agent includes real references, dataset name, cleaning summary & OLS results
    wf = client.get(f"/api/research/{rid}/workflow").json()
    report = wf["final_report_content"]
    assert "Early Disease Detection Paper 1" in report
    assert "Early Disease Detection Paper 2" in report
    assert "sample_health_dataset.csv" in report
    assert "median=" in report
    assert "OLS Regression" in report
    assert "12 original → 11 analyzed" in report


def test_hypothesis_agent_receives_literature_and_cleaned_dataset_context(tmp_path: Path) -> None:
    csv_file = tmp_path / "cleaned.csv"
    csv_file.write_text(
        "age,cholesterol,disease_risk\n"
        "40,190,0.1\n45,205,0.25\n50,215,0.45\n55,230,0.65\n60,245,0.85\n65,260,0.95\n",
        encoding="utf-8",
    )

    captured_prompts: dict[str, str] = {}

    class CapturingClient:
        def invoke(self, messages):
            sys_msg = messages[0].content
            user_msg = messages[1].content
            if "Research Lead Agent" in sys_msg:
                return SimpleNamespace(content=json.dumps({
                    "research_topic": "Heart Risk",
                    "research_objectives": ["Evaluate risk predictors"],
                    "execution_plan": [{"step": 1, "agent": "literature_agent", "objective": "Review", "depends_on": []}],
                    "assigned_tasks": {"literature_agent": "Review"},
                    "research_status": "planned",
                }))
            if "Literature Agent" in sys_msg:
                return SimpleNamespace(content=json.dumps({
                    "search_queries": ["cholesterol disease risk"],
                    "literature_summary": "Reviewed real seeded study on cholesterol and heart risk.",
                    "research_gaps": ["Limited longitudinal follow-up."],
                }))
            if "Hypothesis Agent" in sys_msg:
                captured_prompts["hypothesis"] = user_msg
                return SimpleNamespace(content=json.dumps({
                    "research_hypothesis": "Higher cholesterol is associated with higher disease risk score.",
                    "null_hypothesis": "H0: No linear association.",
                    "alternative_hypothesis": "H1: Positive association.",
                    "independent_variables": ["age", "cholesterol"],
                    "dependent_variables": ["disease_risk"],
                    "suggested_statistical_methods": ["OLS regression"],
                    "reasoning": "Grounded in reviewed paper and cleaned CSV columns.",
                }))
            if "Experiment Agent" in sys_msg and "Interpret ONLY" in sys_msg:
                return SimpleNamespace(content="Computed OLS results show positive slope; association is not causation.")
            if "Experiment Agent" in sys_msg:
                return SimpleNamespace(content=json.dumps({
                    "overview": "Run OLS on cleaned CSV.",
                    "statistical_methods": ["OLS regression"],
                    "required_variables": ["age", "cholesterol", "disease_risk"],
                    "analysis_steps": ["Fit OLS"],
                    "expected_outputs": ["R-squared and p-values"],
                }))
            if "Critic Agent" in sys_msg:
                return SimpleNamespace(content=json.dumps({
                    "quality_status": "approved",
                    "evaluation_summary": "Inputs and outputs align.",
                    "identified_weaknesses": [],
                    "suggested_improvements": [],
                    "revision_required": False,
                    "revision_target": None,
                }))
            raise RuntimeError(f"Unexpected prompt: {sys_msg[:50]}")

    cfg = Settings(GROQ_API_KEY="gsk_fake_key_123456", LLM_PROVIDER="groq", LLM_MAX_RETRIES=0)
    mock_llm = LLMService(app_settings=cfg, client_factory=lambda *a: CapturingClient())

    final_state = execute_research_workflow(
        research_id=1,
        research_title="Disease Risk",
        research_question="Does cholesterol predict disease risk?",
        research_description="Check state flow through Hypothesis Agent.",
        llm_service=mock_llm,
        supplied_literature=[{"title": "Cholesterol Study", "authors": ["Dr. Test"], "year": 2024, "source": "openalex"}],
        dataset_id=1,
        dataset_original_filename="sample_health_dataset.csv",
        cleaned_dataset_file_path=str(csv_file),
        cleaned_dataset_summary={"original_row_count": 7, "final_row_count": 6, "transformations_performed": ["Removed 1 duplicate."]},
    )

    assert "Reviewed real seeded study" in captured_prompts["hypothesis"]
    assert "sample_health_dataset.csv" in captured_prompts["hypothesis"]
    assert "cholesterol" in captured_prompts["hypothesis"]
    assert final_state["agent_status"]["hypothesis_agent"] == AgentStatus.COMPLETED.value
    assert final_state["statistical_results"]["execution_status"] == "executed"
    assert final_state["statistical_results"]["data_source_used"] == "cleaned_csv"
