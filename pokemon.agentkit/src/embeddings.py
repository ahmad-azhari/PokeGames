import os
from typing import List, Optional
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from dotenv import load_dotenv

def get_embeddings(model: str = "models/text-embedding-004", api_key: Optional[str] = None):
    load_dotenv()
    return GoogleGenerativeAIEmbeddings(
        model=model,
        google_api_key=api_key or os.getenv("GOOGLE_API_KEY")
    )