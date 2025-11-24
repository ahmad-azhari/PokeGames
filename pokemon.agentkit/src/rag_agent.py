import os
from typing import Optional

from langchain_openai import ChatOpenAI
from langchain_community.vectorstores import Chroma
from langchain.chains import RetrievalQA

from prompts import RAG_QA_PROMPT
from embeddings import get_embeddings


class RAGAgent:
	"""Simple Retrieval-Augmented Generation agent using a persisted Chroma store."""

	def __init__(
		self,
		persist_directory: str = os.path.join("data", "chroma"),
		embedding_model: str = "text-embedding-3-small",
		model: str = "gpt-4o-mini",
		temperature: float = 0.2,
		api_key: Optional[str] = None,
	):
		key = api_key or os.getenv("OPENAI_API_KEY")
		if not key:
			raise RuntimeError("OPENAI_API_KEY not set. Configure it in your environment.")

		self.embeddings = get_embeddings(model=embedding_model, api_key=key)
		self.vs = Chroma(
			embedding_function=self.embeddings,
			persist_directory=persist_directory,
			collection_name="pokemon-knowledge",
		)

		self.llm = ChatOpenAI(model=model, temperature=temperature, api_key=key)
		self.retriever = self.vs.as_retriever(search_kwargs={"k": 4})

		self.chain = RetrievalQA.from_chain_type(
			llm=self.llm,
			retriever=self.retriever,
			chain_type="stuff",
			chain_type_kwargs={"prompt": RAG_QA_PROMPT},
			return_source_documents=True,
		)

	def ask(self, question: str) -> dict:
		"""Query the knowledge base. Returns dict with 'result' and 'sources'."""
		out = self.chain.invoke({"query": question})
		sources = [
			{"metadata": d.metadata, "snippet": (d.page_content[:300] + ("..." if len(d.page_content) > 300 else ""))}
			for d in out.get("source_documents", [])
		]
		return {"answer": out.get("result", ""), "sources": sources}

