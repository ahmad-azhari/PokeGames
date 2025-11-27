from dataclasses import dataclass, field
from typing import List, Dict, Any

@dataclass
class SharedMessage:
    sender: str
    text: str

@dataclass
class SharedState:
    topic: str = ""
    research_notes: str = ""
    initial_draft: str = ""
    critique: str = ""
    final_draft: str = ""
    sources: List[str] = field(default_factory=list)
    messages: List[SharedMessage] = field(default_factory=list)

    def add(self, sender: str, text: str):
        self.messages.append(SharedMessage(sender, text))

    def to_log(self) -> str:
        out = "=== WORKFLOW LOG ===\n"
        for m in self.messages:
            out += f"[{m.sender}] {m.text}\n"
        return out
