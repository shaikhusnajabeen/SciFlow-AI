"""Agent 7: Report Agent — structured 14-section scientific report synthesis.

Produces all 14 required sections from verified upstream state:
- Never fabricates H0, H1, citations, or statistical results.
- Clearly reflects offline mode when Hypothesis Agent is intentionally skipped.
- Distinguishes completed statistical analyses from recommended future work.
"""

from __future__ import annotations

import time
from typing import Any

from app.agents.base import update_state_with_agent_result
from app.services.llm_service import LLMService
from app.workflow.state import AgentResult, AgentStatus, ResearchState


REQUIRED_REPORT_SECTIONS: tuple[str, ...] = (
    "1. Research Title",
    "2. Abstract",
    "3. Introduction",
    "4. Literature Review",
    "5. Research Problem",
    "6. Research Objectives",
    "7. Hypothesis",
    "8. Methodology",
    "9. Experimental Plan",
    "10. Results",
    "11. Discussion",
    "12. Limitations",
    "13. Conclusion",
    "14. References",
)


def _format_list(items: list[str], fallback: str) -> str:
    if not items:
        return fallback
    return "\n".join(f"- {item}" for item in items)


def _dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for raw in items:
        text = str(raw).strip()
        if text and text not in seen:
            seen.add(text)
            out.append(text)
    return out


def _has_topic(items: list[str], keywords: tuple[str, ...]) -> bool:
    """Return True if any existing item already covers the given limitation topic."""
    for item in items:
        lower = item.lower()
        if any(kw in lower for kw in keywords):
            return True
    return False


def _fmt_val(value: Any) -> str:
    return "—" if value is None else str(value)


def _build_executed_experimental_plan_md(
    exp_plan: dict[str, Any],
    stat_results: dict[str, Any],
    hypothesis_pending: bool,
) -> str:
    completed_items: list[str] = [
        "Descriptive statistics (count, mean, median, mode, min, max, range, variance, SD, Q1, Q3, IQR) — **Completed**."
    ]
    if stat_results.get("pearson_correlation"):
        completed_items.append("Pearson correlation matrix and pairwise p-values — **Completed**.")
    if stat_results.get("spearman_correlation"):
        completed_items.append("Spearman rank correlation matrix and pairwise p-values — **Completed**.")
    ols = stat_results.get("ols_regression") or {}
    if ols:
        hc3_note = " with HC3 robust standard errors" if ols.get("robust_hc3") else ""
        completed_items.append(
            f"OLS regression (`{ols.get('dependent_variable')}` ~ `{', '.join(ols.get('independent_variables') or [])}`){hc3_note} "
            "and residual diagnostics (Jarque-Bera, Durbin-Watson, Breusch-Pagan, condition number) — **Completed**."
        )
    viz_count = int(stat_results.get("visualization_count") or 0)
    if viz_count > 0:
        completed_items.append(
            f"Interactive Plotly visualization generation ({viz_count} chart(s)) — **Completed**."
        )

    future_items: list[str] = []
    if hypothesis_pending:
        future_items.append(
            "Define researcher-authored null (H0) and alternative (H1) hypotheses and re-evaluate target variables explicitly."
        )
    future_items.extend(
        [
            "Collect a larger, more representative sample to increase statistical power and stabilize diagnostic tests.",
            "Assess predictor scaling (centering/standardization) and VIF to address any multicollinearity or high condition number.",
            "Validate exploratory findings using out-of-sample cross-validation or an independent replication dataset.",
        ]
    )
    extra_methods = [
        m for m in (exp_plan.get("statistical_methods") or [])
        if isinstance(m, str) and m.strip()
    ]
    req_vars = list(exp_plan.get("required_variables") or [])

    parts = [
        "**Execution Status:** Executed via Python scientific libraries (Pandas, NumPy, SciPy, Statsmodels, Plotly). "
        "This section distinguishes completed analyses from recommended future experiments.",
        "",
        "**Completed Analyses:**",
        _format_list(completed_items, "- None executed."),
        "",
        "**Recommended Future Experiments:**",
        _format_list(future_items, "- None noted."),
    ]
    if req_vars:
        parts.extend(["", f"**Variables Evaluated:** {', '.join(req_vars)}"])
    if extra_methods:
        parts.extend(["", "**Configured Protocol Methods:**", _format_list(extra_methods, "- None.")])
    return "\n".join(parts)


