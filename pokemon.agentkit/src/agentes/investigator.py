# agents/investigator.py
import os
import re 
from agents import Agent, Runner, trace, gen_trace_id, OpenAIChatCompletionsModel
from agentes.prompts import INVESTIGATOR_PROMPT
from rag_agent import RAGAgent
from openai import AsyncOpenAI
from tools import normalize_text 

class Investigator:
    def __init__(self, rag: RAGAgent, model_name, key):
        self.rag = rag
        
        GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"        
        chat_client = AsyncOpenAI(base_url=GEMINI_BASE_URL, api_key=key)
        
        self.agent = Agent(
            name="InvestigatorAgent",
            instructions=(
                "Eres un investigador especializado en Pokémon. " 
                "Tu tarea es sintetizar los hallazgos del RAG en notas coherentes. "
                "Antes de analizar y sintetizar la información, usa la tool 'normalize_text' "
                "para limpiar el texto del finding y asegurar la calidad del procesamiento."
            ),
            
            tools=[normalize_text],
            model=OpenAIChatCompletionsModel(
                model=model_name,
                openai_client=chat_client,
            )
        )

    async def research(self, topic, goals):
        # Obtenemos contexto del RAG
        rag_data = await self.rag.ask(f"{topic}. {goals}")
        findings = rag_data["answer"]
        
        # Formateamos el prompt base
        messages = INVESTIGATOR_PROMPT.format_messages(
            topic=topic,
            goals=goals,
            findings=findings
        )
        base_prompt = "\n\n".join([m.content for m in messages])

        # Construir el prompt final con las instrucciones de delimitador
        prompt = (
             f"{base_prompt}\n\n"
             "Tu respuesta final debe ser solo las notas de investigación, delimitadas por <<<NOTES>>> y <<<FIN>>>."
        )

        # El agente recibe el prompt y decide si usar la tool (normalize_text).
        with trace(gen_trace_id()):
            result = await Runner.run(self.agent, prompt)
            
        output = result.final_output
        
        m = re.search(r"<<<NOTES>>>(.*?)<<<FIN>>>", output, flags=re.S)
        
        notes = m.group(1).strip() if m else output
            
        return {"notes": notes, "sources": rag_data["sources"]}