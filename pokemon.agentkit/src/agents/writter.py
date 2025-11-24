from typing import Dict

from langchain_openai import ChatOpenAI

from prompts import WRITER_PROMPT, REVISION_PROMPT


class Writter:  # keep filename/class aligned with existing 'writter.py'
	def __init__(self, llm: ChatOpenAI):
		self.llm = llm

	def draft(self, topic: str, style: str, research_notes: str) -> str:
		prompt = WRITER_PROMPT.format_messages(
			topic=topic, style=style, research_notes=research_notes
		)
		return self.llm.invoke(prompt).content

	def revise(self, topic: str, style: str, draft: str, critique: str) -> str:
		prompt = REVISION_PROMPT.format_messages(
			topic=topic, style=style, draft=draft, critique=critique
		)
		return self.llm.invoke(prompt).content
