# agents/investigator.py
import os
from agents import Agent, Runner, trace, gen_trace_id, OpenAIChatCompletionsModel
from agents.model_settings import ModelSettings
from agentes.prompts import INVESTIGATOR_PROMPT
from rag_agent import RAGAgent
from openai import AsyncOpenAI


class Investigator:
    def __init__(self, rag: RAGAgent, model_name, key):
        self.rag = rag

        GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
        chat_client = AsyncOpenAI(base_url=GEMINI_BASE_URL, api_key=key)

        # 🔥 AGENTE REAL
        self.agent = Agent(
            name="InvestigatorAgent",
            instructions="Eres un investigador experto.",
            model=OpenAIChatCompletionsModel(
                model=model_name,
                openai_client=chat_client,
            )
        )

    async def research(self, topic, goals):
        rag_data = await self.rag.ask(f"{topic}. {goals}")
        findings = rag_data["answer"]

        messages = INVESTIGATOR_PROMPT.format_messages(
            topic=topic,
            goals=goals,
            findings=findings
        )

        prompt = "\n\n".join([m.content for m in messages])

        with trace(gen_trace_id()):
            result = await Runner.run(self.agent, prompt)

        notes = result.final_output

        return {"notes": notes, "sources": rag_data["sources"]}
