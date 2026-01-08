from typing import Annotated, TypedDict
from langgraph.graph.message import add_messages

class PokeState(TypedDict):
    messages: Annotated[list, add_messages]
    pokemon_name: str
    raw_data: str
    stats_analysis: str
    report: str
    is_approved: bool
    revision_feedback: str
    file_path: str