def _build_executed_results_md(
    stat_results: dict[str, Any],
    dataset_info: dict[str, Any],
    hypothesis_pending: bool,
) -> str:
    ols = stat_results.get("ols_regression") or {}
    pearson = stat_results.get("pearson_correlation") or {}
    spearman = stat_results.get("spearman_correlation") or {}
    desc = (stat_results.get("descriptive_statistics") or {}).get("summary") or {}
    hyp_eval = stat_results.get("hypothesis_evaluation") or {}
    viz_count = int(stat_results.get("visualization_count") or 0)
    viz_titles = list(stat_results.get("visualization_titles") or [])

    lines = [
        f"- **Dataset Analyzed:** `{stat_results.get('dataset_name') or dataset_info.get('name') or 'uploaded dataset'}` "
        f"(source=`{stat_results.get('data_source_used', 'csv')}`, "
        f"original rows={_fmt_val(dataset_info.get('original_row_count', dataset_info.get('row_count')))}, "
        f"analyzed rows={_fmt_val(stat_results.get('row_count_analyzed', dataset_info.get('row_count')))})",
        f"- **Significance Level (alpha):** `{stat_results.get('significance_level', 0.05)}`",
        f"- **Visualizations Generated:** {viz_count} Plotly chart(s)",
    ]
    if viz_titles:
        lines.append("\n**Generated Visualizations:**")
        lines.extend(f"- {title}" for title in viz_titles)

    if desc:
        lines.extend(
            [
                "",
                "**Descriptive Statistics:**",
                "| Variable | n | Mean | Median | SD | Min | Max | IQR |",
                "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
            ]
        )
        for col, s in desc.items():
            lines.append(
                f"| `{col}` | {_fmt_val(s.get('count'))} | {_fmt_val(s.get('mean'))} | "
                f"{_fmt_val(s.get('median'))} | {_fmt_val(s.get('std_dev'))} | "
                f"{_fmt_val(s.get('min'))} | {_fmt_val(s.get('max'))} | {_fmt_val(s.get('iqr'))} |"
            )

    def _append_corr_summary(label: str, corr_obj: dict[str, Any]) -> None:
        pairs = list(corr_obj.get("pairwise_results") or [])
        if not pairs:
            return
        ranked = sorted(
            pairs,
            key=lambda p: abs(p["coefficient"]) if isinstance(p.get("coefficient"), (int, float)) else -1.0,
            reverse=True,
        )[:6]
        lines.extend(["", f"**{label} Correlation Highlights** *(association ≠ causation)*:"])
        for pair in ranked:
            lines.append(
                f"- `{pair.get('variable_x')}` ↔ `{pair.get('variable_y')}`: "
                f"n={_fmt_val(pair.get('n'))}, r={_fmt_val(pair.get('coefficient'))}, "
                f"p={_fmt_val(pair.get('p_value'))} ({pair.get('strength', 'undefined')})"
            )

    _append_corr_summary("Pearson", pearson)
    _append_corr_summary("Spearman", spearman)

    if ols:
        lines.extend(
            [
                "",
                f"**OLS Regression (`{ols.get('dependent_variable')}` ~ `{', '.join(ols.get('independent_variables') or [])}`):**",
                f"- Sample size: `n={_fmt_val(ols.get('sample_size'))}` | "
                f"`R²={_fmt_val(ols.get('r_squared'))}` | "
                f"`Adjusted R²={_fmt_val(ols.get('adjusted_r_squared'))}` | "
                f"`F={_fmt_val(ols.get('f_statistic'))}` | "
                f"`F p-value={_fmt_val(ols.get('f_pvalue'))}`",
                "",
                "| Term | Coefficient | Std. Error | p-value | 95% CI |",
                "| :--- | :---: | :---: | :---: | :---: |",
            ]
        )
        coeffs = ols.get("coefficients") or {}
        ses = ols.get("std_errors") or {}
        pvals = ols.get("p_values") or {}
        cis = ols.get("confidence_intervals") or {}
        for term in coeffs:
            ci = cis.get(term) or [None, None]
            lines.append(
                f"| `{term}` | {_fmt_val(coeffs.get(term))} | {_fmt_val(ses.get(term))} | "
                f"{_fmt_val(pvals.get(term))} | [{_fmt_val(ci[0])}, {_fmt_val(ci[1])}] |"
            )

        hc3 = ols.get("robust_hc3")
        if isinstance(hc3, dict) and hc3.get("std_errors"):
            lines.extend(
                [
                    "",
                    "**HC3 Heteroscedasticity-Consistent Robust Standard Errors:**",
                    f"- {hc3.get('applied_reason', 'Computed using HC3 covariance estimator.')}",
                    f"- Robust `F={_fmt_val(hc3.get('f_statistic'))}` | Robust `p-value={_fmt_val(hc3.get('f_pvalue'))}`",
                    "",
                    "| Term | HC3 SE | HC3 t | HC3 p-value | HC3 95% CI |",
                    "| :--- | :---: | :---: | :---: | :---: |",
                ]
            )
            h_ses = hc3.get("std_errors") or {}
            h_ts = hc3.get("t_values") or {}
            h_ps = hc3.get("p_values") or {}
            h_cis = hc3.get("confidence_intervals") or {}
            for term in h_ses:
                ci = h_cis.get(term) or [None, None]
                lines.append(
                    f"| `{term}` | {_fmt_val(h_ses.get(term))} | {_fmt_val(h_ts.get(term))} | "
                    f"{_fmt_val(h_ps.get(term))} | [{_fmt_val(ci[0])}, {_fmt_val(ci[1])}] |"
                )

        diag = ols.get("residual_diagnostics") or {}
        lines.extend(
            [
                "",
                "**Residual & Model Diagnostics:**",
                f"- Jarque-Bera (normality): stat=`{_fmt_val(diag.get('jarque_bera_stat'))}`, p=`{_fmt_val(diag.get('jarque_bera_pvalue'))}`",
                f"- Durbin-Watson (autocorrelation): `{_fmt_val(diag.get('durbin_watson'))}`",
                f"- Breusch-Pagan (heteroscedasticity): stat=`{_fmt_val(diag.get('breusch_pagan_stat'))}`, p=`{_fmt_val(diag.get('breusch_pagan_pvalue'))}`",
                f"- Condition number (scaling / multicollinearity): `{_fmt_val(diag.get('condition_number'))}`",
            ]
        )

    if hyp_eval:
        note_prefix = (
            " *(Note: researcher-authored H0/H1 are still pending; test evaluated the default exploratory model specification.)*"
            if hypothesis_pending
            else ""
        )
        lines.extend(
            [
                "",
                f"**Exploratory Hypothesis Test Summary (`alpha={hyp_eval.get('significance_level')}`):**{note_prefix}",
                f"- Method: `{hyp_eval.get('method_used', '—')}` | Decision: `{hyp_eval.get('decision', 'inconclusive')}` | "
                f"p-value: `{_fmt_val(hyp_eval.get('p_value'))}`",
                f"- {hyp_eval.get('interpretation', '')}",
            ]
        )

    if stat_results.get("llm_interpretation"):
        lines.extend(["", f"**LLM Interpretation (grounded in computed outputs):**\n{stat_results['llm_interpretation']}"])

    return "\n".join(lines)


