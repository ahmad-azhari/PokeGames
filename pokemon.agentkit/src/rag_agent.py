# rag_agent.py
import os
from typing import Optional, Dict, Any
import google.generativeai as genai

from langchain_chroma import Chroma
from embeddings import get_embeddings

class RAGAgent:
    """
    RAGAgent reimplementado usando Google GenAI directamente.
    - Recupera contexto desde Chroma.
    - Usa Gemini para responder preguntas basadas en el contexto.
    """

    def __init__(
        self,
        persist_directory: str = os.path.join("data", "chroma"),
        embedding_model: str = "text-embedding-004",
        api_key: Optional[str] = None,
        model_name: str = "gemini-2.5-flash"
    ):
        if api_key:
            genai.configure(api_key=api_key)
            
        self.model = genai.GenerativeModel(model_name)
        
        # --- almacén de vectores ---
        self.embeddings = get_embeddings(model=embedding_model, api_key=api_key)
        self.vs = Chroma(
            embedding_function=self.embeddings,
            persist_directory=persist_directory,
            collection_name="pokemon-knowledge",
        )

    async def ask(self, question: str) -> Dict[str, Any]:
        """
        Recupera contexto de Chroma y usa Gemini para generar una respuesta.
        """

        # 1) Recuperación de documentos usando Chroma
        retriever = self.vs.as_retriever(search_kwargs={"k": 10})
        docs = await retriever.ainvoke(question)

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
        prompt_text = f"""Eres un asistente útil. Responde la pregunta usando el contexto a continuación.
        
        Contexto:
        {context}
        
        Pregunta: 
        {question}
        """

        # 3) Ejecutar modelo con trazado
        resp = await self.model.generate_content_async(prompt_text)

        answer = resp.text
        return {
            "answer": answer,
            "sources": sources
        }
