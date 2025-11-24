from typing import Dict

from langchain_openai import ChatOpenAI

from prompts import INVESTIGATOR_PROMPT
from rag_agent import RAGAgent


class Investigator:
	def __init__(self, rag: RAGAgent):
		self.rag = rag
		# Reuse the same LLM backing RAG for synthesis
		self.llm = self.rag.llm

	def research(self, topic: str, goals: str) -> Dict[str, str]:
		# Use the RAG retriever to gather evidence
		question = f"{topic}. {goals}"
		rag_out = self.rag.ask(question)
		findings_text = rag_out["answer"]

		# Synthesize structured notes
		prompt = INVESTIGATOR_PROMPT.format_messages(
			topic=topic, goals=goals, findings=findings_text
		)
		notes = self.llm.invoke(prompt).content
		return {"notes": notes, "sources": rag_out["sources"]}
