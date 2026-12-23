"""Tests verifying Report Agent 14-section consistency with executed offline analyses."""

from __future__ import annotations

from app.agents.report_agent import REQUIRED_REPORT_SECTIONS, run_report_agent
from app.workflow.state import create_initial_state


def test_executed_offline_report_consistency_all_14_sections() -> None:
    state = create_initial_state(
        research_id=1,
        research_title="Impact of Artificial Intelligence in Early Disease Detection",
        research_question="How can AI techniques improve early disease detection using patient health data?",
        research_description="Exploratory study combining scholarly metadata and a cleaned patient dataset.",
        initial_execution_mode="offline",
    )
    state.update(
        {
            "research_topic": "Early Disease Detection",
            "research_objectives": ["Review scholarly sources", "Analyze cleaned patient CSV"],
            "literature_results": [{"title": "Real Paper A"}],
            "literature_summary": "Reviewed 10 real papers from OpenAlex and Crossref.",
            "literature_search_queries": ["early disease detection patient health data"],
            "research_gaps": ["Need larger longitudinal datasets."],
            "literature_references": [
                {
                    "index": 1,
                    "title": "Real Paper A",
                    "authors": ["Ada Lovelace"],
                    "year": 2024,
                    "doi": "10.1000/real.a",
                    "source": "openalex",
                    "source_url": "https://doi.org/10.1000/real.a",
                }
            ],
            "dataset_information": {
                "name": "sample_health_dataset.csv",
                "dataset_status": "cleaned_loaded",
                "source_version": "cleaned_csv",
                "available": True,
                "original_row_count": 12,
                "row_count": 11,
                "columns": ["patient_id", "age", "blood_pressure", "cholesterol", "glucose", "disease_risk"],
                "data_quality_observations": ["Median imputation applied to cholesterol."],
            },
            "cleaned_dataset_information": {
                "transformations_performed": [
                    "Removed 1 duplicate row(s).",
                    "Imputed missing values in 'cholesterol' using median=215.0.",
                ]
            },
            "agent_status": {"hypothesis_agent": "skipped"},
            "hypothesis_details": {
                "generation_status": "pending_llm_configuration",
                "generated_by_ai": False,
                "validation_status": "unvalidated_pending_experiment",
                "independent_variables": ["age", "blood_pressure"],
                "dependent_variables": ["disease_risk"],
            },
            "experiment_plan": {
                "statistical_methods": ["Descriptive statistics", "Pearson correlation", "OLS regression"],
                "required_variables": ["age", "blood_pressure", "cholesterol", "glucose", "disease_risk"],
            },
            "statistical_results": {
                "execution_status": "executed",
                "dataset_name": "sample_health_dataset.csv",
                "data_source_used": "cleaned_csv",
                "row_count_analyzed": 11,
                "significance_level": 0.05,
                "visualization_count": 6,
                "visualization_titles": [
                    "Descriptive Statistics: Mean ± Standard Deviation (`descriptive_bar`)",
                    "Distribution Histogram: age (`histogram`)",
                    "Box Plot: age (`box_plot`)",
                    "Pearson Correlation Heatmap (`correlation_heatmap`)",
                    "OLS Residual Diagnostics: disease_risk (`regression_residuals`)",
                    "Scatter Plot: disease_risk vs age (`scatter_plot`)",
                ],
                "descriptive_statistics": {
                    "summary": {
                        "cholesterol": {
                            "count": 11,
                            "mean": 215.0,
                            "median": 215.0,
                            "std_dev": 16.5,
                            "min": 185.0,
                            "max": 245.0,
                            "iqr": 20.0,
                        }
                    }
                },
                "pearson_correlation": {
                    "pairwise_results": [
                        {
                            "variable_x": "age",
                            "variable_y": "disease_risk",
                            "n": 11,
                            "coefficient": 0.85,
                            "p_value": 0.001,
                            "strength": "very strong",
                        }
                    ]
                },
                "spearman_correlation": {
                    "pairwise_results": [
                        {
                            "variable_x": "age",
                            "variable_y": "disease_risk",
                            "n": 11,
                            "coefficient": 0.84,
                            "p_value": 0.0012,
                            "strength": "very strong",
                        }
                    ]
                },
                "ols_regression": {
                    "dependent_variable": "disease_risk",
                    "independent_variables": ["age", "blood_pressure", "cholesterol"],
                    "sample_size": 11,
                    "r_squared": 0.772221,
                    "adjusted_r_squared": 0.674601,
                    "f_statistic": 7.91,
                    "f_pvalue": 0.0119,
                    "coefficients": {"const": -1.2, "age": 0.02, "blood_pressure": 0.01, "cholesterol": 0.001},
                    "std_errors": {"const": 0.4, "age": 0.008, "blood_pressure": 0.005, "cholesterol": 0.002},
                    "p_values": {"const": 0.02, "age": 0.04, "blood_pressure": 0.1, "cholesterol": 0.6},
                    "confidence_intervals": {
                        "const": [-2.1, -0.3],
                        "age": [0.001, 0.039],
                        "blood_pressure": [-0.002, 0.022],
                        "cholesterol": [-0.004, 0.006],
                    },
                    "robust_hc3": {
                        "covariance_type": "HC3",
                        "applied_reason": "Computed because Breusch-Pagan p=0.03 < alpha=0.05.",
                        "std_errors": {"const": 0.5, "age": 0.009, "blood_pressure": 0.006, "cholesterol": 0.002},
                        "t_values": {"const": -2.4, "age": 2.2, "blood_pressure": 1.6, "cholesterol": 0.5},
                        "p_values": {"const": 0.04, "age": 0.06, "blood_pressure": 0.15, "cholesterol": 0.65},
                        "confidence_intervals": {
                            "const": [-2.3, -0.1],
                            "age": [-0.001, 0.041],
                            "blood_pressure": [-0.004, 0.024],
                            "cholesterol": [-0.004, 0.006],
                        },
                        "f_statistic": 6.4,
                        "f_pvalue": 0.02,
                    },
                    "residual_diagnostics": {
                        "jarque_bera_stat": 0.5,
                        "jarque_bera_pvalue": 0.78,
                        "durbin_watson": 2.05,
                        "breusch_pagan_stat": 8.9,
                        "breusch_pagan_pvalue": 0.03,
                        "condition_number": 3250.4,
                    },
                },
                "hypothesis_evaluation": {
                    "significance_level": 0.05,
                    "method_used": "ols_regression",
                    "decision": "reject_null",
                    "p_value": 0.0119,
                    "interpretation": "Statistical significance does not imply practical importance or causation.",
                },
            },
            "critic_feedback": {
                "quality_status": "incomplete_pending_inputs",
                "evaluation_summary": "Scientific approval withheld pending researcher-authored H0 and H1.",
                "identified_weaknesses": [
                    "Hypothesis generation was skipped because no LLM provider is configured.",
                ],
                "suggested_improvements": [
                    "Collect more observations before generalizing.",
                ],
            },
        }
    )

    rep = run_report_agent(state)
    md = rep["final_report_content"]

    # All 14 sections present
    for section in REQUIRED_REPORT_SECTIONS:
        assert f"## {section}" in md

    # Section 7: Honest skipped offline hypothesis
    assert "skipped_offline_researcher_input_pending" in md
    assert "Pending researcher-authored null hypothesis (H0)" in md
    assert "Pending researcher-authored alternative hypothesis (H1)" in md

    # Section 9: Executed vs future work (not stuck saying pending execution)
    assert "**Completed Analyses:**" in md
    assert "**Recommended Future Experiments:**" in md
    assert "Expected Outputs (Pending Execution)" not in md

    # Section 10: Real stats, HC3, diagnostics, and all 6 chart titles
    assert "0.772221" in md
    assert "0.674601" in md
    assert "HC3 Heteroscedasticity-Consistent Robust Standard Errors" in md
    assert "Breusch-Pagan" in md
    assert "3250.4" in md
    assert "Spearman" in md
    assert "Descriptive Statistics:" in md
    assert "6 Plotly chart(s)" in md
    assert "Scatter Plot: disease_risk vs age" in md

    # Section 11: Real discussion (no bogus withheld sentence)
    assert "Empirical interpretation is withheld until statistical experiments are executed" not in md
    assert "must not be interpreted as causal evidence" in md

    # Section 12: Key limitations preserved
    assert "Hypothesis (intentionally skipped in offline mode" in md
    assert "Small sample size (n=11 < 30)" in md
    assert "heteroscedasticity" in md.lower()
    assert "multicollinearity" in md.lower()

    # Section 13: Summarizes actual completed work
    assert "preliminary planning report" not in md
    assert "loaded cleaned dataset `sample_health_dataset.csv` (12 → 11 rows)" in md
    assert "6 Plotly visualization(s)" in md

    # Section 14: Preserves real DOI and URL metadata
    assert "DOI: 10.1000/real.a" in md
    assert "URL: https://doi.org/10.1000/real.a" in md

    # Preliminary notice accurately states what completed vs pending H0/H1
    assert "Literature retrieval, dataset cleaning, and statistical analyses are **completed**" in md
    assert "researcher-authored **H0 and H1 hypotheses remain pending**" in md

    # Section 7 aligns with real OLS variables and excludes record identifier patient_id
    assert "Independent Variables (Regression Predictors):** age, blood_pressure, cholesterol" in md
    assert "Dependent Variable (Outcome):** disease_risk" in md
    assert "Record Identifier(s) (Excluded from Modeling):** patient_id" in md


