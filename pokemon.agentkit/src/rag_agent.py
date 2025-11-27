import os
from dotenv import load_dotenv
from typing import Optional

import google.generativeai as genai
from langchain_chroma import Chroma

from agents.prompts import RAG_QA_PROMPT
from embeddings import get_embeddings


class RAGAgent:
    """RAG agent using Chroma for retrieval and Gemini for generation."""

    def __init__(
        self,
        persist_directory: str = os.path.join("data", "chroma"),
        embedding_model: str = "text-embedding-004",
        model: str = "gemini-2.0-flash",
        temperature: float = 0.2,
        api_key: Optional[str] = None,
    ):
        load_dotenv()
        key = api_key or os.getenv("GOOGLE_API_KEY")
        if not key:
            raise RuntimeError("GOOGLE_API_KEY not set. Configure it in your environment.")

        # Embeddings + vector store
        self.embeddings = get_embeddings(model=embedding_model, api_key=key)
        self.vs = Chroma(
            embedding_function=self.embeddings,
            persist_directory=persist_directory,
            collection_name="pokemon-knowledge",
        )

        # Configure Gemini model
        genai.configure(api_key=key)
        self.model = genai.GenerativeModel(model)
        self.temperature = temperature

    def ask(self, question: str) -> dict:
        # Retrieve context
        retriever = self.vs.as_retriever(search_kwargs={"k": 4})
        docs = retriever.invoke(question)
        context = "\n\n".join([d.page_content for d in docs])

        prompt_text = RAG_QA_PROMPT.format(context=context, question=question)
        resp = self.model.generate_content(prompt_text)
        answer = resp.text if hasattr(resp, "text") else ""

        sources = [
            {"metadata": d.metadata, "snippet": (d.page_content[:300] + ("..." if len(d.page_content) > 300 else ""))}
            for d in docs
        ]

        return {"answer": answer, "sources": sources}
