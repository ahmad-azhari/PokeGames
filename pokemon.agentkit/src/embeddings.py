import os
from typing import List, Optional
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from dotenv import load_dotenv

from pathlib import Path
from langchain_chroma import Chroma

def get_embeddings(model: str = "models/text-embedding-004", api_key: Optional[str] = None):
    load_dotenv()
    return GoogleGenerativeAIEmbeddings(
        model=model,
        google_api_key=api_key or os.getenv("GOOGLE_API_KEY")
    )


_VS: Chroma | None = None


def get_vectorstore(
    persist_directory: str | Path | None = None,
    collection_name: str = "pokemon-knowledge",
    embedding_model: str = "models/text-embedding-004",
    api_key: Optional[str] = None,
) -> Chroma:
    """Devuelve un Chroma listo para consulta.

    Nota: este proyecto asume que SIEMPRE usa Chroma (sin fallback CSV).
    """
    global _VS
    if _VS is not None:
        return _VS

    load_dotenv()
    resolved_key = api_key or os.getenv("GOOGLE_API_KEY")
    if not resolved_key:
        raise RuntimeError("GOOGLE_API_KEY no configurada (necesaria para embeddings y Chroma).")

    root_dir = Path(__file__).resolve().parents[1]
    persist_path = Path(persist_directory) if persist_directory else (root_dir / "data" / "chroma")
    if not persist_path.exists():
        raise RuntimeError(f"No existe el directorio de Chroma: {persist_path}")

    embeddings = get_embeddings(model=embedding_model, api_key=resolved_key)
    _VS = Chroma(
        embedding_function=embeddings,
        persist_directory=str(persist_path),
        collection_name=collection_name,
    )
    return _VS