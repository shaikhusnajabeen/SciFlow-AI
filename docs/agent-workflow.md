# Multi-Agent System & LangGraph Workflow

## The Seven Specialized AI Agents

All agents live under `backend/app/agents/`, share `ResearchState` (`workflow/state.py`), and return a validated `AgentResult` (`agent_name`, `status`, `summary`, `output`, `errors`, `execution_time`, `execution_mode`, `provider_used`).

| # | Agent | Module | Primary Role | Offline Mode Behavior |
| :--- | :--- | :--- | :--- | :--- |
| 1 | Research Lead | `research_lead.py` | Topic extraction, objectives, 6-step execution plan, task assignment | Deterministic template planner |
| 2 | Literature | `literature_agent.py` | Search query generation, modular `LiteratureRetriever` search, grounded summary, references | Never invents citations; reports pending retrieval if empty |
| 3 | Data | `data_agent.py` | Real CSV inspection/cleaning (missing, duplicates, types) or supplied metadata inspection | Runs full Pandas inspection/cleaning without LLM |
| 4 | Hypothesis | `hypothesis_agent.py` | Drafts research hypothesis, `H0`, `H1`, variables, statistical tests, reasoning | Honestly sets status `skipped` (no fake LLM hypotheses) |
| 5 | Experiment | `experiment_agent.py` | Executes descriptive stats, Pearson/Spearman, OLS regression, hypothesis evaluation & Plotly charts | Computes all real Python statistics without LLM |
| 6 | Critic | `critic_agent.py` | Rule-based + LLM quality checks (evidence gaps, OLS warnings, wording checks), revision routing | Runs full deterministic audit & enforces `max_revisions` |
| 7 | Report | `report_agent.py` | Assembles 14-section report, clearly flagging preliminary vs. completed status | Compiles real state into 14-section Markdown |

## Orchestration Graph (`backend/app/workflow/graph.py`)

```mermaid
flowchart LR
    S(["START"]) --> RL["Research Lead Agent"]
    RL --> LIT["Literature Agent"]
    LIT --> DATA["Data Agent"]
    DATA --> HYP["Hypothesis Agent"]
    HYP --> EXP["Experiment Agent"]
    EXP --> CRIT["Critic Agent"]
    CRIT -- "revision_required & count <= max (target=hypothesis_agent)" --> HYP
    CRIT -- "revision_required & count <= max (target=experiment_agent)" --> EXP
    CRIT -- "approved / incomplete_pending_inputs / max_revisions_reached" --> REP["Report Agent"]
    REP --> E(["END"])
```

## Guardrails & Loop Termination
- **Per-node exception boundary (`_wrap_node`)**: Unexpected exceptions are captured into `errors` with `status="failed"` so the graph always terminates cleanly.
- **Bounded revision loop**: `Critic Agent` increments `revision_count` on every revision request and stops once `revision_count >= max_revisions` (`quality_status="max_revisions_reached"`).
- **Hard recursion cap**: LangGraph receives `recursion_limit = max(25, 10 + max_revisions * 5)`.
- **Prompt-injection mitigation**: Literature and Data agents explicitly treat external paper text, column names, and user text as untrusted data.
