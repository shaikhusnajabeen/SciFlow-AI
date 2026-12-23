"""Agent 5: Experiment Agent — experiment planning and statistical protocol design.

Strict rule: Phase 2 handles planning only. NEVER invent measurements,
p-values, regression coefficients, confidence intervals, or significance claims.
"""

from __future__ import annotations

import time
from typing import Any

from pydantic import BaseModel, Field

from app.agents.base import update_state_with_agent_result
from app.services.llm_service import LLMProviderError, LLMService, NoLLMProviderConfiguredError
from app.workflow.state import AgentResult, AgentStatus, ResearchState


class ExperimentPlanLLMOutput(BaseModel):
    overview: str
    statistical_methods: list[str] = Field(min_length=1)
    required_variables: list[str] = Field(default_factory=list)
    analysis_steps: list[str] = Field(min_length=1)
    expected_outputs: list[str] = Field(min_length=1)


def _offline_experiment_plan(state: ResearchState) -> dict[str, Any]:
    h_details = state.get("hypothesis_details") or {}
    dataset_info = state.get("dataset_information") or {}
    indep = list(h_details.get("independent_variables") or [])
    dep = list(h_details.get("dependent_variables") or [])
    methods = list(h_details.get("suggested_statistical_methods") or [])
    if not methods:
        methods = [
            "Descriptive statistics (mean, median, SD, IQR)",
            "Correlation analysis (Pearson / Spearman depending on normality)",
            "Baseline regression or group comparison test (OLS / t-test / ANOVA)",
        ]

    is_researcher_authored = (
        h_details.get("generation_status") == "researcher_authored"
        and h_details.get("researcher_confirmed") is True
    )
    requested_method = str(
        h_details.get("statistical_method")
        or (h_details.get("suggested_statistical_methods") or [""])[0]
    ).strip()

    if is_researcher_authored:
        required_vars = list(dict.fromkeys([*indep, *dep]))
    else:
        required_vars = list(
            dict.fromkeys([*indep, *dep, *list(dataset_info.get("relevant_variables") or [])])
        )
    if not required_vars:
        required_vars = ["Independent variable(s) (TBD)", "Dependent outcome variable (TBD)"]

    plan: dict[str, Any] = {
        "plan_type": "researcher_specified" if is_researcher_authored else "offline_template",
        "experiment_status": "planned_pending_execution",
        "hypothesis_source": "researcher_authored" if is_researcher_authored else "pending_or_ai",
        "overview": (
            "Experimental plan configured from confirmed researcher-authored hypotheses (H0/H1) "
            "and requested variables/statistical method. Numerical calculations run via Python libraries."
            if is_researcher_authored
            else (
                "Template experimental protocol prepared in Phase 2. Numerical calculations, "
                "hypothesis tests, and visualizations will execute in Phase 3 once real data are available."
            )
        ),
        "statistical_methods": methods,
        "required_variables": required_vars,
        "analysis_steps": [
            "Confirm dataset schema, variable scales, and missing-data handling rules.",
            "Compute descriptive statistics and verify distributional assumptions (normality, variance).",
            "Execute pre-specified statistical test(s) with significance threshold alpha = 0.05 (or justified alternative).",
            "Report effect sizes, confidence intervals, and diagnostic checks alongside p-values.",
            "Log reproducible code, random seeds, and preprocessing artifacts.",
        ],
        "expected_outputs": [
            "Descriptive statistics summary table (not yet computed)",
            "Test statistic, p-value, and 95% confidence interval (not yet computed)",
            "Model/diagnostic plots and residual checks (not yet generated)",
        ],
    }
    if requested_method:
        plan["requested_statistical_method"] = requested_method
    return plan


