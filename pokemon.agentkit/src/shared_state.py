# src/shared_state.py
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
import json

@dataclass
class SharedMessage:
    sender: str
    text: str
    tool_call: Optional[Dict[str, Any]] = field(default=None)
    tool_result: Optional[str] = field(default=None)

@dataclass
class SharedState:
    topic: str = ""
    research_notes: str = ""
    initial_draft: str = ""
    critique: str = ""
    final_draft: str = ""
    sources: List[str] = field(default_factory=list)
    messages: List[SharedMessage] = field(default_factory=list)
    
    def add(self, sender: str, text: str, tool_call: Optional[Dict] = None, tool_result: Optional[str] = None):
        # Usamos los nuevos argumentos para registrar la actividad de la Tool
        self.messages.append(SharedMessage(sender, text, tool_call, tool_result))
    
    def to_log(self) -> str:
        out = "=== WORKFLOW LOG ===\n"
        for m in self.messages:
            # Línea de mensaje normal
            out += f"[{m.sender}] {m.text}\n"
            
            # Formato de la LLAMADA a la Tool
            if m.tool_call:
                tool_name = m.tool_call.get('function_name', 'UNKNOWN_TOOL')
                # Intentamos obtener los argumentos del diccionario
                args = m.tool_call.get('args', {}) 
                # Usamos json.dumps para formatear los argumentos
                out += f"  > 🛠️ LLAMADA A TOOL: {tool_name}({json.dumps(args, indent=2)})\n"
            
            # Formato del RESULTADO de la Tool
            if m.tool_result:
                out += f"  > ✅ RESULTADO DE TOOL: {m.tool_result}\n"

        return out