def _build_discussion_md(
    stat_results: dict[str, Any],
    critic: dict[str, Any],
    lit_count: int,
    hypothesis_pending: bool,
) -> str:
    lines = [
        f"**Critic Agent Evaluation ({critic.get('quality_status', 'pending')}):** "
        f"{critic.get('evaluation_summary', 'Not yet evaluated.')}"
    ]
    if stat_results.get("execution_status") != "executed":
        lines.append(
            "\nEmpirical interpretation is withheld until statistical experiments are executed on validated datasets."
        )
        return "\n".join(lines)

    ols = stat_results.get("ols_regression") or {}
    pearson = stat_results.get("pearson_correlation") or {}
    n_obs = stat_results.get("row_count_analyzed")
    insights: list[str] = []

    if ols:
        dep = ols.get("dependent_variable")
        r2 = ols.get("r_squared")
        adj_r2 = ols.get("adjusted_r_squared")
        f_p = ols.get("f_pvalue")
        insights.append(
            f"The exploratory OLS model for `{dep}` (n={_fmt_val(n_obs)}) yielded `R²={_fmt_val(r2)}` "
            f"(Adjusted `R²={_fmt_val(adj_r2)}`, F-test p=`{_fmt_val(f_p)}`). "
            "Model fit alone does not establish causality or guarantee out-of-sample generalization."
        )
        diag = ols.get("residual_diagnostics") or {}
        if ols.get("robust_hc3"):
            insights.append(
                f"Breusch-Pagan (p=`{_fmt_val(diag.get('breusch_pagan_pvalue'))}`) suggested potential heteroscedasticity; "
                "therefore HC3 robust standard errors are reported alongside classical OLS estimates."
            )
        if isinstance(diag.get("condition_number"), (int, float)) and diag["condition_number"] > 1000:
            insights.append(
                f"The elevated condition number (`{diag['condition_number']}`) signals possible multicollinearity "
                "or unscaled predictor units, so individual coefficients should be interpreted cautiously."
            )
    if pearson.get("pairwise_results"):
        insights.append(
            "Observed Pearson and Spearman correlations quantify statistical association only and must not be interpreted as causal evidence."
        )
    if isinstance(n_obs, int) and n_obs < 30:
        insights.append(
            f"Because the analyzed sample is small (n={n_obs} < 30), statistical power is limited, confidence intervals are wide, "
            "and diagnostic tests are fragile."
        )
    if hypothesis_pending:
        insights.append(
            "Because the Hypothesis Agent was intentionally skipped in offline mode, no pre-registered or AI-generated H0/H1 "
            "was tested; statistical significance (`p < alpha`) must be distinguished from practical significance and domain relevance."
        )
    if lit_count > 0:
        insights.append(
            f"These exploratory findings should be contextualized against the {lit_count} retrieved scholarly source(s) listed in Section 14 "
            "(note that targeted API retrieval is not a complete systematic review)."
        )
    if any("dataset scope limitation" in str(w).lower() for w in (critic.get("identified_weaknesses") or [])):
        insights.append(
            "This dataset contains no AI/ML model-comparison or diagnostic accuracy metrics; therefore these results "
            "do **not** provide evidence that artificial intelligence or machine learning improves early disease detection."
        )

    lines.append("")
    lines.extend(f"- {item}" for item in insights)
    return "\n".join(lines)


