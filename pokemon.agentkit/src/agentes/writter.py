# agents/writter.py
import os
import re 
from agents import Agent, Runner, trace, gen_trace_id, OpenAIChatCompletionsModel
from agentes.prompts import WRITTER_DRAFT_PROMPT, WRITTER_REVISE_PROMPT
from openai import AsyncOpenAI
from tools import save_text_to_file 

class Writter:
    def __init__(self, model_name, key):
        
        GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
        chat_client = AsyncOpenAI(base_url=GEMINI_BASE_URL, api_key=key)
        
        self.agent = Agent(
            name="WriterAgent",
            instructions=(
                "Eres un escritor profesional y talentoso. Tu objetivo es crear un informe detallado basado en las notas de investigación. "
                "Cuando el informe esté finalmente aprobado y listo para ser entregado, debes usar la tool 'save_text_to_file' "
                "para guardar el contenido en un archivo llamado 'informe_{topic_name}.md' en la carpeta 'outputs'. "
                "No uses la herramienta en borradores o revisiones, solo al final."
            ),
            tools=[save_text_to_file], 
            model=OpenAIChatCompletionsModel(
                model=model_name,
                openai_client=chat_client,
            )
        )

    async def draft(self, topic, notes, style):
        messages = WRITTER_DRAFT_PROMPT.format_messages(
            topic=topic,
            notes=notes,
            style=style 
        )
        prompt = "\n\n".join([m.content for m in messages])

        with trace(gen_trace_id()):
            result = await Runner.run(self.agent, prompt)
            draft = result.final_output
            
        return draft

    async def revise(self, topic, draft, critique, notes, style):
        messages = WRITTER_REVISE_PROMPT.format_messages(
            topic=topic,
            draft=draft,
            critique=critique,  
            notes=notes,
            style=style
        )
        
        base_prompt = "\n\n".join([m.content for m in messages])

        prompt = (
             f"{base_prompt}\n\n"
             "Revisa el texto según la crítica.\n"
             "Devuelve solo el texto revisado entre <<<REVISADO>>> y <<<FIN>>>."
        )

        with trace(gen_trace_id()):
            result = await Runner.run(self.agent, prompt)
            
        output = result.final_output
        
        m = re.search(r"<<<REVISADO>>>(.*?)<<<FIN>>>", output, flags=re.S)

        return m.group(1).strip() if m else output