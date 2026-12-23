"""LangGraph multi-agent orchestration workflow for scientific research (Phase 2).

Workflow topology:
    START -> research_lead -> literature_agent -> data_agent -> hypothesis_agent
          -> experiment_agent -> critic_agent -> (conditional)
             * needs_revision (target=hypothesis_agent) -> hypothesis_agent -> experiment_agent -> critic_agent
             * needs_revision (target=experiment_agent) -> experiment_agent -> critic_agent
             * otherwise / max_revisions reached -> report_agent -> END
"""

from __future__ import annotations

import logging
import time
from typing import Any, Callable

from langgraph.graph import END, START, StateGraph

from app.agents.base import update_state_with_agent_result
from app.agents.critic_agent import run_critic_agent
from app.agents.data_agent import run_data_agent
from app.agents.experiment_agent import run_experiment_agent
from app.agents.hypothesis_agent import run_hypothesis_agent
from app.agents.literature_agent import LiteratureRetriever, run_literature_agent
from app.agents.report_agent import run_report_agent
from app.agents.research_lead import run_research_lead
from app.core.settings import settings
from app.services.llm_service import LLMService, get_llm_service
from app.workflow.state import (
    AgentResult,
    AgentStatus,
    ResearchState,
    create_initial_state,
)

logger = logging.getLogger(__name__)


def _wrap_node(
    agent_name: str,
    runner: Callable[[ResearchState], dict[str, Any]],
) -> Callable[[ResearchState], dict[str, Any]]:
    """Wrap each agent node with defensive exception capture so the graph always terminates."""

    def _node(state: ResearchState) -> dict[str, Any]:
        started = time.perf_counter()
        try:
            return runner(state)
        except Exception as exc:
            elapsed = time.perf_counter() - started
            message = f"{type(exc).__name__}: {exc}"
            logger.exception("Agent node '%s' raised an unexpected error: %s", agent_name, message)
            failure = AgentResult(
                agent_name=agent_name,
                status=AgentStatus.FAILED,
                summary=f"Agent execution failed safely: {message}",
                output={},
                errors=[message],
                execution_time=round(elapsed, 4),
                execution_mode=state.get("execution_mode", "offline"),
                provider_used=state.get("provider_used"),
            )
            extra: dict[str, Any] = {}
            if agent_name == "critic_agent":
                # Guarantee safe termination on critic crash.
                extra["critic_feedback"] = {
                    "quality_status": "critic_failed",
                    "evaluation_summary": f"Critic Agent encountered an error: {message}",
                    "identified_weaknesses": [f"Critic evaluation failed: {message}"],
                    "suggested_improvements": ["Inspect server logs and re-run workflow."],
                    "revision_required": False,
                    "revision_target": None,
                }
                extra["quality_status"] = "critic_failed"
                extra["revision_target"] = None
            return update_state_with_agent_result(state, failure, extra)

    return _node


def route_after_critic(state: ResearchState) -> str:
    """Conditional edge routing after Critic Agent evaluation.

    Enforces ``revision_count <= max_revisions`` and routes only to valid
    upstream nodes so downstream outputs are always regenerated consistently.
    """
    feedback = state.get("critic_feedback") or {}
    revision_required = bool(feedback.get("revision_required"))
    revision_count = int(state.get("revision_count") or 0)
    max_revisions = int(state.get("max_revisions") or 0)
    target = feedback.get("revision_target") or state.get("revision_target")

    # Safety check: Critic increments revision_count when requesting a revision.
    if revision_required and revision_count <= max_revisions:
        if target == "experiment_agent":
            return "experiment_agent"
        return "hypothesis_agent"
    return "report_agent"


