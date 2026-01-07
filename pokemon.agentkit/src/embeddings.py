import os
from typing import List, Optional

import google.generativeai as genai
from dotenv import load_dotenv
from langchain_core.embeddings import Embeddings


class GeminiEmbeddings(Embeddings):
	"""Envoltorio mínimo de Embeddings de LangChain alrededor de las incrustaciones de Google Generative AI.

	Implementa embed_documents y embed_query para compatibilidad con LangChain VectorStores.
	"""

	def __init__(self, model: str = "models/text-embedding-004", api_key: Optional[str] = None):
		load_dotenv()
		key = api_key or os.getenv("GOOGLE_API_KEY")
		if not key:
			raise RuntimeError("GOOGLE_API_KEY no establecida. Configúrala en tu entorno.")
		genai.configure(api_key=key)
		# El cliente usa IDs de cadena como "models/text-embedding-004"
		if not model.startswith("models/"):
			model = f"models/{model}"
		self.model = model

	def embed_documents(self, texts: List[str]) -> List[List[float]]:
		embeddings: List[List[float]] = []
		for t in texts:
			# Proteger cadenas vacías para evitar errores de API
			content = t if (t and t.strip()) else " "
			result = genai.embed_content(model=self.model, content=content)
			vec = result.get("embedding") if isinstance(result, dict) else getattr(result, "embedding", None)
			if not vec:
				raise RuntimeError("Fallo al obtener incrustación de la respuesta de la API de Gemini.")
			embeddings.append(vec)
		return embeddings

	def embed_query(self, text: str) -> List[float]:
		content = text if (text and text.strip()) else " "
		result = genai.embed_content(model=self.model, content=content)
		vec = result.get("embedding") if isinstance(result, dict) else getattr(result, "embedding", None)
		if not vec:
			raise RuntimeError("Fallo al obtener incrustación de la respuesta de la API de Gemini.")
		return vec


def get_embeddings(model: str = "text-embedding-004", api_key: Optional[str] = None) -> Embeddings:
	"""Fábrica que devuelve una instancia de Embeddings compatible con LangChain para Gemini.

	Args:
		model: ID del modelo de incrustaciones de Google (con o sin el prefijo "models/").
		api_key: Clave API explícita opcional; por defecto usa la variable de entorno GOOGLE_API_KEY.
	"""
	return GeminiEmbeddings(model=model, api_key=api_key)
