"""Seven specialized AI agents for scientific research automation (Phase 2)."""

from app.agents.critic_agent import run_critic_agent
from app.agents.data_agent import run_data_agent
from app.agents.experiment_agent import run_experiment_agent
from app.agents.hypothesis_agent import run_hypothesis_agent
from app.agents.literature_agent import (
    LiteratureRetriever,
    PendingLiteratureRetriever,
    run_literature_agent,
)
from app.agents.report_agent import REQUIRED_REPORT_SECTIONS, run_report_agent
from app.agents.research_lead import run_research_lead

__all__ = [
    "run_research_lead",
    "run_literature_agent",
    "run_data_agent",
    "run_hypothesis_agent",
    "run_experiment_agent",
    "run_critic_agent",
    "run_report_agent",
    "LiteratureRetriever",
    "PendingLiteratureRetriever",
    "REQUIRED_REPORT_SECTIONS",
]
