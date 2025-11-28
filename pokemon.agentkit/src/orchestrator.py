import os
from dotenv import load_dotenv
from dataclasses import dataclass
from typing import Optional

import google.generativeai as genai

from shared_state import SharedState
from rag_agent import RAGAgent
from agents.investigator import Investigator
from agents.writter import Writter
from agents.critic import Critic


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
        model: str = "gemini-2.0-flash",
        temperature: float = 0.3,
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
            model=model,
            temperature=0.2,
            api_key=key,
        )

        self.investigator = Investigator(self.rag)
        self.writter = Writter(self.gemini)
        self.critic = Critic(self.gemini)

    def run(self, topic: str, style: str = "informative and concise", goals: str = "Summarize key facts") -> WorkflowResult:

        state = SharedState(topic=topic)

        # --- INVESTIGATOR ---
        state.add("Sistema", "Iniciando investigación...")
        research = self.investigator.research(topic=topic, goals=goals)

        state.research_notes = research["notes"]
        state.add("Investigador", "Investigación completada.")

        # --- WRITTER ---
        state.add("Sistema", "Generando primer borrador...")
        initial_draft = self.writter.draft(
            topic=topic,
            style=style,
            research_notes=state.research_notes
        )

        state.initial_draft = initial_draft
        state.add("Escritor", "Primer borrador generado.")

        # --- CRITIC ---
        state.add("Sistema", "Analizando borrador...")
        critique = self.critic.review(topic=topic, draft=initial_draft)
        state.critique = critique
        state.add("Crítico", "Crítica generada.")

        # --- FINAL REVIEW ---
        if "APPROVED" in critique.upper():
            final_draft = initial_draft
            state.add("Crítico", "El borrador fue aprobado.")
        else:
            final_draft = self.writter.revise(
                topic=topic,
                style=style,
                draft=initial_draft,
                critique=critique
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
