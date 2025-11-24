from langchain_openai import ChatOpenAI

from prompts import CRITIC_PROMPT


class Critic:
	def __init__(self, llm: ChatOpenAI):
		self.llm = llm

	def review(self, topic: str, draft: str) -> str:
		prompt = CRITIC_PROMPT.format_messages(topic=topic, draft=draft)
		return self.llm.invoke(prompt).content