def run_experiment_agent(
    state: ResearchState,
    llm_service: LLMService | None = None,
) -> dict[str, Any]:
    """Build an experiment plan without fabricating numerical results."""
    started = time.perf_counter()
    errors: list[str] = []
    mode = "offline"
    provider_used: str | None = None

    if llm_service is not None and llm_service.is_configured():
        system_prompt = (
            "You are the Experiment Agent. Design a reproducible experimental plan and "
            "recommend appropriate statistical methods based on the hypothesis and dataset metadata. "
            "STRICT RULE: NEVER invent numerical results, p-values, effect sizes, or measurements. "
            "Only describe the plan and expected output structure."
        )
        user_prompt = (
            f"Research Question: {state.get('research_question', '')}\n"
            f"Hypothesis: {state.get('hypothesis', '')}\n"
            f"H0: {state.get('null_hypothesis', '')}\n"
            f"H1: {state.get('alternative_hypothesis', '')}\n"
            f"Dataset Info: {state.get('dataset_information', {})}"
        )
        try:
            llm_out, llm_resp = llm_service.generate_structured(
                system_prompt, user_prompt, ExperimentPlanLLMOutput
            )
            plan = {
                "plan_type": "llm_designed",
                "experiment_status": "planned_pending_execution",
                "overview": llm_out.overview,
                "statistical_methods": llm_out.statistical_methods,
                "required_variables": llm_out.required_variables,
                "analysis_steps": llm_out.analysis_steps,
                "expected_outputs": llm_out.expected_outputs,
            }
            mode = "llm"
            provider_used = llm_resp.provider
        except (NoLLMProviderConfiguredError, LLMProviderError) as exc:
            errors.append(f"LLM unavailable, used offline template experiment plan: {exc}")
            plan = _offline_experiment_plan(state)
    else:
        plan = _offline_experiment_plan(state)

    statistical_results = {
        "execution_status": "not_executed_phase_2",
        "metrics": None,
        "p_values": None,
        "notes": (
            "No real CSV dataset file was attached to this workflow run, so statistical calculations "
            "were not executed and no numerical results were fabricated."
        ),
    }
    visualizations: list[dict[str, Any]] = []
    hypothesis_evaluation: dict[str, Any] = {}

    # Phase 3: Run real Python statistical analysis when a CSV file path is available.
    from pathlib import Path as _Path

    cleaned_path = state.get("cleaned_dataset_file_path")
    raw_path = state.get("dataset_file_path")
    if cleaned_path and _Path(cleaned_path).is_file():
        active_csv_path: str | None = cleaned_path
        data_source_used = "cleaned_csv"
    elif raw_path and _Path(raw_path).is_file():
        active_csv_path = raw_path
        data_source_used = "raw_csv"
    else:
        active_csv_path = None
        data_source_used = "none"
    dataset_name = (state.get("dataset_information") or {}).get("name") or state.get("dataset_original_filename")
    alpha = float(state.get("significance_level") or 0.05)

    if active_csv_path:
        try:
            from app.services.dataset_service import load_dataframe_from_path
            from app.services.statistics_service import (
                compute_correlation_analysis,
                compute_descriptive_statistics,
                compute_ols_regression,
                evaluate_hypothesis_with_results,
                get_numeric_columns,
            )
            from app.services.visualization_service import (
                build_box_plot,
                build_correlation_heatmap,
                build_descriptive_bar_chart,
                build_histogram,
                build_regression_diagnostics_chart,
                build_scatter_plot,
            )

            df = load_dataframe_from_path(active_csv_path)
            from app.agents.data_agent import is_identifier_column

            all_numeric_cols = get_numeric_columns(df)
            numeric_cols = [
                col for col in all_numeric_cols
                if not is_identifier_column(col)
            ]
            h_details = state.get("hypothesis_details") or {}
            is_researcher_authored = (
                h_details.get("generation_status") == "researcher_authored"
                and h_details.get("researcher_confirmed") is True
            )
            requested_method = str(
                h_details.get("statistical_method")
                or (h_details.get("suggested_statistical_methods") or [""])[0]
            ).strip()

            validation_errors: list[str] = []
            req_indep: list[str] = []
            req_dep: str | None = None
            if is_researcher_authored:
                req_indep = [str(c).strip() for c in (h_details.get("independent_variables") or []) if str(c).strip()]
                req_dep_list = [str(c).strip() for c in (h_details.get("dependent_variables") or []) if str(c).strip()]
                if not req_dep_list:
                    validation_errors.append("Researcher-authored hypothesis is missing a dependent variable.")
                elif len(req_dep_list) > 1:
                    validation_errors.append(
                        f"Only one dependent variable is supported for modeling; received {req_dep_list}."
                    )
                else:
                    req_dep = req_dep_list[0]
                if not req_indep:
                    validation_errors.append("Researcher-authored hypothesis is missing independent variables.")
                if req_dep and req_dep.lower() in {c.lower() for c in req_indep}:
                    validation_errors.append(
                        f"Dependent variable '{req_dep}' cannot also be used as an independent variable."
                    )

                for col in [*req_indep, *([req_dep] if req_dep else [])]:
                    if is_identifier_column(col):
                        validation_errors.append(
                            f"Identifier column '{col}' is not permitted as a modeling variable."
                        )
                    elif col not in df.columns:
                        validation_errors.append(
                            f"Selected variable '{col}' was not found in the cleaned dataset columns {list(df.columns)}."
                        )
                    elif col not in all_numeric_cols:
                        validation_errors.append(
                            f"Selected variable '{col}' is non-numeric and cannot be used in the requested quantitative analysis."
                        )

            if validation_errors:
                errors.extend(validation_errors)
                hypothesis_evaluation = evaluate_hypothesis_with_results(
                    null_hypothesis=state.get("null_hypothesis") or "H0: Not provided",
                    alternative_hypothesis=state.get("alternative_hypothesis") or "H1: Not provided",
                    primary_p_value=None,
                    significance_level=alpha,
                    method_used=requested_method or "unspecified",
                )
                statistical_results = {
                    "execution_status": "failed_invalid_variables",
                    "dataset_name": dataset_name,
                    "data_source_used": data_source_used,
                    "row_count_analyzed": int(len(df)),
                    "significance_level": alpha,
                    "hypothesis_source": "researcher_authored",
                    "requested_statistical_method": requested_method,
                    "validation_errors": validation_errors,
                    "hypothesis_evaluation": hypothesis_evaluation,
                    "metrics": None,
                    "p_values": None,
                    "notes": (
                        "Experiment was halted because researcher-specified variables failed validation "
                        "against the cleaned dataset. No variables were substituted and no hypothesis was altered."
                    ),
                }
                plan["experiment_status"] = "failed_invalid_variables"
            elif not numeric_cols:
                statistical_results = {
                    "execution_status": "cannot_execute_no_numeric_columns",
                    "metrics": None,
                    "p_values": None,
                    "notes": "Uploaded CSV contains no numeric columns suitable for quantitative analysis.",
                }
            else:
                desc = compute_descriptive_statistics(df, numeric_cols)
                visualizations.append(build_descriptive_bar_chart(desc))
                visualizations.append(build_histogram(df, numeric_cols[0]))
                visualizations.append(build_box_plot(df, numeric_cols[0]))

                pearson_corr = None
                spearman_corr = None
                ols_result = None
                primary_p: float | None = None
                effect_label: str | None = None
                effect_val: float | None = None
                method_used = "descriptive_statistics"

                if len(numeric_cols) >= 2:
                    pearson_corr = compute_correlation_analysis(
                        df, numeric_cols[:8], method="pearson", significance_level=alpha
                    )
                    spearman_corr = compute_correlation_analysis(
                        df, numeric_cols[:8], method="spearman", significance_level=alpha
                    )
                    visualizations.append(build_correlation_heatmap(pearson_corr))

                    if is_researcher_authored and req_dep and req_indep:
                        dep_var = req_dep
                        indep_vars = list(req_indep)
                    else:
                        dep_candidates = [
                            c for c in (h_details.get("dependent_variables") or []) if c in numeric_cols
                        ]
                        indep_candidates = [
                            c for c in (h_details.get("independent_variables") or []) if c in numeric_cols
                        ]
                        dep_var = dep_candidates[0] if dep_candidates else numeric_cols[-1]
                        indep_vars = [c for c in indep_candidates if c != dep_var]
                        if not indep_vars:
                            indep_vars = [c for c in numeric_cols if c != dep_var][:3]

                    method_lower = requested_method.lower()
                    wants_spearman_only = (
                        is_researcher_authored
                        and "spearman" in method_lower
                        and "ols" not in method_lower
                        and "regression" not in method_lower
                    )
                    wants_pearson_only = (
                        is_researcher_authored
                        and "pearson" in method_lower
                        and "ols" not in method_lower
                        and "regression" not in method_lower
                    )
                    wants_unimplemented = is_researcher_authored and bool(requested_method) and not (
                        wants_spearman_only
                        or wants_pearson_only
                        or (
                            ("ols" in method_lower or "linear regression" in method_lower or "regression" in method_lower)
                            and "logistic" not in method_lower
                        )
                    )

                    def _find_pair(corr_res: dict[str, Any] | None, a: str, b: str) -> dict[str, Any] | None:
                        for item in (corr_res or {}).get("pairwise_results") or []:
                            pair = {item.get("variable_x"), item.get("variable_y")}
                            if pair == {a, b}:
                                return item
                        return None

                    reg_line = None
                    if wants_spearman_only:
                        pair = _find_pair(spearman_corr, indep_vars[0], dep_var)
                        if pair:
                            primary_p = pair.get("p_value")
                            effect_label = "spearman_rho"
                            effect_val = pair.get("coefficient")
                        method_used = "spearman_correlation"
                    elif wants_pearson_only:
                        pair = _find_pair(pearson_corr, indep_vars[0], dep_var)
                        if pair:
                            primary_p = pair.get("p_value")
                            effect_label = "pearson_r"
                            effect_val = pair.get("coefficient")
                        method_used = "pearson_correlation"
                    elif wants_unimplemented:
                        errors.append(
                            f"Requested statistical method '{requested_method}' is not currently implemented; "
                            "only descriptive and correlation summaries were computed without substituting a different hypothesis test."
                        )
                        primary_p = None
                        effect_label = None
                        effect_val = None
                        method_used = requested_method
                    else:
                        try:
                            ols_result = compute_ols_regression(
                                df,
                                dependent_variable=dep_var,
                                independent_variables=indep_vars,
                                missing_policy="drop",
                                significance_level=alpha,
                            )
                            visualizations.append(build_regression_diagnostics_chart(ols_result))
                            primary_p = ols_result.get("f_pvalue")
                            effect_label = "r_squared"
                            effect_val = ols_result.get("r_squared")
                            method_used = "ols_regression"
                            if len(indep_vars) == 1:
                                reg_line = {
                                    "intercept": ols_result["coefficients"].get("const"),
                                    "slope": ols_result["coefficients"].get(indep_vars[0]),
                                }
                        except Exception as reg_exc:
                            errors.append(f"OLS regression skipped: {reg_exc}")
                            first_pair = (pearson_corr.get("pairwise_results") or [{}])[0]
                            primary_p = first_pair.get("p_value")
                            effect_label = "pearson_r"
                            effect_val = first_pair.get("coefficient")
                            method_used = "pearson_correlation"

                    visualizations.append(
                        build_scatter_plot(df, indep_vars[0], dep_var, regression_line=reg_line)
                    )

                hypothesis_evaluation = evaluate_hypothesis_with_results(
                    null_hypothesis=state.get("null_hypothesis") or "H0: No effect",
                    alternative_hypothesis=state.get("alternative_hypothesis") or "H1: Non-zero effect",
                    primary_p_value=primary_p,
                    effect_size_label=effect_label,
                    effect_size_value=effect_val,
                    significance_level=alpha,
                    method_used=method_used,
                )

                # Use LLM strictly to explain already-calculated results (never compute numbers!).
                llm_interpretation = None
                if llm_service is not None and llm_service.is_configured():
                    try:
                        interp_resp = llm_service.generate_text(
                            "You are the Experiment Agent. Interpret ONLY the provided Python-calculated "
                            "statistical results cautiously. Distinguish correlation from causation, "
                            "statistical significance from practical significance, and mention any model warnings. "
                            "Do NOT invent any new numbers.",
                            f"Hypothesis Evaluation: {hypothesis_evaluation}\n"
                            f"OLS R2/adjR2/p: {None if not ols_result else {'r2': ols_result['r_squared'], 'adj_r2': ols_result['adjusted_r_squared'], 'f_p': ols_result['f_pvalue'], 'warnings': ols_result['model_warnings']}}\n"
                            f"Correlation Pairwise: {None if not pearson_corr else pearson_corr.get('pairwise_results', [])[:5]}",
                        )
                        llm_interpretation = interp_resp.content
                        mode = "llm"
                        provider_used = interp_resp.provider
                    except (NoLLMProviderConfiguredError, LLMProviderError) as exc:
                        errors.append(f"LLM interpretation unavailable; returning raw computed statistics: {exc}")

                statistical_results = {
                    "execution_status": "executed",
                    "dataset_name": dataset_name,
                    "data_source_used": data_source_used,
                    "row_count_analyzed": int(len(df)),
                    "significance_level": alpha,
                    "hypothesis_source": "researcher_authored" if is_researcher_authored else h_details.get("source", "pending_or_ai"),
                    "requested_statistical_method": requested_method or method_used,
                    "descriptive_statistics": desc,
                    "pearson_correlation": pearson_corr,
                    "spearman_correlation": spearman_corr,
                    "ols_regression": ols_result,
                    "hypothesis_evaluation": hypothesis_evaluation,
                    "llm_interpretation": llm_interpretation,
                    "visualization_count": len(visualizations),
                    "visualization_titles": [
                        f"{v.get('title', 'Chart')} (`{v.get('chart_type', 'chart')}`)"
                        for v in visualizations
                    ],
                    "notes": "All numerical results were computed via Pandas, NumPy, SciPy, and Statsmodels.",
                }
                plan["experiment_status"] = "executed"
        except Exception as exc:
            errors.append(f"Statistical execution error: {type(exc).__name__}: {exc}")
            statistical_results = {
                "execution_status": "failed",
                "metrics": None,
                "p_values": None,
                "notes": f"Statistical analysis failed safely: {exc}",
            }

    elapsed = time.perf_counter() - started
    exec_label = statistical_results.get("execution_status", "planned")
    summary = (
        f"Executed real statistical analysis ({exec_label}) with {len(visualizations)} Plotly chart(s)."
        if active_csv_path and exec_label == "executed"
        else f"Prepared {plan['plan_type']} experiment plan with {len(plan['statistical_methods'])} statistical method(s); execution status={exec_label}."
    )
    result = AgentResult(
        agent_name="experiment_agent",
        status=AgentStatus.COMPLETED,
        summary=summary,
        output={
            "experiment_plan": plan,
            "statistical_results": statistical_results,
            "hypothesis_evaluation": hypothesis_evaluation,
            "visualization_count": len(visualizations),
        },
        errors=errors,
        execution_time=round(elapsed, 4),
        execution_mode=mode,
        provider_used=provider_used,
    )
    return update_state_with_agent_result(
        state,
        result,
        {
            "experiment_plan": plan,
            "statistical_results": statistical_results,
            "hypothesis_evaluation": hypothesis_evaluation,
            "visualizations": visualizations,
        },
    )