def run_report_agent(
    state: ResearchState,
    llm_service: LLMService | None = None,
) -> dict[str, Any]:
    """Assemble a 14-section research report from verified state without fabrication."""
    started = time.perf_counter()
    del llm_service  # Report Agent preserves exact upstream state without fabricating text.

    title = state.get("research_title") or "Untitled Research Project"
    question = state.get("research_question") or "Not specified"
    description = state.get("research_description") or "Not specified"
    topic = state.get("research_topic") or title
    objectives = list(state.get("research_objectives") or [])
    lit_results = list(state.get("literature_results") or [])
    lit_summary = state.get("literature_summary") or "Literature retrieval is pending."
    lit_queries = list(state.get("literature_search_queries") or [])
    lit_gaps = list(state.get("research_gaps") or [])
    refs = list(state.get("literature_references") or [])
    dataset_info = state.get("dataset_information") or {}
    h_details = state.get("hypothesis_details") or {}
    exp_plan = state.get("experiment_plan") or {}
    stat_results = state.get("statistical_results") or {}
    critic = state.get("critic_feedback") or {}
    exec_mode = state.get("execution_mode") or "offline"

    stats_executed = stat_results.get("execution_status") == "executed"
    hypothesis_researcher_authored = (
        h_details.get("generation_status") == "researcher_authored"
        and h_details.get("generated_by_ai") is False
    )
    hypothesis_pending = (
        not hypothesis_researcher_authored
        and (
            h_details.get("generation_status") == "pending_llm_configuration"
            or (state.get("agent_status") or {}).get("hypothesis_agent") == AgentStatus.SKIPPED.value
        )
    )
    hypothesis_origin_label = (
        "Researcher-authored (not AI-generated)"
        if hypothesis_researcher_authored
        else "Pending researcher input (not AI-generated)"
        if hypothesis_pending
        else "AI-generated draft (unvalidated)"
        if h_details.get("generated_by_ai") is True
        else "Drafted"
    )

    hypothesis = (
        "Not AI-generated — Hypothesis Agent was intentionally skipped in offline mode. Researcher input is pending."
        if hypothesis_pending
        else (state.get("hypothesis") or "Pending formulation.")
    )
    null_h = (
        "Pending researcher-authored null hypothesis (H0). No hypothesis was fabricated."
        if hypothesis_pending
        else (state.get("null_hypothesis") or "Pending formulation.")
    )
    alt_h = (
        "Pending researcher-authored alternative hypothesis (H1). No hypothesis was fabricated."
        if hypothesis_pending
        else (state.get("alternative_hypothesis") or "Pending formulation.")
    )

    incomplete_sections: list[str] = []
    if not lit_results:
        incomplete_sections.append("Literature Review & References (no scholarly papers retrieved or supplied)")
    if not dataset_info.get("available"):
        incomplete_sections.append("Methodology — Dataset Profiling (no dataset uploaded yet)")
    if hypothesis_pending:
        incomplete_sections.append(
            "Hypothesis (intentionally skipped in offline mode; researcher-authored H0 and H1 pending)"
        )
    if not stats_executed:
        incomplete_sections.append("Results & Empirical Discussion (statistical execution not yet completed)")

    has_limitations_status = critic.get("quality_status") in {
        "exploratory_limitations_noted",
        "incomplete_pending_inputs",
        "max_revisions_reached",
    }
    report_type = "preliminary_report" if incomplete_sections or has_limitations_status else "complete_research_report"
    if report_type == "preliminary_report":
        if stats_executed and lit_results and dataset_info.get("available") and hypothesis_pending:
            banner = (
                "> **PRELIMINARY RESEARCH REPORT** — Generated in "
                f"`execution_mode={exec_mode}`. Literature retrieval, dataset cleaning, and statistical analyses are **completed**, "
                "but researcher-authored **H0 and H1 hypotheses remain pending**."
            )
        elif stats_executed and lit_results and dataset_info.get("available") and hypothesis_researcher_authored:
            banner = (
                "> **PRELIMINARY RESEARCH REPORT** — Generated in "
                f"`execution_mode={exec_mode}`. Literature retrieval, dataset cleaning, statistical analyses, and confirmed "
                "**researcher-authored (not AI-generated) H0/H1 hypotheses** are included. "
                f"Critic status: `{critic.get('quality_status', 'pending')}` — documented limitations apply."
            )
        else:
            banner = (
                "> **PRELIMINARY RESEARCH REPORT** — Generated in "
                f"`execution_mode={exec_mode}`. Completed analyses use real retrieved papers, "
                "cleaned CSV data, and Python statistical calculations; incomplete items are explicitly flagged."
            )
    else:
        banner = "> **RESEARCH REPORT** — Generated with retrieved literature, cleaned dataset metadata, hypotheses, and computed statistical results."

    if refs:
        ref_lines: list[str] = []
        for ref in refs:
            doi_part = f" DOI: {ref['doi']}." if ref.get("doi") and ref.get("doi") != "Not provided" else ""
            url_part = f" URL: {ref['source_url']}" if ref.get("source_url") else ""
            ref_lines.append(
                f"{ref['index']}. {ref['title']} — {ref['authors']} ({ref['year']}). "
                f"Source: {ref['source']}.{doi_part}{url_part}"
            )
        refs_md = "\n".join(ref_lines)
    else:
        refs_md = "No references cited yet."

    weaknesses = _dedupe(list(critic.get("identified_weaknesses") or []))
    improvements = _dedupe(list(critic.get("suggested_improvements") or []))

    # Add key statistical limitations only if Critic did not already capture that exact topic.
    if stats_executed:
        ols_lim = stat_results.get("ols_regression") or {}
        n_obs = stat_results.get("row_count_analyzed")
        diag = ols_lim.get("residual_diagnostics") or {}
        if isinstance(n_obs, int) and n_obs < 30 and not _has_topic(weaknesses, ("small sample",)):
            weaknesses.append(f"Small sample size (n={n_obs} < 30): limited statistical power and fragile asymptotic diagnostics.")
        if ols_lim.get("robust_hc3") and not _has_topic(weaknesses, ("heteroscedasticity", "breusch-pagan")):
            weaknesses.append(f"Potential heteroscedasticity detected (Breusch-Pagan p={_fmt_val(diag.get('breusch_pagan_pvalue'))}); HC3 robust standard errors reported.")
        if isinstance(diag.get("condition_number"), (int, float)) and diag["condition_number"] > 1000 and not _has_topic(weaknesses, ("condition number", "multicollinearity")):
            weaknesses.append(f"Possible multicollinearity / unscaled predictors (condition number={diag['condition_number']}).")
        weaknesses = _dedupe(weaknesses)

    # Derive consistent variable roles (always excluding record identifiers like patient_id).
    from app.agents.data_agent import is_identifier_column

    ols_for_vars = stat_results.get("ols_regression") or {}
    if ols_for_vars.get("dependent_variable") and ols_for_vars.get("independent_variables"):
        display_indep_vars = [
            c for c in ols_for_vars["independent_variables"] if not is_identifier_column(str(c))
        ]
        display_dep_vars = [str(ols_for_vars["dependent_variable"])]
    else:
        display_indep_vars = [
            c for c in (h_details.get("independent_variables") or [])
            if not is_identifier_column(str(c))
        ]
        display_dep_vars = [
            c for c in (h_details.get("dependent_variables") or [])
            if not is_identifier_column(str(c))
        ]

    identifier_cols = _dedupe(
        [
            *[str(c) for c in (dataset_info.get("identifier_columns") or [])],
            *[str(c) for c in (dataset_info.get("columns") or []) if is_identifier_column(str(c))],
        ]
    )

    if stats_executed:
        exp_plan_md = _build_executed_experimental_plan_md(exp_plan, stat_results, hypothesis_pending)
        results_section_md = _build_executed_results_md(stat_results, dataset_info, hypothesis_pending)
    else:
        exp_plan_md = "\n".join(
            [
                exp_plan.get("overview", "Experimental plan pending."),
                "",
                "**Recommended Statistical Methods:**",
                _format_list(list(exp_plan.get("statistical_methods") or []), "- Pending method selection."),
                "",
                "**Analysis Steps:**",
                _format_list(list(exp_plan.get("analysis_steps") or []), "- Pending experiment steps."),
                "",
                "**Expected Outputs (Pending Execution):**",
                _format_list(list(exp_plan.get("expected_outputs") or []), "- Pending execution."),
            ]
        )
        results_section_md = stat_results.get(
            "notes",
            "Statistical execution has not yet occurred. No numerical results are reported.",
        )

    discussion_md = _build_discussion_md(stat_results, critic, len(lit_results), hypothesis_pending)

    # Honest, completed-work abstract and conclusion.
    completed_summary_parts: list[str] = []
    if lit_results:
        completed_summary_parts.append(f"retrieved and cited {len(lit_results)} scholarly paper(s)")
    if dataset_info.get("available"):
        orig_n = dataset_info.get("original_row_count", dataset_info.get("row_count"))
        final_n = dataset_info.get("row_count")
        completed_summary_parts.append(
            f"loaded cleaned dataset `{dataset_info.get('name', 'dataset')}` ({orig_n} → {final_n} rows)"
        )
    if stats_executed:
        viz_n = int(stat_results.get("visualization_count") or 0)
        completed_summary_parts.append(
            f"executed descriptive, correlation, and regression analyses with {viz_n} Plotly visualization(s)"
        )

    if completed_summary_parts:
        completed_prose = "The workflow " + ", ".join(completed_summary_parts) + "."
    else:
        completed_prose = "The workflow completed initial project planning."

    pending_prose = (
        " Researcher-authored H0 and H1 hypotheses remain pending because the Hypothesis Agent was intentionally skipped in offline mode."
        if hypothesis_pending
        else (
            " Hypotheses (H0 and H1) are researcher-authored (not AI-generated)."
            if hypothesis_researcher_authored
            else ""
        )
    )

    abstract_md = (
        f"This **{'preliminary' if report_type == 'preliminary_report' else 'completed'}** report documents the "
        f"seven-agent research workflow (`execution_mode={exec_mode}`) for the question: *\"{question}\"*. "
        f"{completed_prose}{pending_prose} Critic quality status: `{critic.get('quality_status', 'pending')}`. "
        "No hypotheses, citations, or statistical results were fabricated."
    )

    scope_gap_warning = any(
        "dataset scope limitation" in str(w).lower() for w in weaknesses
    )
    scope_conclusion_note = (
        " The analyzed dataset contains no AI/ML model-comparison or diagnostic accuracy metrics, so these findings do **not** establish that AI improves early disease detection."
        if scope_gap_warning
        else ""
    )

    if stats_executed:
        conclusion_md = (
            f"{completed_prose} Quality evaluation completed across {int(state.get('revision_count') or 0)} revision cycle(s) "
            f"with Critic status `{critic.get('quality_status', 'pending')}`. "
            + (
                "Findings remain **preliminary and exploratory** because researcher-authored H0 and H1 are still pending and "
                "documented statistical limitations (such as sample size, heteroscedasticity, or condition number) must be addressed before making generalizable claims."
                if hypothesis_pending
                else (
                    "Findings remain **preliminary and exploratory** under the documented statistical and dataset limitations, "
                    "using confirmed researcher-authored (not AI-generated) H0 and H1 hypotheses."
                    if hypothesis_researcher_authored and has_limitations_status
                    else "Interpret statistical outputs alongside the documented assumptions, diagnostics, and limitations."
                )
            )
            + scope_conclusion_note
        )
    else:
        conclusion_md = (
            f"{completed_prose} Empirical statistical execution has not yet completed; upload a valid CSV dataset and run "
            "analysis before drawing conclusions."
        )

    report_markdown = f"""# {title}

{banner}

## 1. Research Title
{title} (Topic: {topic})

## 2. Abstract
{abstract_md}

## 3. Introduction
{description}

## 4. Literature Review
{lit_summary}

**Prepared Search Queries:**
{_format_list(lit_queries, "- Pending query formulation.")}

**Identified Research Gaps:**
{_format_list(lit_gaps, "- Pending literature synthesis.")}

## 5. Research Problem
{question}

## 6. Research Objectives
{_format_list(objectives, "- Objectives pending Research Lead Agent output.")}

## 7. Hypothesis
- **Hypothesis Origin:** {hypothesis_origin_label} (`generated_by_ai={bool(h_details.get('generated_by_ai', False))}`)
- **Hypothesis Generation Status:** `{'skipped_offline_researcher_input_pending' if hypothesis_pending else h_details.get('generation_status', 'drafted')}`
- **Research Hypothesis:** {hypothesis}
- **Null Hypothesis (H0):** {null_h}
- **Alternative Hypothesis (H1):** {alt_h}
- **Independent Variables (Regression Predictors):** {', '.join(display_indep_vars) if display_indep_vars else 'Pending'}
- **Dependent Variable (Outcome):** {', '.join(display_dep_vars) if display_dep_vars else 'Pending'}
- **Statistical Method Specified:** {h_details.get('statistical_method') or (', '.join(h_details.get('suggested_statistical_methods') or []) or 'Pending')}
- **Rationale:** {h_details.get('reasoning') or 'Not provided.'}
- **Record Identifier(s) (Excluded from Modeling):** {', '.join(identifier_cols) if identifier_cols else 'None detected'}
- **Validation Status:** `{h_details.get('validation_status', 'unvalidated_pending_experiment')}`

## 8. Methodology
- **Dataset:** `{dataset_info.get('name', 'Not uploaded')}` (`{dataset_info.get('dataset_status', 'pending_upload')}`, source=`{dataset_info.get('source_version', 'none')}`)
- **Rows:** {dataset_info.get('original_row_count', dataset_info.get('row_count', 'N/A'))} original → {dataset_info.get('row_count', 'N/A')} analyzed
- **Columns:** {', '.join(dataset_info.get('columns') or ['None available yet'])}
- **Record Identifiers (excluded from modeling):** {', '.join(identifier_cols) if identifier_cols else 'None detected'}
- **Cleaning Transformations Applied:**
{_format_list(list((state.get('cleaned_dataset_information') or {}).get('transformations_performed') or []), "- None recorded.")}
- **Data Quality Observations:**
{_format_list(list(dataset_info.get('data_quality_observations') or []), "- Pending dataset upload.")}

## 9. Experimental Plan
{exp_plan_md}

## 10. Results
**Execution Status:** `{stat_results.get('execution_status', 'not_executed_phase_2')}`

{results_section_md}

## 11. Discussion
{discussion_md}

## 12. Limitations
**Incomplete Sections:**
{_format_list(incomplete_sections, "- None flagged.")}

**Critic-Identified Weaknesses:**
{_format_list(weaknesses, "- None recorded.")}

**Suggested Improvements:**
{_format_list(improvements, "- None recorded.")}

## 13. Conclusion
{conclusion_md}

## 14. References
{refs_md}
"""

    metadata = {
        "report_type": report_type,
        "sections": list(REQUIRED_REPORT_SECTIONS),
        "incomplete_sections": incomplete_sections,
        "quality_status": critic.get("quality_status", "pending"),
        "execution_mode": exec_mode,
        "revision_count": int(state.get("revision_count") or 0),
        "hypothesis_source": "researcher_authored" if hypothesis_researcher_authored else h_details.get("source", "pending_or_ai"),
        "hypothesis_generated_by_ai": bool(h_details.get("generated_by_ai", False)),
    }

    elapsed = time.perf_counter() - started
    summary = (
        f"Generated 14-section {report_type.replace('_', ' ')} "
        f"({len(incomplete_sections)} incomplete section(s) flagged)."
    )
    result = AgentResult(
        agent_name="report_agent",
        status=AgentStatus.COMPLETED,
        summary=summary,
        output={
            "report_metadata": metadata,
            "final_report_content": report_markdown,
        },
        errors=[],
        execution_time=round(elapsed, 4),
        execution_mode="offline" if exec_mode == "offline" else exec_mode,
        provider_used=state.get("provider_used"),
    )
    return update_state_with_agent_result(
        state,
        result,
        {
            "final_report_content": report_markdown,
            "report_metadata": metadata,
            "workflow_status": (
                "completed_with_warnings" if incomplete_sections or state.get("errors") else "completed"
            ),
        },
    )
