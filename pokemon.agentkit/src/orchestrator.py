import os
from dotenv import load_dotenv
from dataclasses import dataclass
from typing import Dict, Optional

import google.generativeai as genai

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
	sources: list


class Orchestrator:
	"""
	Simple multi-agent orchestrator (AgentKit-style) coordinating Investigator -> Writter -> Critic -> Revision.
	"""

	def __init__(
		self,
		model: str = "gemini-2.0-flash",   # versión estable que sí existe
		temperature: float = 0.3,
		embedding_model: str = "text-embedding-004",
		persist_directory: str = os.path.join("data", "chroma"),
		api_key: Optional[str] = None,
	):
		load_dotenv()
		key = api_key or os.getenv("GOOGLE_API_KEY")
		if not key:
			raise RuntimeError("GOOGLE_API_KEY not set. Configure it in your environment.")

		genai.configure(api_key=key)
		gemini = genai.GenerativeModel(model)
		self.rag = RAGAgent(
			persist_directory=persist_directory,
			embedding_model=embedding_model,
			model=model,
			temperature=0.2,
			api_key=key,
		)
		self.investigator = Investigator(self.rag)
		self.writter = Writter(gemini)
		self.critic = Critic(gemini)

	def run(self, topic: str, style: str = "informative and concise", goals: str = "Summarize key facts") -> WorkflowResult:
		research = self.investigator.research(topic=topic, goals=goals)
		research_notes = research["notes"]
		sources = research["sources"]

		initial_draft = self.writter.draft(topic=topic, style=style, research_notes=research_notes)
		critique = self.critic.review(topic=topic, draft=initial_draft)

		# If approved, keep; otherwise, revise once
		if "APPROVED" in critique.upper():
			final_draft = initial_draft
		else:
			final_draft = self.writter.revise(topic=topic, style=style, draft=initial_draft, critique=critique)

		return WorkflowResult(
			topic=topic,
			research_notes=research_notes,
			initial_draft=initial_draft,
			critique=critique,
			final_draft=final_draft,
			sources=sources,
		)


if __name__ == "__main__":
	import json
	topic = "Comparativa entre Bulbasaur y Charmander"
	orch = Orchestrator()
	result = orch.run(topic=topic, style="divulgativo y claro", goals="Comparar ventajas y desventajas clave")
	print(json.dumps({
		"topic": result.topic,
		"final_draft": result.final_draft,
		"sources": result.sources,
	}, ensure_ascii=False, indent=2))
