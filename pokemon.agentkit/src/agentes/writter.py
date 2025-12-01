# agents/writter.py
import os
from agents import Agent, Runner, trace, gen_trace_id, OpenAIChatCompletionsModel
from agents.model_settings import ModelSettings
from agentes.prompts import WRITER_PROMPT
from openai import AsyncOpenAI


class Writter:

    def __init__(self, model_name, key):
        
        GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
        chat_client = AsyncOpenAI(base_url=GEMINI_BASE_URL, api_key=key)

        # 🔥 AGENTE REAL
        self.agent = Agent(
            name="WriterAgent",
            instructions="Eres un escritor profesional.",
            model=OpenAIChatCompletionsModel(
                model=model_name,
                openai_client=chat_client,
            )
        )

    async def draft(self, topic, style, research_notes):
        prompt = WRITER_PROMPT.format(
            topic=topic, style=style, research_notes=research_notes
        )
        with trace(gen_trace_id()):
            result = await Runner.run(self.agent, prompt)
        return result.final_output

    async def revise(self, topic, style, draft, critique, research_notes=None):
        # Acepta research_notes (opcional) y lo incluye al formatear el prompt.
        base = WRITER_PROMPT.format(
            topic=topic,
            style=style,
            draft=draft,
            critique=critique,
            research_notes=research_notes or ""
        )

        prompt = (
            f"{base}\n\n"
            "Revisa el texto según la crítica.\n"
            "Devuelve solo el texto revisado entre <<<REVISADO>>> y <<<FIN>>>."
        )

        with trace(gen_trace_id()):
            result = await Runner.run(self.agent, prompt)

        output = result.final_output

        import re
        m = re.search(r"<<<REVISADO>>>(.*?)<<<FIN>>>", output, flags=re.S)
        return m.group(1).strip() if m else output
