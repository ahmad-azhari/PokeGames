import os
from typing import List, Optional

import google.generativeai as genai
from dotenv import load_dotenv
from langchain_core.embeddings import Embeddings


class GeminiEmbeddings(Embeddings):
	"""Minimal LangChain Embeddings wrapper around Google Generative AI embeddings.

	Implements embed_documents and embed_query for compatibility with LangChain VectorStores.
	"""

	def __init__(self, model: str = "models/text-embedding-004", api_key: Optional[str] = None):
		load_dotenv()
		key = api_key or os.getenv("GOOGLE_API_KEY")
		if not key:
			raise RuntimeError("GOOGLE_API_KEY not set. Configure it in your environment.")
		genai.configure(api_key=key)
		# The client uses string IDs like "models/text-embedding-004"
		if not model.startswith("models/"):
			model = f"models/{model}"
		self.model = model

	def embed_documents(self, texts: List[str]) -> List[List[float]]:
		embeddings: List[List[float]] = []
		for t in texts:
			# Guard empty strings to avoid API errors
			content = t if (t and t.strip()) else " "
			result = genai.embed_content(model=self.model, content=content)
			vec = result.get("embedding") if isinstance(result, dict) else getattr(result, "embedding", None)
			if not vec:
				raise RuntimeError("Failed to obtain embedding from Gemini API response.")
			embeddings.append(vec)
		return embeddings

	def embed_query(self, text: str) -> List[float]:
		content = text if (text and text.strip()) else " "
		result = genai.embed_content(model=self.model, content=content)
		vec = result.get("embedding") if isinstance(result, dict) else getattr(result, "embedding", None)
		if not vec:
			raise RuntimeError("Failed to obtain embedding from Gemini API response.")
		return vec


def get_embeddings(model: str = "text-embedding-004", api_key: Optional[str] = None) -> Embeddings:
	"""Factory returning a LangChain-compatible Embeddings instance for Gemini.

	Args:
		model: Google embeddings model id (with or without the "models/" prefix).
		api_key: Optional explicit API key; defaults to env var GOOGLE_API_KEY.
	"""
	return GeminiEmbeddings(model=model, api_key=api_key)

