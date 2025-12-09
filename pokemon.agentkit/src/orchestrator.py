import os
import google.generativeai as genai
import asyncio # AGREGADO: Necesario para usar asyncio.sleep

from dotenv import load_dotenv
from dataclasses import dataclass
from typing import Optional
from shared_state import SharedState
from rag_agent import RAGAgent
from agentes.investigator import Investigator
from agentes.writter import Writter
from agentes.critic import Critic


@dataclass
class WorkflowResult:
    topic: str
    notes: str
    initial_draft: str
    critique: str
    final_draft: str
    log: str


class Orchestrator:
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
        import inspect

        if not inspect.isawaitable(awaitable_or_value):
            return awaitable_or_value

        return asyncio.run(awaitable_or_value)

    def run(
        self,
        topic: str,
        style: str = "informative and concise",
        goals: str = "Summarize key facts",
    ) -> WorkflowResult:
        state = SharedState(topic=topic)

        # --- INVESTIGATOR ---
        state.add("Sistema", "Iniciando investigación...")
        research = self.run_maybe(self.investigator.research(topic=topic, goals=goals))
        state.notes = research["notes"]
        state.add("Investigador", "Investigación completada.")

        # CORRECCIÓN 1A: Pausa para Rate Limit
        self.run_maybe(asyncio.sleep(60))

        # --- WRITTER ---
        state.add("Sistema", "Generando primer borrador...")
        initial_draft = self.run_maybe(
            self.writter.draft(
                topic=topic,
                style=style,
                notes=state.notes,
            )
        )
        state.initial_draft = initial_draft
        state.add("Escritor", "Primer borrador generado.")

        # CORRECCIÓN 1B: Pausa para Rate Limit
        self.run_maybe(asyncio.sleep(60))

        # --- CRITIC ---
        state.add("Sistema", "Analizando borrador...")
        critique = self.run_maybe(
        self.critic.review(topic=topic, draft=initial_draft, style=style)
        )
        state.critique = critique
        state.add("Crítico", "Crítica generada.")

        # CORRECCIÓN 1C: Pausa para Rate Limit
        self.run_maybe(asyncio.sleep(60))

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
                    notes=state.notes, 
                )
            )
            state.add("Escritor", "Revisión aplicada al borrador final.")

        state.final_draft = final_draft

        return WorkflowResult(
            topic=topic,
            notes=state.notes, 
            initial_draft=state.initial_draft,
            critique=state.critique,
            final_draft=state.final_draft,
            log=state.to_log(),
        )