import os
import pandas as pd
from typing import Optional, Dict, Any
from langchain_chroma import Chroma
from embeddings import get_embeddings

class RAGAgent:
    def __init__(
        self,
        persist_directory: str = "data/chroma",
        embedding_model: str = "text-embedding-004",
        api_key: Optional[str] = None
    ):
        self.embeddings = get_embeddings(model=embedding_model, api_key=api_key)
        self.vs = Chroma(
            embedding_function=self.embeddings,
            persist_directory=persist_directory,
            collection_name="pokemon-knowledge",
        )
        self.csv_fallback = "data/NationalDex.csv"

    async def ask(self, question: str) -> Dict[str, Any]:
        try:
            retriever = self.vs.as_retriever(search_kwargs={"k": 3})
            docs = await retriever.ainvoke(question)
            context = "\n\n".join([d.page_content for d in docs])
            if (not context or "Sin datos" in context) and os.path.exists(self.csv_fallback):
                df = pd.read_csv(self.csv_fallback)
                res = df[df.apply(lambda row: question.lower() in str(row).lower(), axis=1)]
                if not res.empty:
                    context = res.head(1).to_string()
                
            return {"answer": context if context else "No se encontró información específica."}
        except Exception as e:
            return {"answer": f"Error al consultar la base: {str(e)}"}