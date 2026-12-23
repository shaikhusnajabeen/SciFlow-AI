"""Tests for Stage 2 integration of researcher-authored hypotheses into the workflow."""

from pathlib import Path

from sqlalchemy.orm import Session

from app.agents.critic_agent import run_critic_agent
from app.agents.experiment_agent import run_experiment_agent
from app.agents.hypothesis_agent import run_hypothesis_agent
from app.core.settings import Settings
from app.database.models import ResearchProject, ResearcherHypothesis
from app.services.llm_service import LLMService
from app.services.workflow_io import load_project_workflow_inputs
from app.workflow.graph import execute_research_workflow
from app.workflow.state import AgentStatus, create_initial_state


def _offline_llm() -> LLMService:
    return LLMService(Settings(GROQ_API_KEY="", OPENAI_API_KEY="", ANTHROPIC_API_KEY=""))


def _write_synthetic_health_csv(tmp_path: Path) -> Path:
    csv_path = tmp_path / "synthetic_health.csv"
    csv_path.write_text(
        "\n".join(
            [
                "patient_id,age,blood_pressure,cholesterol,glucose,disease_risk",
                "P001,45,130,210,110,1",
                "P002,52,140,230,125,1",
                "P003,35,120,180,95,0",
                "P004,60,150,250,140,1",
                "P005,28,110,170,90,0",
                "P006,48,135,220,115,1",
                "P007,40,125,190,100,0",
                "P008,55,145,240,130,1",
                "P009,32,118,175,92,0",
                "P010,65,155,260,150,1",
                "P012,50,138,215,120,1",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    return csv_path


def _sample_hypothesis(**overrides) -> dict:
    payload = {
        "research_hypothesis": "Clinical markers are linearly associated with disease_risk in this dataset.",
        "null_hypothesis": "H0: All linear slope coefficients for age, blood_pressure, and cholesterol equal zero.",
        "alternative_hypothesis": "H1: At least one slope coefficient among age, blood_pressure, or cholesterol is non-zero.",
        "independent_variables": ["age", "blood_pressure", "cholesterol"],
        "dependent_variable": "disease_risk",
        "statistical_method": "OLS regression",
        "rationale": "Exploratory linear probability specification matching the numeric clinical columns.",
        "source": "researcher_authored",
        "generated_by_ai": False,
        "researcher_confirmed": True,
        "confirmed_at": "2026-12-23T07:00:00+00:00",
    }
    payload.update(overrides)
    return payload


def test_loader_ignores_unconfirmed_and_loads_confirmed_hypothesis(db_session: Session) -> None:
    project = ResearchProject(
        title="Hypothesis Loader Test",
        research_question="Do clinical markers associate with disease_risk?",
        description="Isolated DB test for confirmed vs unconfirmed hypothesis loading.",
    )
    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)

    hyp = ResearcherHypothesis(
        research_id=project.id,
        research_hypothesis="Draft hypothesis text.",
        null_hypothesis="H0: No linear association.",
        alternative_hypothesis="H1: Non-zero linear association.",
        independent_variables=["age", "glucose"],
        dependent_variable="disease_risk",
        statistical_method="Spearman correlation",
        rationale="Testing unconfirmed draft gating in workflow_io.",
        source="researcher_authored",
        generated_by_ai=False,
        researcher_confirmed=False,
    )
    db_session.add(hyp)
    db_session.commit()

    # Unconfirmed draft MUST NOT enter workflow state
    unconfirmed_inputs = load_project_workflow_inputs(db_session, project.id)
    assert unconfirmed_inputs.supplied_hypothesis is None

    # Once confirmed, loader supplies it with explicit provenance
    hyp.researcher_confirmed = True
    db_session.commit()
    confirmed_inputs = load_project_workflow_inputs(db_session, project.id)
    assert confirmed_inputs.supplied_hypothesis is not None
    assert confirmed_inputs.supplied_hypothesis["source"] == "researcher_authored"
    assert confirmed_inputs.supplied_hypothesis["generated_by_ai"] is False
    assert confirmed_inputs.supplied_hypothesis["researcher_confirmed"] is True
    assert confirmed_inputs.supplied_hypothesis["independent_variables"] == ["age", "glucose"]


def test_hypothesis_agent_confirmed_vs_unconfirmed_offline() -> None:
    # Unconfirmed draft keeps offline skipped behavior
    unconfirmed_state = create_initial_state(
        research_id=1,
        research_title="Study",
        research_question="Does X associate with Y?",
        research_description="Check unconfirmed handling.",
        supplied_hypothesis=_sample_hypothesis(researcher_confirmed=False),
    )
    skipped_update = run_hypothesis_agent(unconfirmed_state, llm_service=_offline_llm())
    assert skipped_update["agent_status"]["hypothesis_agent"] == AgentStatus.SKIPPED.value
    assert skipped_update["hypothesis_details"]["generated_by_ai"] is False

    # Confirmed researcher-authored hypothesis completes honestly without AI claim
    confirmed_state = create_initial_state(
        research_id=1,
        research_title="Study",
        research_question="Does X associate with Y?",
        research_description="Check confirmed handling.",
        supplied_hypothesis=_sample_hypothesis(),
    )
    ok_update = run_hypothesis_agent(confirmed_state, llm_service=_offline_llm())
    assert ok_update["agent_status"]["hypothesis_agent"] == AgentStatus.COMPLETED.value
    details = ok_update["hypothesis_details"]
    assert details["source"] == "researcher_authored"
    assert details["generation_status"] == "researcher_authored"
    assert details["generated_by_ai"] is False
    assert details["researcher_confirmed"] is True
    assert ok_update["null_hypothesis"].startswith("H0:")
    assert ok_update["alternative_hypothesis"].startswith("H1:")
    assert ok_update["execution_mode"] == "offline"


def test_experiment_agent_rejects_identifier_and_missing_columns(tmp_path: Path) -> None:
    csv_path = _write_synthetic_health_csv(tmp_path)

    # Reject identifier column (patient_id)
    bad_id_state = create_initial_state(
        research_id=1,
        research_title="Bad ID Test",
        research_question="Does patient_id predict disease_risk?",
        research_description="Verify identifier rejection.",
        cleaned_dataset_file_path=str(csv_path),
        supplied_hypothesis=_sample_hypothesis(independent_variables=["patient_id", "age"]),
    )
    bad_id_state.update(run_hypothesis_agent(bad_id_state, llm_service=_offline_llm()))
    exp_bad_id = run_experiment_agent(bad_id_state, llm_service=_offline_llm())
    stats = exp_bad_id["statistical_results"]
    assert stats["execution_status"] == "failed_invalid_variables"
    assert any("patient_id" in err for err in stats["validation_errors"])
    assert exp_bad_id["hypothesis_evaluation"]["decision"] == "inconclusive"

    # Reject missing column without silently substituting another column
    missing_state = create_initial_state(
        research_id=1,
        research_title="Missing Col Test",
        research_question="Does nonexistent_col predict disease_risk?",
        research_description="Verify missing variable rejection.",
        cleaned_dataset_file_path=str(csv_path),
        supplied_hypothesis=_sample_hypothesis(independent_variables=["nonexistent_col"]),
    )
    missing_state.update(run_hypothesis_agent(missing_state, llm_service=_offline_llm()))
    exp_missing = run_experiment_agent(missing_state, llm_service=_offline_llm())
    assert exp_missing["statistical_results"]["execution_status"] == "failed_invalid_variables"
    assert any("nonexistent_col" in err for err in exp_missing["statistical_results"]["validation_errors"])

    # Critic withholds approval on variable validation failure
    critic_state = {**missing_state, **exp_missing}
    critic_out = run_critic_agent(critic_state, llm_service=_offline_llm())
    assert critic_out["quality_status"] == "incomplete_pending_inputs"
    assert "researcher-authored" in critic_out["critic_feedback"]["evaluation_summary"].lower()


def test_full_offline_workflow_with_researcher_hypothesis_critic_and_report(tmp_path: Path) -> None:
    csv_path = _write_synthetic_health_csv(tmp_path)
    hyp = _sample_hypothesis()

    final_state = execute_research_workflow(
        research_id=1,
        research_title="Impact of Artificial Intelligence in Early Disease Detection",
        research_question="How can artificial intelligence and machine learning techniques improve the early detection of diseases using patient health data?",
        research_description="Stage 2 offline integration test with confirmed researcher-authored hypothesis.",
        llm_service=_offline_llm(),
        supplied_literature=[
            {
                "title": "Sample Real Study Metadata",
                "authors": ["A. Researcher"],
                "publication_year": 2024,
                "source": "openalex",
                "doi": "10.1000/test-doi",
                "source_url": "https://doi.org/10.1000/test-doi",
            }
        ],
        dataset_id=1,
        dataset_original_filename="synthetic_health.csv",
        cleaned_dataset_file_path=str(csv_path),
        cleaned_dataset_summary={"original_row_count": 12, "final_row_count": 11, "transformations_performed": ["Removed 1 duplicate."]},
        supplied_hypothesis=hyp,
    )

    assert final_state["agent_status"]["hypothesis_agent"] == AgentStatus.COMPLETED.value
    assert final_state["hypothesis_details"]["source"] == "researcher_authored"
    assert final_state["hypothesis_details"]["generated_by_ai"] is False
    assert final_state["execution_mode"] == "offline"
    assert final_state["statistical_results"]["execution_status"] == "executed"
    assert final_state["statistical_results"]["ols_regression"]["dependent_variable"] == "disease_risk"
    assert final_state["statistical_results"]["ols_regression"]["independent_variables"] == [
        "age",
        "blood_pressure",
        "cholesterol",
    ]

    # Critic MUST withhold unqualified approval because n=11 + heteroscedasticity + condition number + AI scope gap
    assert final_state["quality_status"] == "exploratory_limitations_noted"
    weaknesses_text = " ".join(final_state["critic_feedback"]["identified_weaknesses"]).lower()
    assert "small sample" in weaknesses_text
    assert "heteroscedasticity" in weaknesses_text or "breusch-pagan" in weaknesses_text
    assert "condition number" in weaknesses_text or "multicollinearity" in weaknesses_text
    assert "no ai/ml model predictions" in weaknesses_text
    assert final_state["critic_feedback"]["hypothesis_source"] == "researcher_authored"
    assert final_state["critic_feedback"]["hypothesis_generated_by_ai"] is False

    # Report includes exact H0/H1, researcher-authored provenance, Critic assessment, and AI scope guard
    report = final_state["final_report_content"]
    assert hyp["null_hypothesis"] in report
    assert hyp["alternative_hypothesis"] in report
    assert "Researcher-authored (not AI-generated)" in report
    assert "generated_by_ai=False" in report
    assert "exploratory_limitations_noted" in report
    assert "do **not** establish that AI improves early disease detection" in report
    assert final_state["report_metadata"]["hypothesis_source"] == "researcher_authored"
    assert final_state["report_metadata"]["hypothesis_generated_by_ai"] is False
    assert final_state["report_metadata"]["report_type"] == "preliminary_report"


def test_experiment_agent_supports_spearman_and_flags_unimplemented_method(tmp_path: Path) -> None:
    csv_path = _write_synthetic_health_csv(tmp_path)

    # Spearman correlation path honors glucose + age
    sp_state = create_initial_state(
        research_id=1,
        research_title="Spearman Test",
        research_question="Are age and glucose monotonically associated?",
        research_description="Verify Spearman method selection.",
        cleaned_dataset_file_path=str(csv_path),
        supplied_hypothesis=_sample_hypothesis(
            independent_variables=["age"],
            dependent_variable="glucose",
            statistical_method="Spearman rank correlation",
        ),
    )
    sp_state.update(run_hypothesis_agent(sp_state, llm_service=_offline_llm()))
    sp_exp = run_experiment_agent(sp_state, llm_service=_offline_llm())
    assert sp_exp["hypothesis_evaluation"]["method_used"] == "spearman_correlation"
    assert sp_exp["hypothesis_evaluation"]["effect_size_label"] == "spearman_rho"
    assert sp_exp["hypothesis_evaluation"]["p_value"] is not None

    # Unimplemented test (e.g., Logistic regression) is flagged honestly without substituting OLS
    log_state = create_initial_state(
        research_id=1,
        research_title="Logistic Test",
        research_question="Does cholesterol relate to disease_risk?",
        research_description="Verify unimplemented method honesty.",
        cleaned_dataset_file_path=str(csv_path),
        supplied_hypothesis=_sample_hypothesis(statistical_method="Logistic regression"),
    )
    log_state.update(run_hypothesis_agent(log_state, llm_service=_offline_llm()))
    log_exp = run_experiment_agent(log_state, llm_service=_offline_llm())
    assert log_exp["statistical_results"]["ols_regression"] is None
    assert log_exp["hypothesis_evaluation"]["decision"] == "inconclusive"
    assert any("not currently implemented" in e for e in log_exp["errors"])
