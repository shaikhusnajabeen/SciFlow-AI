"""Agent 1: Research Lead Agent — central coordinator and execution planner."""

from __future__ import annotations

import time
from typing import Any

from pydantic import BaseModel, Field

from app.agents.base import extract_keywords, update_state_with_agent_result
from app.services.llm_service import LLMProviderError, LLMService, NoLLMProviderConfiguredError
from app.workflow.state import AgentResult, AgentStatus, ResearchState


class ExecutionTask(BaseModel):
    step: int = Field(..., ge=1)
    agent: str
    objective: str
    depends_on: list[str] = Field(default_factory=list)


class ResearchLeadOutput(BaseModel):
    research_topic: str
    research_objectives: list[str] = Field(min_length=1)
    execution_plan: list[ExecutionTask] = Field(min_length=1)
    assigned_tasks: dict[str, str] = Field(default_factory=dict)
    research_status: str = "planned"


def _offline_plan(state: ResearchState) -> ResearchLeadOutput:
    keywords = extract_keywords(
        f"{state.get('research_title', '')} {state.get('research_question', '')}",
        max_keywords=5,
    )
    topic = (
        state.get("research_title")
        or (" ".join(keywords).title() if keywords else "General Scientific Investigation")
    )
    question = state.get("research_question", "").strip()
    objectives = [
        f"Clarify scope and operational definitions for: {question}",
        "Retrieve and review relevant scholarly papers using configured academic APIs (OpenAlex, Crossref, Semantic Scholar).",
        "Inspect and clean uploaded dataset files while preserving raw originals and excluding record identifiers from predictors.",
        "Document hypothesis status honestly (researcher-authored H0/H1 when running offline without an LLM provider).",
        "Execute appropriate statistical analyses (descriptive, correlation, OLS regression with diagnostics) and generate visualizations.",
        "Evaluate methodological rigor and limitations via the Critic Agent and compile a consistent 14-section report.",
    ]
    tasks = [
        ExecutionTask(
            step=1,
            agent="literature_agent",
            objective="Generate search queries and summarize any supplied/retrieved papers.",
            depends_on=["research_lead"],
        ),
        ExecutionTask(
            step=2,
            agent="data_agent",
            objective="Inspect available dataset metadata and flag quality or missing-data concerns.",
            depends_on=["research_lead"],
        ),
        ExecutionTask(
            step=3,
            agent="hypothesis_agent",
            objective="Draft testable hypotheses (H0/H1) grounded in available context.",
            depends_on=["literature_agent", "data_agent"],
        ),
        ExecutionTask(
            step=4,
            agent="experiment_agent",
            objective="Prepare an experiment methodology and recommended statistical tests.",
            depends_on=["hypothesis_agent", "data_agent"],
        ),
        ExecutionTask(
            step=5,
            agent="critic_agent",
            objective="Review evidence coverage, logic, and completeness; request revision if needed.",
            depends_on=["literature_agent", "data_agent", "hypothesis_agent", "experiment_agent"],
        ),
        ExecutionTask(
            step=6,
            agent="report_agent",
            objective="Compile a structured preliminary research report clearly flagging pending sections.",
            depends_on=["critic_agent"],
        ),
    ]
    assigned = {task.agent: task.objective for task in tasks}
    return ResearchLeadOutput(
        research_topic=topic,
        research_objectives=objectives,
        execution_plan=tasks,
        assigned_tasks=assigned,
        research_status="planned_offline",
    )


def run_research_lead(
    state: ResearchState,
    llm_service: LLMService | None = None,
) -> dict[str, Any]:
    """Execute the Research Lead Agent and return a LangGraph partial state update."""
    started = time.perf_counter()
    errors: list[str] = []
    mode = "offline"
    provider_used: str | None = None
    output_model: ResearchLeadOutput

    if llm_service is not None and llm_service.is_configured():
        system_prompt = (
            "You are the Research Lead Agent coordinating a 7-agent scientific research workflow. "
            "Break down the user's research question into clear, non-fabricated objectives and "
            "assign concrete tasks to: literature_agent, data_agent, hypothesis_agent, "
            "experiment_agent, critic_agent, and report_agent. Do not invent findings or papers."
        )
        user_prompt = (
            f"Research Title: {state.get('research_title', '')}\n"
            f"Research Question: {state.get('research_question', '')}\n"
            f"Description: {state.get('research_description', '')}\n"
            f"Has Supplied Literature: {bool(state.get('supplied_literature'))}\n"
            f"Has Supplied Dataset: {bool(state.get('supplied_dataset'))}"
        )
        try:
            output_model, llm_resp = llm_service.generate_structured(
                system_prompt, user_prompt, ResearchLeadOutput
            )
            mode = "llm"
            provider_used = llm_resp.provider
        except (NoLLMProviderConfiguredError, LLMProviderError) as exc:
            errors.append(f"LLM unavailable, used offline template planner: {exc}")
            output_model = _offline_plan(state)
    else:
        output_model = _offline_plan(state)

    elapsed = time.perf_counter() - started
    output_dict = output_model.model_dump(mode="json")
    summary = (
        f"Prepared execution plan with {len(output_model.research_objectives)} objectives "
        f"and {len(output_model.execution_plan)} coordinated agent tasks ({mode} mode)."
    )
    result = AgentResult(
        agent_name="research_lead",
        status=AgentStatus.COMPLETED,
        summary=summary,
        output=output_dict,
        errors=errors,
        execution_time=round(elapsed, 4),
        execution_mode=mode,
        provider_used=provider_used,
    )
    return update_state_with_agent_result(
        state,
        result,
        {
            "research_topic": output_model.research_topic,
            "research_objectives": output_model.research_objectives,
            "execution_plan": output_dict["execution_plan"],
            "assigned_tasks": output_model.assigned_tasks,
        },
    )
