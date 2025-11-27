from typing import Dict

import google.generativeai as genai

from agents.prompts import INVESTIGATOR_PROMPT
from rag_agent import RAGAgent


class Investigator:
	def __init__(self, rag: RAGAgent):
		self.rag = rag
		# Use the same Gemini model configured in RAG for synthesis
		self.model = self.rag.model

	def research(self, topic: str, goals: str) -> Dict[str, str]:
		# Use the RAG retriever to gather evidence
		question = f"{topic}. {goals}"
		rag_out = self.rag.ask(question)
		findings_text = rag_out["answer"]

		# Synthesize structured notes
		messages = INVESTIGATOR_PROMPT.format_messages(
			topic=topic, goals=goals, findings=findings_text
		)
		# Flatten messages into a single prompt for Gemini
		prompt_text = "\n\n".join([m.content if hasattr(m, "content") else str(m) for m in messages])
		resp = self.model.generate_content(prompt_text)
		notes = getattr(resp, "text", "")
		return {"notes": notes, "sources": rag_out["sources"]}
