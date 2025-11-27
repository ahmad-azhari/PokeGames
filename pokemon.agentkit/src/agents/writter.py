from typing import Dict

import google.generativeai as genai

from prompts import WRITER_PROMPT, REVISION_PROMPT


class Writter:  # keep filename/class aligned with existing 'writter.py'
	def __init__(self, model):
		self.model = model  # Gemini GenerativeModel

	def draft(self, topic: str, style: str, research_notes: str) -> str:
		messages = WRITER_PROMPT.format_messages(
			topic=topic, style=style, research_notes=research_notes
		)
		prompt_text = "\n\n".join([m.content if hasattr(m, "content") else str(m) for m in messages])
		resp = self.model.generate_content(prompt_text)
		return getattr(resp, "text", "")

	def revise(self, topic: str, style: str, draft: str, critique: str) -> str:
		messages = REVISION_PROMPT.format_messages(
			topic=topic, style=style, draft=draft, critique=critique
		)
		prompt_text = "\n\n".join([m.content if hasattr(m, "content") else str(m) for m in messages])
		resp = self.model.generate_content(prompt_text)
		return getattr(resp, "text", "")
