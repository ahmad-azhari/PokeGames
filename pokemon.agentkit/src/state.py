from typing import Annotated, TypedDict
from langgraph.graph.message import add_messages

class PokeState(TypedDict):
    messages: Annotated[list, add_messages]
    pokemon_name: str
    query: str
    retry_count: int
    max_retries: int
    raw_data: str
    summary: str
    key_facts: list[str]
    stats_analysis: str
    report: str
    is_approved: bool
    revision_feedback: str
    image_path: str
    audio_path: str
    report_path: str