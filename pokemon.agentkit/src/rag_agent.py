# rag_agent.py
import os
from typing import Optional, Dict, Any

from langchain_chroma import Chroma
from embeddings import get_embeddings

from openai import AsyncOpenAI
from agents import Agent, Runner, trace, gen_trace_id, OpenAIChatCompletionsModel
from agents.model_settings import ModelSettings


from agentes.prompts import RAG_QA_PROMPT


class RAGAgent:
    """
    RAGAgent reimplementado como un AGENTE OpenAI.
    - Recupera contexto desde Chroma.
    - Usa modelo OpenAI para responder preguntas.
    - Devuelve answer + sources.
    """

    GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"

    def __init__(
        self,
        persist_directory: str = os.path.join("data", "chroma"),
        embedding_model: str = "text-embedding-3-large",
        api_key: Optional[str] = None,
    ):
        # --- vector store ---
        self.embeddings = get_embeddings(model=embedding_model, api_key=api_key)
        self.vs = Chroma(
            embedding_function=self.embeddings,
            persist_directory=persist_directory,
            collection_name="pokemon-knowledge",
        )

        # --- OpenAI Agent ---
        chat_client = AsyncOpenAI(base_url=self.GEMINI_BASE_URL, api_key=api_key)

        model = OpenAIChatCompletionsModel(
            model="gemini-2.5-flash",
            openai_client=chat_client,
        )

        self.agent = Agent(
            name="RAGAgent",
            instructions="Eres un asistente experto que responde usando el contexto proporcionado.",
            model=model,
        )

    async def ask(self, question: str) -> Dict[str, Any]:
        """
        Recupera contexto de Chroma y usa el agente OpenAI
        para generar una respuesta basada en dicho contexto.
        """

        # 1) Recuperación de documentos usando Chroma
        retriever = self.vs.as_retriever(search_kwargs={"k": 10})
        docs = retriever.invoke(question)

        context = "\n\n".join([d.page_content for d in docs])

        # Empaquetar fuentes
        sources = [
            {
                "metadata": d.metadata,
                "snippet": d.page_content[:300] + ("..." if len(d.page_content) > 300 else "")
            }
            for d in docs
        ]

        # 2) Construir prompt RAG
        prompt_text = RAG_QA_PROMPT.format(context=context, question=question)

        # 3) Ejecutar modelo con trazado
        with trace(gen_trace_id()):
            resp = await Runner.run(self.agent, prompt_text)

        answer = resp.final_output
        return {
            "answer": answer,
            "sources": sources
        }
