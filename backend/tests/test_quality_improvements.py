"""Tests for Critic deduplication, honest offline approval, and HC3 robust OLS."""

from __future__ import annotations

import numpy as np
import pandas as pd

from app.agents.critic_agent import run_critic_agent
from app.agents.hypothesis_agent import run_hypothesis_agent
from app.core.settings import Settings
from app.services.llm_service import LLMService
from app.services.statistics_service import compute_ols_regression
from app.workflow.state import create_initial_state


def test_critic_deduplicates_suggestions_and_withholds_approval_when_hypothesis_skipped() -> None:
    state = create_initial_state(
        research_id=1,
        research_title="Health Risk Study",
        research_question="How do health metrics relate to disease risk?",
        research_description="Verify Critic dedup and honest approval gate.",
    )
    state.update(
        {
            "literature_results": [{"title": "Real Paper", "source": "openalex"}],
            "dataset_information": {"available": True, "row_count": 11},
            "hypothesis_details": {
                "generation_status": "pending_llm_configuration",
                "generated_by_ai": False,
            },
            "agent_status": {"hypothesis_agent": "skipped"},
            "experiment_plan": {"statistical_methods": ["OLS regression"]},
            "statistical_results": {
                "execution_status": "executed",
                "pearson_correlation": {"pairwise_results": []},
                "ols_regression": {
                    "model_warnings": [
                        "Potential heteroscedasticity detected (Breusch-Pagan p=0.01 < 0.05); HC3 robust standard errors were computed alongside classical OLS estimates.",
                        "High condition number (2500.0): indicates possible multicollinearity.",
                        "Small sample size (n=11 < 30): statistical power is limited.",
                    ]
                },
            },
        }
    )

    update = run_critic_agent(state)
    fb = update["critic_feedback"]

    # 1. No duplicates anywhere while preserving order
    assert len(fb["suggested_improvements"]) == len(set(fb["suggested_improvements"]))
    assert len(fb["identified_weaknesses"]) == len(set(fb["identified_weaknesses"]))
    assert any("HC3" in s for s in fb["suggested_improvements"])
    assert any("multicollinearity" in s.lower() for s in fb["suggested_improvements"])
    assert any("small sample" in s.lower() for s in fb["suggested_improvements"])

    # 2. Must NOT return 'approved' when hypothesis generation was skipped offline
    assert fb["quality_status"] == "incomplete_pending_inputs"
    assert "researcher input" in fb["evaluation_summary"].lower()


def test_offline_hypothesis_explicitly_not_ai_generated() -> None:
    state = create_initial_state(
        research_id=2,
        research_title="Test",
        research_question="Does X relate to Y?",
        research_description="Verify honest offline hypothesis output.",
    )
    offline_llm = LLMService(Settings(GROQ_API_KEY="", OPENAI_API_KEY="", ANTHROPIC_API_KEY=""))
    update = run_hypothesis_agent(state, llm_service=offline_llm)
    details = update["hypothesis_details"]
    assert details["generated_by_ai"] is False
    assert "researcher input required" in details["null_hypothesis"].lower()
    assert "researcher input required" in details["alternative_hypothesis"].lower()
    assert "not ai-generated" in details["research_hypothesis"].lower()


def test_ols_computes_hc3_robust_se_and_explains_condition_number_and_small_n() -> None:
    # Construct small dataset (n=11) with strong heteroscedasticity and unscaled predictor
    x_vals = np.linspace(1000.0, 2000.0, 11)
    rng = np.random.default_rng(42)
    noise = np.array([0.05, -0.04, 0.06, -0.05, 0.2, -0.3, 1.5, -2.0, 4.0, -5.0, 8.0])
    y_vals = 0.01 * x_vals + noise + rng.normal(0, 0.01, size=11)
    df = pd.DataFrame({"unscaled_x": x_vals, "outcome_y": y_vals})

    ols = compute_ols_regression(df, dependent_variable="outcome_y", independent_variables=["unscaled_x"])
    assert ols["sample_size"] == 11
    assert any("small sample size (n=11 < 30)" in w.lower() for w in ols["model_warnings"])
    assert any("condition number" in w.lower() and "multicollinearity" in w.lower() for w in ols["model_warnings"])

    if ols["residual_diagnostics"]["breusch_pagan_pvalue"] < 0.05:
        hc3 = ols["robust_hc3"]
        assert hc3 is not None
        assert hc3["covariance_type"] == "HC3"
        assert "unscaled_x" in hc3["std_errors"]
        assert "unscaled_x" in hc3["p_values"]
        assert "unscaled_x" in hc3["confidence_intervals"]
