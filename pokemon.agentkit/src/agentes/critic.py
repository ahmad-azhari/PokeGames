# agents/critic.py
import os
from agents import Agent, Runner, trace, gen_trace_id, OpenAIChatCompletionsModel
from agents.model_settings import ModelSettings
from agentes.prompts import CRITIC_PROMPT
from openai import AsyncOpenAI


class Critic:

    def __init__(self, model_name, key):

        GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
        chat_client = AsyncOpenAI(base_url=GEMINI_BASE_URL, api_key=key)

        # 🔥 AGENTE REAL
        self.agent = Agent(
            name="CriticAgent",
            instructions="Eres un crítico estricto de calidad textual.",
            model=OpenAIChatCompletionsModel(
                model=model_name,
                openai_client=chat_client,
            )
        )

    async def review(self, topic, draft):
        messages = CRITIC_PROMPT.format_messages(topic=topic, draft=draft)
        prompt = "\n\n".join([m.content for m in messages])

        with trace(gen_trace_id()):
            result = await Runner.run(self.agent, prompt)

        return result.final_output
