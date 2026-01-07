from typing import TypedDict, Optional

class AgentState(TypedDict):
    """
    El estado del flujo de trabajo de LangGraph.
    Rastrea el progreso de la generación del informe Pokémon.
    """
    pokemon_name: str
    raw_data: Optional[str]
    draft_report: Optional[str]
    critique: Optional[str]
    critique_count: int
    final_status: str  