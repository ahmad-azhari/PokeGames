from __future__ import annotations

from typing import Any, Dict

from embeddings import get_vectorstore


class RAGAgent:
    """Agente RAG minimalista: SOLO Chroma (sin CSV fallback)."""

    def __init__(self):
        self.vs = get_vectorstore()

    def ask(self, question: str) -> Dict[str, Any]:
        retriever = self.vs.as_retriever(search_kwargs={"k": 3})
        docs = retriever.invoke(question)
        context = "\n\n".join([d.page_content for d in docs])
        context = (context or "").strip()
        if not context:
            return {"answer": "No se encontró información específica.", "source": "none"}

        answer = f"FUENTE: CHROMA\n\n{context}"
        return {"answer": answer, "source": "chroma"}