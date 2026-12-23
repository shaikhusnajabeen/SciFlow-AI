"""Shared helpers and execution utilities for all seven specialized agents."""

from __future__ import annotations

from typing import Any

from app.workflow.state import AgentResult, ExecutionLogEntry, ResearchState


def update_state_with_agent_result(
    state: ResearchState,
    result: AgentResult,
    domain_updates: dict[str, Any],
    *,
    log_message: str | None = None,
) -> dict[str, Any]:
    """Build a LangGraph partial state update that preserves prior state cleanly."""
    agent_status = dict(state.get("agent_status") or {})
    agent_status[result.agent_name] = result.status.value

    agent_outputs = dict(state.get("agent_outputs") or {})
    agent_outputs[result.agent_name] = result.model_dump(mode="json")

    execution_logs = list(state.get("execution_logs") or [])
    entry = ExecutionLogEntry(
        agent_name=result.agent_name,
        status=result.status.value,
        message=log_message or result.summary,
        execution_mode=result.execution_mode,
        execution_time=round(result.execution_time, 4),
        revision_count=int(state.get("revision_count") or 0),
    )
    execution_logs.append(entry.model_dump(mode="json"))

    errors = list(state.get("errors") or [])
    for err in result.errors:
        tagged = f"[{result.agent_name}] {err}"
        if tagged not in errors:
            errors.append(tagged)

    # Track overall mode honestly: if any agent runs offline after another ran via LLM, mark mixed.
    existing_mode = state.get("execution_mode")
    if not state.get("agent_outputs"):
        next_mode = result.execution_mode
    elif existing_mode == result.execution_mode:
        next_mode = existing_mode
    else:
        next_mode = "mixed"

    updates: dict[str, Any] = {
        **domain_updates,
        "agent_status": agent_status,
        "agent_outputs": agent_outputs,
        "execution_logs": execution_logs,
        "errors": errors,
        "execution_mode": next_mode,
    }
    if result.provider_used:
        updates["provider_used"] = result.provider_used
    return updates


def extract_keywords(text: str, max_keywords: int = 8) -> list[str]:
    """Extract lightweight non-stopword research terms deterministically for offline mode."""
    stop_words = {
        "the", "and", "for", "with", "from", "that", "this", "what", "when", "where",
        "which", "does", "into", "over", "under", "about", "using", "based", "between",
        "through", "during", "after", "before", "their", "there", "these", "those",
        "how", "can", "will", "would", "could", "should", "affect", "impact", "effect",
        "more", "most", "less", "than", "then", "also", "have", "has", "been", "being",
        "were", "was", "are", "is", "in", "on", "of", "to", "by", "as", "an", "a",
    }
    seen: set[str] = set()
    keywords: list[str] = []
    for raw_token in text.replace("?", " ").replace(",", " ").replace(".", " ").split():
        token = raw_token.strip("()[]{}:;\"'`-").lower()
        if len(token) < 4 or token in stop_words or token in seen:
            continue
        seen.add(token)
        keywords.append(token)
        if len(keywords) >= max_keywords:
            break
    return keywords
