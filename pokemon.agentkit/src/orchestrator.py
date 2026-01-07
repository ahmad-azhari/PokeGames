import os
import google.generativeai as genai
import asyncio
from typing import Literal

from dotenv import load_dotenv
from langgraph.graph import StateGraph, END

from shared_state import AgentState
from rag_agent import RAGAgent
from tools import save_text_to_file, calculate_stats_average

class Orchestrator:
    def __init__(
        self,
        model: str = "gemini-2.5-flash",
        embedding_model: str = "text-embedding-004",
        persist_directory: str = os.path.join("data", "chroma"),
        api_key: str | None = None,
    ):
        load_dotenv()
        key = api_key or os.getenv("GOOGLE_API_KEY")
        if not key:
            raise RuntimeError("GOOGLE_API_KEY not set.")

        genai.configure(api_key=key)
        self.model_name = model
        self.gemini = genai.GenerativeModel(model)

        self.rag = RAGAgent(
            persist_directory=persist_directory,
            embedding_model=embedding_model,
            api_key=key,
        )
        
        # --- Construir Grafo ---
        self.app = self._build_graph()

    def _build_graph(self):
        workflow = StateGraph(AgentState)

        # Agregar Nodos
        workflow.add_node("researcher", self.researcher_node)
        workflow.add_node("analyst", self.analyst_node)
        workflow.add_node("reviewer", self.reviewer_node)
        workflow.add_node("publisher", self.publisher_node)

        # Establecer Punto de Entrada
        workflow.set_entry_point("researcher")

        # Agregar Aristas
        workflow.add_edge("researcher", "analyst")
        workflow.add_edge("analyst", "reviewer")

        # Arista Condicional
        workflow.add_conditional_edges(
            "reviewer",
            self.decide_next_step,
            {
                "approved": "publisher",
                "rejected": "analyst"
            }
        )
        
        workflow.add_edge("publisher", END)

        return workflow.compile()

    # --- NODES ---

    async def researcher_node(self, state: AgentState):
        """Nodo 1: El Investigador. Usa RAG para encontrar datos."""
        print(f"--- [Investigador] Buscando a {state['pokemon_name']} ---")
        
        # Herramienta 1: Búsqueda/Entrada (RAG)
        result = await self.rag.ask(f"Dime todo sobre {state['pokemon_name']}")
        
        raw_text = result.get("answer", "")
        sources = result.get("sources", [])
        
        # Herramienta 2: Procesamiento (Análisis de Estadísticas)
        # Ejecutamos esto automáticamente sobre el texto recuperado para enriquecer los datos para el analista
        stats_analysis = calculate_stats_average(raw_text)
        
        enriched_data = (
            f"DATOS CRUDOS:\n{raw_text}\n\n"
            f"ANÁLISIS DE ESTADÍSTICAS:\n{stats_analysis}\n\n"
            f"FUENTES:\n{str(sources)}"
        )
        
        return {"raw_data": enriched_data}

    async def analyst_node(self, state: AgentState):
        """Nodo 2: El Analista/Escritor. Escribe el informe."""
        print("--- [Analista] Escribiendo Borrador ---")
        
        prompt = f"""
        Eres un Analista Pokémon. Escribe un perfil estructurado para {state['pokemon_name']}.
        
        Usa estos datos:
        {state['raw_data']}
        
        Crítica Anterior (si la hay):
        {state.get('critique', 'None')}
        
        Requisitos:
        - Incluye Tipo, Habilidades y análisis de Estadísticas.
        - Sé profesional pero cautivador.
        - Si hubo una crítica, abórdala específicamente.
        """
        
        response = self.gemini.generate_content(prompt)
        return {"draft_report": response.text}

    async def reviewer_node(self, state: AgentState):
        """Nodo 3: El Revisor. Evalúa el borrador."""
        print("--- [Revisor] Revisando Borrador ---")
        
        current_count = state.get("critique_count", 0)
        
        # Válvula de seguridad.
        if current_count >= 3:
            return {"final_status": "APPROVED", "critique": "Auto-aprobado después del número máximo de intentos."}

        prompt = f"""
        Eres un Editor Senior de Pokémon. Revisa este borrador sobre {state['pokemon_name']}.
        
        Borrador:
        {state['draft_report']}
        
        Criterios:
        1. ¿Es preciso basado en el conocimiento Pokémon?
        2. ¿Menciona las estadísticas?
        3. ¿Está bien formateado?
        
        Genera SOLO uno de estos dos formatos:
        "APPROVED" 
        OR 
        "REJECTED: <razón del rechazo>"
        """
        
        response = self.gemini.generate_content(prompt)
        review = response.text.strip()
        
        if "APPROVED" in review.upper():
            return {"final_status": "APPROVED", "critique": "None"}
        else:
            return {
                "final_status": "REJECTED", 
                "critique": review, 
                "critique_count": current_count + 1
            }

    async def publisher_node(self, state: AgentState):
        """Paso Final: Guardar el informe."""
        print("--- [Publicador] Guardando en Disco ---")
        filename = f"report_{state['pokemon_name']}.md"
        # Herramienta 3: Salida Real
        save_text_to_file(filename, state['draft_report'])
        return {}

    def decide_next_step(self, state: AgentState) -> Literal["approved", "rejected"]:
        if state["final_status"] == "APPROVED":
            return "approved"
        return "rejected"

    def run(
        self,
        topic: str,
        style: str = "informative and concise",
        goals: str = "Summarize key facts",
    ) -> AgentState:
        """
        Punto de entrada para la aplicación Gradio.
        """
        initial_state = AgentState(
            pokemon_name=topic,
            raw_data=None,
            draft_report=None,
            critique=None,
            critique_count=0,
            final_status="PENDING"
        )
        
        # Ejecutar el grafo
        final_state = asyncio.run(self.app.ainvoke(initial_state))
        return final_state