# src/agents/builder.py
from langchain import PromptTemplate
from langchain.llms import OpenAI
import json
from src.utils import safe_json_load

constructor_prompt = PromptTemplate(
    input_variables=["meta_context","investigator_findings","constraints"],
    template="""
Eres un Builder de equipos Pokémon. Objetivo: {constraints}
Contexto: {meta_context}

Hallazgos del Investigador:
{investigator_findings}

Genera exactamente un JSON con 6 slots con esta estructura:
[
  {{
    "slot": 1,
    "pokemon": "Charizard",
    "ability": "Solar Power",
    "item": "Choice Scarf",
    "moves": ["fire-blast","solar-beam","air-slash","roost"],
    "evs": "252 SpA / 4 SpD / 252 Spe",
    "role": "Special Sweeper",
    "notes": "..."
  }},
  ...
]

IMPORTANTE:
- Devuelve SOLO el JSON (nada más). Si no puedes generar JSON, devuelve un JSON vacío [].
- Asegúrate de que haya exactamente 6 objetos en la lista.
"""
)

class BuilderAgent:
    def __init__(self):
        # Ajusta el LLM si usas AgentKit/OpenAI SDK
        self.llm = OpenAI(temperature=0.2)

    def propose(self, state: dict) -> dict:
        meta = "Meta: estándar competitivo (OU)"
        investigator_findings = state.get("investigator_findings", {}).get("answer", "")
        constraints = state.get("task", "Diseña un equipo competitivo")
        prompt = constructor_prompt.format(meta_context=meta, investigator_findings=investigator_findings, constraints=constraints)
        raw = self.llm(prompt)

        # Intentar parsear de forma robusta
        try:
            team = safe_json_load(raw)
            # si no es lista o no tiene 6 elementos, devolvemos raw para depuración
            if not isinstance(team, list) or len(team) != 6:
                return {"raw": raw, "parsed": team}
            return {"team": team}
        except Exception:
            # fallback: intentar forzar parseo simple
            try:
                # si el LLM devuelve texto con "```json ... ```"
                # safe_json_load lo habrá manejado; si falla devolvemos raw.
                return {"raw": raw}
            except Exception as e:
                return {"raw": raw, "error": str(e)}

    def refine(self, critique: dict):
        # Guardar feedback para posibles refinamientos futuros
        self.last_feedback = critique
        return
