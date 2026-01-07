# src/shared_state.py
from typing import TypedDict, Optional

class AgentState(TypedDict):
    """
    The state of the LangGraph workflow.
    Tracks the progress of the Pokemon report generation.
    """
    pokemon_name: str
    raw_data: Optional[str]
    draft_report: Optional[str]
    critique: Optional[str]
    critique_count: int
    final_status: str  # 'PENDING', 'APPROVED', 'REJECTED'