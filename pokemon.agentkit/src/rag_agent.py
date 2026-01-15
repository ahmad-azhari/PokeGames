from __future__ import annotations

import os
from typing import Any, Dict, Optional

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_core.messages import HumanMessage
from langchain_core.tools import tool
from langchain_google_genai import ChatGoogleGenerativeAI

from embeddings import get_vectorstore


@tool
def chroma_retrieve(query: str) -> str:
    """Recupera contexto del Pokémon desde Chroma.

    Devuelve texto crudo (page_content) concatenado; no inventa datos.
    """
    if not query:
        return ""

    vs = get_vectorstore()
    retriever = vs.as_retriever(search_kwargs={"k": 3})
    docs = retriever.invoke(query)
    context = "\n\n".join([d.page_content for d in docs])
    return (context or "").strip()


class RAGAgent:
    """Agente RAG: usa un LLM para decidir cómo recuperar contexto (tool calling).

    Nota: para mantener compatibilidad con el resto del proyecto, `ask()` devuelve
    un diccionario con `answer` y `source`.
    """

    def __init__(
        self,
        llm: Optional[ChatGoogleGenerativeAI] = None,
    ):
        # Cargamos .env por si este módulo se usa sin pasar por main.py
        load_dotenv()

        if llm is None:
            api_key = os.getenv("GOOGLE_API_KEY")
            if not api_key:
                raise RuntimeError(
                    "Falta GOOGLE_API_KEY en el entorno/.env (necesaria para el agente RAG)."
                )
            llm = ChatGoogleGenerativeAI(
                model="gemini-1.5-flash",
                google_api_key=api_key,
                convert_system_message_to_human=True,
                temperature=0.0,
                max_tokens=700,
                request_timeout=30,
                retries=1,
            )

        # Creamos un agente real (tool calling). No hacemos import desde tools.py para evitar ciclos.
        self._agent = create_agent(llm, tools=[chroma_retrieve], debug=False)

    def ask(self, question: str) -> Dict[str, Any]:
        """Devuelve contexto crudo para el Pokémon usando un agente.

        La salida final se mantiene como texto de contexto (para que otras tools lo procesen).
        """
        q = (question or "").strip()
        if not q:
            return {"answer": "", "source": "none"}

        prompt = (
            "Eres un agente de recuperación RAG para Pokémon.\n"
            "Objetivo: devolver contexto crudo y útil para redactar un informe.\n\n"
            "Reglas:\n"
            "- Debes llamar a la tool `chroma_retrieve` al menos una vez.\n"
            "- Puedes reintentar con variaciones del nombre (mayúsculas/minúsculas, sin tildes, etc.) si no hay resultados.\n"
            "- NO inventes datos y NO añadas explicaciones.\n"
            "- Tu `FINAL` debe ser SOLO el texto del contexto (sin encabezados tipo 'RESPUESTA:' ni comentarios).\n\n"
            f"Consulta: {q}"
        )

        try:
            res = self._agent.invoke({"messages": [HumanMessage(content=prompt)]})
            msgs = res.get("messages") or []
            final_text = (getattr(msgs[-1], "content", "") or "").strip() if msgs else ""
        except Exception:
            final_text = ""

        # Fallback (por si el agente falla): retrieval directo.
        if not final_text:
            try:
                final_text = chroma_retrieve.invoke(q)  # type: ignore[attr-defined]
            except Exception:
                final_text = ""

        final_text = (final_text or "").strip()
        if not final_text:
            return {"answer": "No se encontró información específica.", "source": "none"}

        answer = f"{final_text}"
        return {"answer": answer, "source": "chroma"}