def test_patient_id_excluded_and_limitations_not_duplicated() -> None:
    from app.agents.data_agent import is_identifier_column
    from app.agents.hypothesis_agent import run_hypothesis_agent
    from app.agents.research_lead import run_research_lead

    assert is_identifier_column("patient_id") is True
    assert is_identifier_column("student_id") is True
    assert is_identifier_column("disease_risk") is False
    assert is_identifier_column("cholesterol") is False

    state = create_initial_state(
        research_id=1,
        research_title="AI in Early Disease Detection",
        research_question="How can AI improve early disease detection using patient health data?",
        research_description="Test identifier exclusion and semantic limitation dedup.",
    )
    lead_upd = run_research_lead(state)
    assert not any("phase 3 api retrieval pending" in obj.lower() for obj in lead_upd["research_objectives"])

    state.update(lead_upd)
    state["dataset_information"] = {
        "name": "sample_health_dataset.csv",
        "available": True,
        "original_row_count": 12,
        "row_count": 11,
        "columns": ["patient_id", "age", "blood_pressure", "cholesterol", "glucose", "disease_risk"],
        "column_descriptions": {
            "patient_id": "categorical",
            "age": "numeric",
            "blood_pressure": "numeric",
            "cholesterol": "numeric",
            "glucose": "numeric",
            "disease_risk": "numeric",
        },
        "relevant_variables": ["patient_id", "age", "blood_pressure", "cholesterol", "glucose"],
    }
    hyp_upd = run_hypothesis_agent(state)
    assert "patient_id" not in hyp_upd["hypothesis_details"]["independent_variables"]
    assert "patient_id" not in hyp_upd["hypothesis_details"]["dependent_variables"]
    assert hyp_upd["hypothesis_details"]["dependent_variables"] == ["disease_risk"]
    assert hyp_upd["hypothesis_details"]["independent_variables"] == ["age", "blood_pressure", "cholesterol"]

    # Feed Critic warnings using slightly different wording than Report Agent fallback checks
    state.update(hyp_upd)
    state.update(
        {
            "literature_results": [{"title": "Real Paper"}],
            "statistical_results": {
                "execution_status": "executed",
                "dataset_name": "sample_health_dataset.csv",
                "data_source_used": "cleaned_csv",
                "row_count_analyzed": 11,
                "visualization_count": 6,
                "ols_regression": {
                    "dependent_variable": "disease_risk",
                    "independent_variables": ["age", "blood_pressure", "cholesterol"],
                    "sample_size": 11,
                    "r_squared": 0.77,
                    "adjusted_r_squared": 0.67,
                    "f_statistic": 7.9,
                    "f_pvalue": 0.01,
                    "coefficients": {"const": -1.0, "age": 0.02, "blood_pressure": 0.01, "cholesterol": 0.001},
                    "std_errors": {"const": 0.4, "age": 0.01, "blood_pressure": 0.01, "cholesterol": 0.002},
                    "p_values": {"const": 0.02, "age": 0.04, "blood_pressure": 0.1, "cholesterol": 0.5},
                    "confidence_intervals": {"const": [-2, 0], "age": [0, 0.04], "blood_pressure": [-0.01, 0.03], "cholesterol": [-0.003, 0.005]},
                    "robust_hc3": {"covariance_type": "HC3", "std_errors": {"const": 0.5}, "t_values": {"const": -2}, "p_values": {"const": 0.05}, "confidence_intervals": {"const": [-2, 0]}, "f_statistic": 6.0, "f_pvalue": 0.02},
                    "residual_diagnostics": {"breusch_pagan_pvalue": 0.02, "condition_number": 4500.0},
                },
            },
            "critic_feedback": {
                "quality_status": "incomplete_pending_inputs",
                "evaluation_summary": "Pending researcher-authored H0 and H1.",
                "identified_weaknesses": [
                    "OLS diagnostic warning: Small sample size (n=11 < 30): statistical power is limited.",
                    "OLS diagnostic warning: Potential heteroscedasticity detected (Breusch-Pagan p=0.02 < 0.05).",
                    "OLS diagnostic warning: High condition number (4500.0): indicates possible multicollinearity.",
                ],
                "suggested_improvements": [],
            },
        }
    )
    rep = run_report_agent(state)
    md = rep["final_report_content"]
    lim_section = md.split("## 12. Limitations")[1].split("## 13. Conclusion")[0]
    assert lim_section.lower().count("small sample size") == 1
    assert lim_section.lower().count("heteroscedasticity") == 1
    assert lim_section.lower().count("condition number") == 1
