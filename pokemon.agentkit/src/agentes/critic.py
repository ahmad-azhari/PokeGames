# agents/critic.py

import os
import re 
from agents import Agent, Runner, trace, gen_trace_id, OpenAIChatCompletionsModel
from agentes.prompts import CRITIC_PROMPT
from openai import AsyncOpenAI
from tools import count_words 

class Critic:
    def __init__(self, model_name, key):
        
        GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"       
        chat_client = AsyncOpenAI(base_url=GEMINI_BASE_URL, api_key=key)
        
        self.agent = Agent(
            name="CriticAgent",
            instructions=(
                "Eres un crítico literario y de calidad muy estricto. "
                "Tu trabajo es revisar los borradores de informes. "
                "Debes verificar el contenido (precisión, tono, estructura) y la forma. "
                "Antes de la revisión, usa la tool 'count_words' para obtener el número exacto de palabras. "
                "Si el texto tiene menos de 50 palabras, genera feedback estricto pidiendo más detalle. "
                "Si el texto es adecuado y cumple con el estilo, devuelve 'APROBADO'."
            ),
            
            tools=[count_words],
            model=OpenAIChatCompletionsModel(
                model=model_name,
                openai_client=chat_client,
            )
        )

    async def review(self, topic, draft, style):
        # Preparar el prompt base para la revisión
        messages = CRITIC_PROMPT.format_messages(
            topic=topic,
            draft=draft,
            style=style
        )
        base_prompt = "\n\n".join([m.content for m in messages])
        
        # Construir el prompt final con las instrucciones de delimitador
        prompt = (
             f"{base_prompt}\n\n"
             "Analiza el borrador. Si hay errores, proporciona la crítica. Si no, devuelve 'APROBADO'.\n"
             "Devuelve ÚNICAMENTE tu crítica o la palabra APROBADO entre <<<FEEDBACK>>> y <<<FIN>>>."
        )

        # Ejecutar el agente (el LLM decide si llama a count_words primero)
        with trace(gen_trace_id()):
            result = await Runner.run(self.agent, prompt)
            
        output = result.final_output

        m = re.search(r"<<<FEEDBACK>>>(.*?)<<<FIN>>>", output, flags=re.S)
        
        # El Orchestrator recibirá la crítica o la palabra 'APROBADO'
        return m.group(1).strip() if m else output