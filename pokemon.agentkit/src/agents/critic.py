import google.generativeai as genai

from agents.prompts import CRITIC_PROMPT


class Critic:
	def __init__(self, model):
		self.model = model  # Gemini GenerativeModel

	def review(self, topic: str, draft: str) -> str:
		messages = CRITIC_PROMPT.format_messages(topic=topic, draft=draft)
		prompt_text = "\n\n".join([m.content if hasattr(m, "content") else str(m) for m in messages])
		resp = self.model.generate_content(prompt_text)
		return getattr(resp, "text", "")
