"""Agent 6: Critic Agent — structured methodological review and revision routing.

Always enforces deterministic scientific rigor checks on top of any LLM critique:
- Flags missing literature, missing dataset, and unexecuted experiments.
- Never approves unsupported scientific claims.
- Enforces ``max_revisions`` cap so the LangGraph loop always terminates safely.
"""

from __future__ import annotations

import time
from typing import Any

from pydantic import BaseModel, Field

from app.agents.base import update_state_with_agent_result
from app.services.llm_service import LLMProviderError, LLMService, NoLLMProviderConfiguredError
from app.workflow.state import AgentResult, AgentStatus, ResearchState


class CriticLLMOutput(BaseModel):
    quality_status: str
    evaluation_summary: str
    identified_weaknesses: list[str] = Field(default_factory=list)
    suggested_improvements: list[str] = Field(default_factory=list)
    revision_required: bool = False
    revision_target: str | None = None


def _dedupe_preserve_order(items: list[str]) -> list[str]:
    """Remove duplicate or blank strings while preserving original order."""
    seen: set[str] = set()
    unique: list[str] = []
    for raw in items:
        cleaned = str(raw).strip()
        if not cleaned or cleaned in seen:
            continue
        seen.add(cleaned)
        unique.append(cleaned)
    return unique


def _suggestion_for_ols_warning(warning: str) -> str:
    """Map an OLS diagnostic warning to one targeted, non-redundant improvement."""
    lower = warning.lower()
    if "heteroscedasticity" in lower or "breusch-pagan" in lower:
        return "Inspect the HC3 heteroscedasticity-consistent robust standard errors alongside classical OLS estimates."
    if "condition number" in lower or "multicollinearity" in lower:
        return "Check predictor scaling (centering/standardizing) and pairwise correlations/VIF to assess multicollinearity."
    if "small sample" in lower:
        return "Treat findings as exploratory due to the small sample size; collect more observations before generalizing."
    if "normality" in lower or "jarque-bera" in lower:
        return "Inspect residual Q-Q/histogram plots and consider transformations or non-parametric alternatives."
    return "Review model assumptions and residual diagnostics before finalizing conclusions."


def _has_ai_early_detection_scope_gap(state: ResearchState) -> bool:
    """Detect when a research question mentions AI/ML early detection without model-comparison columns."""
    question = (state.get("research_question") or "").lower()
    if not any(term in question for term in ("artificial intelligence", "machine learning", "early detection")):
        return False
    cols = [str(c).lower() for c in ((state.get("dataset_information") or {}).get("columns") or [])]
    if not cols:
        return False
    ai_markers = ("model", "pred", "ai_", "ml_", "auc", "roc", "accuracy", "sensitivity", "specificity", "f1", "baseline", "detection_time")
    return not any(any(marker in col for marker in ai_markers) for col in cols)


