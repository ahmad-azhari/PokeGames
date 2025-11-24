import os
from typing import Optional

from langchain_openai import OpenAIEmbeddings


def get_embeddings(model: str = "text-embedding-3-small", api_key: Optional[str] = None) -> OpenAIEmbeddings:
	"""
	Return a configured OpenAIEmbeddings instance.

	Parameters
	- model: OpenAI embedding model name. Defaults to "text-embedding-3-small" (1536 dims).
	- api_key: Optional override for OPENAI_API_KEY. Falls back to env var.
	"""
	key = api_key or os.getenv("OPENAI_API_KEY")
	if not key:
		raise RuntimeError("OPENAI_API_KEY not set. Configure it in your environment.")

	return OpenAIEmbeddings(model=model, api_key=key)
