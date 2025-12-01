import os
from dotenv import load_dotenv
from dataclasses import dataclass
from typing import Optional

import google.generativeai as genai

from shared_state import SharedState
from rag_agent import RAGAgent
from agentes.investigator import Investigator
from agentes.writter import Writter
from agentes.critic import Critic


@dataclass
class WorkflowResult:
    topic: str
    research_notes: str
    initial_draft: str
    critique: str
    final_draft: str
    log: str


class Orchestrator:
    """
    Multi-agent orchestrator with shared state & message passing.
    """

    def __init__(
        self,
        model: str = "gemini-2.5-flash",
        embedding_model: str = "text-embedding-004",
        persist_directory: str = os.path.join("data", "chroma"),
        api_key: Optional[str] = None,
    ):
        load_dotenv()
        key = api_key or os.getenv("GOOGLE_API_KEY")
        if not key:
            raise RuntimeError("GOOGLE_API_KEY not set.")

        genai.configure(api_key=key)

        self.gemini = genai.GenerativeModel(model)

        self.rag = RAGAgent(
            persist_directory=persist_directory,
            embedding_model=embedding_model,
            api_key=key,
        )

        self.investigator = Investigator(self.rag, model_name=model, key=key)
        self.writter = Writter(model_name=model, key=key)
        self.critic = Critic(model_name=model, key=key)

    def run_maybe(self, awaitable_or_value):
        """Ejecuta un awaitable si corresponde, o devuelve el valor tal cual."""
        import asyncio, inspect

        if not inspect.isawaitable(awaitable_or_value):
            return awaitable_or_value

        # Nota: usamos asyncio.run para ejecutar la coroutine desde contexto sin bucle async.
        # Si tu aplicación ya corre dentro de un event loop, considera convertir todo a async.
        return asyncio.run(awaitable_or_value)

    def run(
        self,
        topic: str,
        style: str = "informative and concise",
        goals: str = "Summarize key facts",
    ) -> WorkflowResult:
        """Orquesta los agentes: Investigator -> Writter -> Critic -> revisión final."""
        state = SharedState(topic=topic)

        # --- INVESTIGATOR ---
        state.add("Sistema", "Iniciando investigación...")
        research = self.run_maybe(self.investigator.research(topic=topic, goals=goals))
        state.research_notes = research["notes"]
        state.add("Investigador", "Investigación completada.")

        # --- WRITTER ---
        state.add("Sistema", "Generando primer borrador...")
        initial_draft = self.run_maybe(
            self.writter.draft(
                topic=topic,
                style=style,
                research_notes=state.research_notes,
            )
        )
        state.initial_draft = initial_draft
        state.add("Escritor", "Primer borrador generado.")

        # --- CRITIC ---
        state.add("Sistema", "Analizando borrador...")
        critique = self.run_maybe(self.critic.review(topic=topic, draft=initial_draft))
        state.critique = critique
        state.add("Crítico", "Crítica generada.")

        # --- FINAL REVIEW ---
        if "APPROVED" in (critique or "").upper():
            final_draft = initial_draft
            state.add("Crítico", "El borrador fue aprobado.")
        else:
            final_draft = self.run_maybe(
                self.writter.revise(
                    topic=topic,
                    style=style,
                    draft=initial_draft,
                    critique=critique,
                    research_notes=state.research_notes,  # <-- aquí se añade la variable que faltaba
                )
            )
            state.add("Escritor", "Revisión aplicada al borrador final.")

        state.final_draft = final_draft

        return WorkflowResult(
            topic=topic,
            research_notes=state.research_notes,
            initial_draft=state.initial_draft,
            critique=state.critique,
            final_draft=state.final_draft,
            log=state.to_log(),
        )

def __init__(
        self,
    ):     
        self.rag = RAGAgent(
            # ... parámetros de RAG
            api_key=key,
        )
        # Esto sigue igual: el Investigator se instancia con el RAG base
        # Pero ahora, Investigator *crea su propio modelo* con las tools inyectadas.
        self.investigator = Investigator(self.rag)
        # Otros agentes (Writter, Critic) pueden seguir usando el self.gemini base si no necesitan las tools
        self.writter = Writter(self.gemini)
        self.critic = Critic(self.gemini)
        self.rag = RAGAgent(...)
        self.investigator = Investigator(self.rag)
        self.writter = Writter(self.gemini)
        self.critic = Critic(self.gemini)       
        self.analyst = AnalystAgent(api_key=key, model=model)