def _run_rule_based_checks(state: ResearchState) -> tuple[list[str], list[str], str | None]:
    """Return (weaknesses, improvements, suggested_revision_target)."""
    weaknesses: list[str] = []
    improvements: list[str] = []
    revision_target: str | None = None

    lit_results = state.get("literature_results") or []
    if not lit_results:
        weaknesses.append("No real scientific literature sources have been retrieved or supplied yet.")
        improvements.append("Connect scientific literature retrieval (Phase 3) or supply verified papers before finalizing claims.")

    dataset_info = state.get("dataset_information") or {}
    if not dataset_info.get("available"):
        weaknesses.append("No dataset metadata is available for variable verification or cleaning.")
        improvements.append("Upload a validated dataset before executing empirical tests.")

    h_details = state.get("hypothesis_details") or {}
    h_status = h_details.get("generation_status")
    hypothesis_text = (state.get("hypothesis") or "").strip()
    null_text = (state.get("null_hypothesis") or "").strip()
    alt_text = (state.get("alternative_hypothesis") or "").strip()

    if h_status == "pending_llm_configuration":
        weaknesses.append("Hypothesis generation was skipped because no LLM provider is configured.")
        improvements.append("Configure at least one LLM provider (Groq, OpenAI, or Anthropic) or supply researcher-authored hypotheses.")
    elif not hypothesis_text or not null_text or not alt_text:
        weaknesses.append("Hypothesis formulation is incomplete (missing research, null, or alternative hypothesis).")
        improvements.append("Revise Hypothesis Agent output to include explicit H0, H1, and reasoning.")
        revision_target = "hypothesis_agent"
    elif "proven" in hypothesis_text.lower() or "validated" in hypothesis_text.lower():
        if "unvalidated" not in hypothesis_text.lower() and "not validated" not in hypothesis_text.lower():
            weaknesses.append("Hypothesis wording risks implying validation before empirical testing.")
            improvements.append("Rewrite hypothesis strictly as a testable, unvalidated proposition pending statistical evidence.")
            revision_target = "hypothesis_agent"

    exp_plan = state.get("experiment_plan") or {}
    if not exp_plan.get("statistical_methods"):
        weaknesses.append("Experiment plan does not specify recommended statistical methods.")
        improvements.append("Specify suitable statistical tests aligned with variable types and hypotheses.")
        if revision_target is None:
            revision_target = "experiment_agent"

    stat_results = state.get("statistical_results") or {}
    exec_status = stat_results.get("execution_status")
    if exec_status == "not_executed_phase_2":
        weaknesses.append("Statistical experiments have not been executed yet.")
        improvements.append("Upload a valid CSV dataset and run statistical analysis before finalizing conclusions.")
    elif exec_status == "executed":
        ols = stat_results.get("ols_regression") or {}
        for warning in ols.get("model_warnings") or []:
            weaknesses.append(f"OLS diagnostic warning: {warning}")
            improvements.append(_suggestion_for_ols_warning(warning))
        n_obs = stat_results.get("row_count_analyzed")
        if isinstance(n_obs, int) and n_obs < 30 and not any("small sample" in w.lower() for w in weaknesses):
            weaknesses.append(
                f"Small sample size (n={n_obs} < 30): statistical power is limited and findings must be treated as exploratory."
            )
            improvements.append("Treat findings as exploratory due to the small sample size; collect more observations before generalizing.")
        hyp_eval = stat_results.get("hypothesis_evaluation") or {}
        if hyp_eval.get("evaluation_status") == "cannot_evaluate":
            weaknesses.append(
                f"Requested hypothesis test ({hyp_eval.get('method_used', 'unspecified')}) could not produce a valid p-value."
            )
            improvements.append("Select an implemented statistical test aligned with the dataset scale or extend statistics_service.py.")
        if stat_results.get("pearson_correlation"):
            improvements.append("Explicitly distinguish statistical significance, practical significance (effect size), and causal inference in discussion.")
    elif exec_status == "failed_invalid_variables":
        val_errors = stat_results.get("validation_errors") or []
        for msg in val_errors:
            weaknesses.append(f"Variable validation failed: {msg}")
        improvements.append(
            "Update the researcher-authored hypothesis to reference valid numeric non-identifier columns from the cleaned dataset."
        )
    elif exec_status in {"failed", "cannot_execute_no_numeric_columns"}:
        weaknesses.append(f"Statistical execution could not complete ({exec_status}).")
        improvements.append("Inspect dataset formatting and numeric variable definitions before re-running.")

    if _has_ai_early_detection_scope_gap(state):
        weaknesses.append(
            "Dataset scope limitation: dataset contains no AI/ML model predictions, baseline comparisons, or diagnostic accuracy metrics; "
            "it cannot support claims that AI or machine learning improves early disease detection."
        )
        improvements.append(
            "Include benchmarked AI/ML evaluation metrics (e.g., sensitivity, specificity, AUC, detection lead time vs baseline) before making AI performance claims."
        )

    return _dedupe_preserve_order(weaknesses), _dedupe_preserve_order(improvements), revision_target


