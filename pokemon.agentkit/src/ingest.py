import os
import glob
from typing import List, Optional

from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import Chroma

from embeddings import get_embeddings


def load_pdfs(paths: List[str]):
	docs = []
	for p in paths:
		loader = PyPDFLoader(p)
		docs.extend(loader.load())
	return docs


def build_vectorstore(
	data_glob: str = os.path.join("data", "*.pdf"),
	persist_directory: str = os.path.join("data", "chroma"),
	chunk_size: int = 800,
	chunk_overlap: int = 100,
	embedding_model: str = "text-embedding-3-small",
	api_key: Optional[str] = None,
):
	pdf_paths = glob.glob(data_glob)
	if not pdf_paths:
		raise FileNotFoundError(f"No PDFs found with pattern: {data_glob}")

	raw_docs = load_pdfs(pdf_paths)
	splitter = RecursiveCharacterTextSplitter(
		chunk_size=chunk_size, chunk_overlap=chunk_overlap, separators=["\n\n", "\n", " ", ""]
	)
	chunks = splitter.split_documents(raw_docs)

	embeddings = get_embeddings(model=embedding_model, api_key=api_key)

	os.makedirs(persist_directory, exist_ok=True)
	vs = Chroma.from_documents(
		documents=chunks,
		embedding=embeddings,
		persist_directory=persist_directory,
		collection_name="pokemon-knowledge",
	)
	vs.persist()
	return vs


if __name__ == "__main__":
	# Simple CLI
	print("Building vectorstore from PDFs in ./data ...")
	vs = build_vectorstore()
	print(f"Done. Collection size: {vs._collection.count()} chunks.")