def build_research_workflow(
    llm_service: LLMService | None = None,
    retriever: LiteratureRetriever | None = None,
):
    """Compile and return the LangGraph StateGraph for the 7-agent research pipeline."""
    active_llm = llm_service if llm_service is not None else get_llm_service()

    graph = StateGraph(ResearchState)

    graph.add_node("research_lead", _wrap_node("research_lead", lambda s: run_research_lead(s, active_llm)))
    graph.add_node(
        "literature_agent",
        _wrap_node("literature_agent", lambda s: run_literature_agent(s, active_llm, retriever)),
    )
    graph.add_node("data_agent", _wrap_node("data_agent", lambda s: run_data_agent(s, active_llm)))
    graph.add_node(
        "hypothesis_agent",
        _wrap_node("hypothesis_agent", lambda s: run_hypothesis_agent(s, active_llm)),
    )
    graph.add_node(
        "experiment_agent",
        _wrap_node("experiment_agent", lambda s: run_experiment_agent(s, active_llm)),
    )
    graph.add_node("critic_agent", _wrap_node("critic_agent", lambda s: run_critic_agent(s, active_llm)))
    graph.add_node("report_agent", _wrap_node("report_agent", lambda s: run_report_agent(s, active_llm)))

    graph.add_edge(START, "research_lead")
    graph.add_edge("research_lead", "literature_agent")
    graph.add_edge("literature_agent", "data_agent")
    graph.add_edge("data_agent", "hypothesis_agent")
    graph.add_edge("hypothesis_agent", "experiment_agent")
    graph.add_edge("experiment_agent", "critic_agent")

    graph.add_conditional_edges(
        "critic_agent",
        route_after_critic,
        {
            "hypothesis_agent": "hypothesis_agent",
            "experiment_agent": "experiment_agent",
            "report_agent": "report_agent",
        },
    )

    graph.add_edge("report_agent", END)

    return graph.compile()


def execute_research_workflow(
    *,
    research_id: int,
    research_title: str,
    research_question: str,
    research_description: str,
    llm_service: LLMService | None = None,
    retriever: LiteratureRetriever | None = None,
    max_revisions: int | None = None,
    supplied_literature: list[dict[str, Any]] | None = None,
    supplied_dataset: dict[str, Any] | None = None,
    dataset_id: int | None = None,
    dataset_original_filename: str | None = None,
    dataset_file_path: str | None = None,
    cleaned_dataset_file_path: str | None = None,
    cleaned_dataset_summary: dict[str, Any] | None = None,
    supplied_hypothesis: dict[str, Any] | None = None,
    significance_level: float = 0.05,
) -> ResearchState:
    """Create initial shared state, invoke the compiled LangGraph, and return final state."""
    active_llm = llm_service if llm_service is not None else get_llm_service()
    effective_max_revisions = (
        settings.MAX_WORKFLOW_REVISIONS if max_revisions is None else max(0, max_revisions)
    )
    initial_mode = "llm" if active_llm.is_configured() else "offline"

    initial_state = create_initial_state(
        research_id=research_id,
        research_title=research_title,
        research_question=research_question,
        research_description=research_description,
        max_revisions=effective_max_revisions,
        supplied_literature=supplied_literature,
        supplied_dataset=supplied_dataset,
        dataset_id=dataset_id,
        dataset_original_filename=dataset_original_filename,
        dataset_file_path=dataset_file_path,
        cleaned_dataset_file_path=cleaned_dataset_file_path,
        cleaned_dataset_summary=cleaned_dataset_summary,
        supplied_hypothesis=supplied_hypothesis,
        significance_level=significance_level,
        initial_execution_mode=initial_mode,
    )

    compiled = build_research_workflow(llm_service=active_llm, retriever=retriever)
    recursion_limit = max(25, 10 + effective_max_revisions * 5)
    final_state: ResearchState = compiled.invoke(
        initial_state,
        config={"recursion_limit": recursion_limit},
    )

    # Ensure workflow_status is always finalized honestly.
    statuses = set((final_state.get("agent_status") or {}).values())
    if AgentStatus.FAILED.value in statuses and not final_state.get("final_report_content"):
        final_state["workflow_status"] = "failed"
    elif not final_state.get("workflow_status") or final_state.get("workflow_status") == "running":
        final_state["workflow_status"] = (
            "completed_with_warnings" if final_state.get("errors") else "completed"
        )
    return final_state