def run_critic_agent(
    state: ResearchState,
    llm_service: LLMService | None = None,
) -> dict[str, Any]:
    """Evaluate upstream outputs and decide whether a bounded revision loop is required."""
    started = time.perf_counter()
    errors: list[str] = []
    mode = "offline"
    provider_used: str | None = None

    revision_count = int(state.get("revision_count") or 0)
    max_revisions = int(state.get("max_revisions") or 0)

    rule_weaknesses, rule_improvements, rule_target = _run_rule_based_checks(state)
    weaknesses = list(rule_weaknesses)
    improvements = list(rule_improvements)
    llm_wants_revision = False
    llm_target: str | None = None
    evaluation_summary = ""

    if llm_service is not None and llm_service.is_configured():
        system_prompt = (
            "You are the Critic Agent reviewing a scientific research plan. "
            "Check logical consistency, missing inputs, variable alignment, and whether "
            "any claim lacks empirical evidence. Do NOT approve unsupported claims. "
            "Set revision_required=true ONLY for actionable issues fixable by hypothesis_agent "
            "or experiment_agent. Return revision_target as 'hypothesis_agent', 'experiment_agent', or null."
        )
        user_prompt = (
            f"Research Question: {state.get('research_question', '')}\n"
            f"Literature Summary: {state.get('literature_summary', '')}\n"
            f"Dataset Info: {state.get('dataset_information', {})}\n"
            f"Hypothesis Details: {state.get('hypothesis_details', {})}\n"
            f"Experiment Plan: {state.get('experiment_plan', {})}\n"
            f"Statistical Results: {state.get('statistical_results', {})}\n"
            f"Revision Count: {revision_count}/{max_revisions}"
        )
        try:
            llm_out, llm_resp = llm_service.generate_structured(
                system_prompt, user_prompt, CriticLLMOutput
            )
            evaluation_summary = llm_out.evaluation_summary
            for item in llm_out.identified_weaknesses:
                if item not in weaknesses:
                    weaknesses.append(item)
            for item in llm_out.suggested_improvements:
                if item not in improvements:
                    improvements.append(item)
            llm_wants_revision = bool(llm_out.revision_required)
            if llm_out.revision_target in {"hypothesis_agent", "experiment_agent"}:
                llm_target = llm_out.revision_target
            mode = "llm"
            provider_used = llm_resp.provider
        except (NoLLMProviderConfiguredError, LLMProviderError) as exc:
            errors.append(f"LLM critique unavailable, used deterministic checks only: {exc}")

    raw_revision_needed = bool(rule_target) or llm_wants_revision
    chosen_target = rule_target or llm_target or "hypothesis_agent"
    can_revise = revision_count < max_revisions
    revision_required = raw_revision_needed and can_revise

    h_details = state.get("hypothesis_details") or {}
    hypothesis_is_researcher_authored = (
        h_details.get("generation_status") == "researcher_authored"
        and h_details.get("generated_by_ai") is False
    )
    hypothesis_incomplete = (
        not hypothesis_is_researcher_authored
        and (
            h_details.get("generation_status") == "pending_llm_configuration"
            or (state.get("agent_status") or {}).get("hypothesis_agent") == AgentStatus.SKIPPED.value
        )
    )
    exec_status = (state.get("statistical_results") or {}).get("execution_status")
    evidence_incomplete = (
        not (state.get("literature_results") or [])
        or not (state.get("dataset_information") or {}).get("available")
        or exec_status != "executed"
        or hypothesis_incomplete
    )

    weaknesses = _dedupe_preserve_order(weaknesses)
    improvements = _dedupe_preserve_order(improvements)

    has_scientific_limitations = any(
        token in w.lower()
        for w in weaknesses
        for token in (
            "small sample",
            "heteroscedasticity",
            "breusch-pagan",
            "condition number",
            "multicollinearity",
            "dataset scope limitation",
            "could not produce a valid p-value",
            "variable validation failed",
        )
    )

    if revision_required:
        quality_status = "needs_revision"
        next_revision_count = revision_count + 1
        agent_status = AgentStatus.NEEDS_REVISION
    elif raw_revision_needed and not can_revise:
        quality_status = "max_revisions_reached"
        next_revision_count = revision_count
        agent_status = AgentStatus.COMPLETED
        weaknesses = _dedupe_preserve_order(
            [
                *weaknesses,
                f"Maximum revision limit ({max_revisions}) reached; proceeding to preliminary report with unresolved notes.",
            ]
        )
    elif evidence_incomplete:
        quality_status = "incomplete_pending_inputs"
        next_revision_count = revision_count
        agent_status = AgentStatus.COMPLETED
    elif has_scientific_limitations:
        quality_status = "exploratory_limitations_noted"
        next_revision_count = revision_count
        agent_status = AgentStatus.COMPLETED
    else:
        quality_status = "approved"
        next_revision_count = revision_count
        agent_status = AgentStatus.COMPLETED

    hypothesis_origin_label = (
        "researcher-authored (not AI-generated)"
        if hypothesis_is_researcher_authored
        else "AI-generated draft"
        if h_details.get("generated_by_ai") is True
        else "pending/unspecified"
    )

    if not evaluation_summary:
        if revision_required:
            evaluation_summary = (
                f"Revision requested (target: {chosen_target}, attempt {next_revision_count}/{max_revisions}) "
                f"due to {len(weaknesses)} identified weakness(es)."
            )
        elif quality_status == "incomplete_pending_inputs":
            if hypothesis_incomplete and exec_status == "executed":
                evaluation_summary = (
                    "Scientific approval withheld: Hypothesis Agent was skipped (no LLM provider configured), "
                    "so H0 and H1 require researcher input before conclusions can be formally evaluated."
                )
            elif exec_status == "failed_invalid_variables":
                evaluation_summary = (
                    f"Scientific approval withheld (hypothesis origin: {hypothesis_origin_label}): "
                    "experiment execution failed variable validation against the cleaned dataset."
                )
            else:
                evaluation_summary = (
                    "No actionable drafting loop required, but final scientific approval is withheld "
                    "until real literature, dataset, hypothesis formulation, and experimental results are complete."
                )
        elif quality_status == "exploratory_limitations_noted":
            evaluation_summary = (
                f"Unqualified scientific approval withheld (hypothesis origin: {hypothesis_origin_label}): "
                f"{len(weaknesses)} statistical, methodological, or dataset-scope limitation(s) require exploratory interpretation."
            )
        elif quality_status == "max_revisions_reached":
            evaluation_summary = (
                "Workflow reached maximum revision cap; forwarding documented weaknesses to the Report Agent."
            )
        else:
            evaluation_summary = f"All evaluated checks passed (hypothesis origin: {hypothesis_origin_label})."

    feedback_payload = {
        "quality_status": quality_status,
        "evaluation_summary": evaluation_summary,
        "identified_weaknesses": weaknesses,
        "suggested_improvements": improvements,
        "revision_required": revision_required,
        "revision_target": chosen_target if revision_required else None,
        "revision_count": next_revision_count,
        "max_revisions": max_revisions,
        "hypothesis_source": "researcher_authored" if hypothesis_is_researcher_authored else h_details.get("source", "pending_or_ai"),
        "hypothesis_generated_by_ai": bool(h_details.get("generated_by_ai", False)),
    }
    elapsed = time.perf_counter() - started
    result = AgentResult(
        agent_name="critic_agent",
        status=agent_status,
        summary=evaluation_summary,
        output=feedback_payload,
        errors=errors,
        execution_time=round(elapsed, 4),
        execution_mode=mode,
        provider_used=provider_used,
    )
    return update_state_with_agent_result(
        state,
        result,
        {
            "critic_feedback": feedback_payload,
            "quality_status": quality_status,
            "revision_count": next_revision_count,
            "revision_target": chosen_target if revision_required else None,
        },
    )
