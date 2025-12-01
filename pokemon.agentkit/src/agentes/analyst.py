import google.generativeai as genai
from agents.prompts import ANALYST_PROMPT
from tools import gemini_tools
from src.utils import safe_json_load
import json
from typing import Dict, Any

class AnalystAgent:
    # Se añade api_key y model como parámetros para inicializar el cliente
    def __init__(self, api_key: str, model: str = "gemini-2.0-flash"):
        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel(
            model_name=model,
            tools=gemini_tools  # <--- TOOLS INYECTADAS
        )

    def run(self, team_proposal: Dict[str, Any]) -> str:
        """
        Analiza una propuesta de equipo. El LLM puede usar la tool
        calculate_average_stat para verificar el balance.
        """
        
        # 1. Intentar parsear el JSON del Builder. (Lógica de control)
        team_data = team_proposal.get("team")
        try:
            # Asumiendo que el BuilderAgent ya ha devuelto el JSON parseado
            if not team_data or not isinstance(team_data, list):
                raise ValueError("No es una lista de equipo válida.")
        except ValueError:
            return "Error: La propuesta del Builder no es un equipo válido."

        # Convertir la propuesta de equipo en una cadena legible para el prompt
        investigation_summary = team_proposal.get("investigator_findings", "")
        formatted_team = json.dumps(team_data, indent=2)

        # Preparar el Prompt con instrucciones de la Tool
        
        prompt_analysis = f"""
        INVESTIGACIÓN PREVIA: {investigation_summary}

        PROPUESTA DE EQUIPO A ANALIZAR:
        {formatted_team}

        TAREA: Revisa esta propuesta de equipo Pokémon.

        INSTRUCCIÓN DE TOOL: Antes de dar tu veredicto, extrae los valores numéricos de 'evs' (Effort Values) o cualquier estadística base numérica relevante de los 6 Pokémon, calcula el promedio de esos valores usando la herramienta 'calculate_average_stat', e incluye este análisis cuantitativo en tu crítica.
        
        Tu crítica debe incluir: 1) Análisis del rol de cada Pokémon, 2) Si el equipo cumple las metas, y 3) El resultado del cálculo del promedio y su significado en el balance del equipo.
        """
        # --- Ejecución con Automatic Function Calling ---
        
        chat = self.model.start_chat(enable_automatic_function_calling=True)
        
        try:
            # Enviamos el prompt y esperamos la ejecución de la Tool de cálculo
            resp = chat.send_message(prompt_analysis)
            critique = resp.text
        except Exception as e:
            critique = f"Error en ejecución de Tool de análisis o generación: {e}"

        return critique