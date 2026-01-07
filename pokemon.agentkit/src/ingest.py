import csv
import os
import re
from pathlib import Path
from typing import Dict, List, Optional

from dotenv import load_dotenv
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import Chroma

from embeddings import get_embeddings

# Resolver base del proyecto (pokemon.agentkit/) relativo a este archivo
BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"
DEFAULT_PERSIST_DIR = DATA_DIR / "chroma"
DEFAULT_CSV_PATH = DATA_DIR / "NationalDex.csv"


def _normalize_key(key: str) -> str:
	# Colapsar cualquier espacio en blanco (incluyendo saltos de línea) y eliminar comillas/espacios
	k = re.sub(r"\s+", " ", (key or "").strip())
	if k.startswith("\"") and k.endswith("\""):
		k = k[1:-1]
	return k


def _normalize_row(row: Dict[str, str]) -> Dict[str, str]:
	return {_normalize_key(k): (v or "").strip() for k, v in row.items()}


def _row_to_text(row: Dict[str, str]) -> str:
	# Campos comunes con respaldos robustos
	name = row.get("Pokemon Name") or row.get("Name") or row.get("Pokémon") or ""
	national = row.get("National Dex") or row.get("National Dex #") or row.get("National Pokedex") or ""
	generation = row.get("Generation") or ""

	type_main = row.get("Type") or ""
	type1 = row.get("Type I") or row.get("Type 1") or ""
	type2 = row.get("Type II") or row.get("Type 2") or ""

	hp = row.get("HP") or ""
	atk = row.get("Attack") or ""
	dfn = row.get("Defense") or ""
	spa = row.get("Special Attack") or row.get("Sp. Atk") or row.get("SpA") or row.get("Special Attack") or ""
	spd = row.get("Special Defense") or row.get("Sp. Def") or row.get("SpD") or row.get("Special Defense") or ""
	spe = row.get("Speed") or ""

	a1 = row.get("Ability I") or row.get("Ability 1") or row.get("Ability") or ""
	a2 = row.get("Ability II") or row.get("Ability 2") or ""
	ha = row.get("Hidden Ability") or row.get("Hidden") or ""

	parts: List[str] = []
	title = f"{name} (Gen {generation})" if generation else name
	if national:
		title = f"#{national} {title}" if title else f"#{national}"
	if title:
		parts.append(title)

	# Tipos
	type_text = ""
	if type_main:
		type_text = type_main
	elif type1 and type2:
		type_text = f"{type1}/{type2}"
	elif type1:
		type_text = type1
	if type_text:
		parts.append(f"Tipos: {type_text}.")

	# Habilidades
	abilities = ", ".join([t for t in [a1, a2] if t])
	if ha:
		if abilities:
			abilities += f"; Hidden: {ha}"
		else:
			abilities = f"Hidden: {ha}"
	if abilities:
		parts.append(f"Habilidades: {abilities}.")

	# Estadísticas
	stats = []
	if hp: stats.append(f"HP {hp}")
	if atk: stats.append(f"Atk {atk}")
	if dfn: stats.append(f"Def {dfn}")
	if spa: stats.append(f"SpA {spa}")
	if spd: stats.append(f"SpD {spd}")
	if spe: stats.append(f"Spe {spe}")
	if stats:
		parts.append("Stats: " + ", ".join(stats) + ".")

	# Seleccionar algunos números de dex si están presentes
	kanto = row.get("Kanto Dex # (RBYFRLG)") or row.get("Kanto Dex # (LGPE)") or ""
	if kanto:
		parts.append(f"Dex de Kanto: {kanto}.")

	return " ".join(p for p in parts if p)


def _row_metadata(row: Dict[str, str]) -> Dict[str, str]:
	md = {}
	for key in [
		"National Dex",
		"Pokemon Name",
		"Generation",
		"Type",
		"Type I",
		"Type II",
	]:
		k = key
		if k in row and row[k]:
			md[_normalize_key(k)] = row[k]
	md["source"] = "NationalDex.csv"
	return md


def build_documents_from_csv(csv_path: str) -> List[Document]:
	docs: List[Document] = []
	with open(csv_path, "r", encoding="utf-8-sig", newline="") as f:
		reader = csv.DictReader(f)
		for idx, raw_row in enumerate(reader):
			row = _normalize_row(raw_row)
			text = _row_to_text(row)
			if not text:
				continue
			metadata = _row_metadata(row)
			# IDs útiles
			metadata["row_index"] = str(idx)
			name = row.get("Pokemon Name") or ""
			ndex = row.get("National Dex") or ""
			if name or ndex:
				metadata["id"] = f"{ndex}-{name}".strip("-")
			docs.append(Document(page_content=text, metadata=metadata))
	return docs


def build_vectorstore(
	csv_path: str | os.PathLike[str] = DEFAULT_CSV_PATH,
	persist_directory: str | os.PathLike[str] = DEFAULT_PERSIST_DIR,
	collection_name: str = "pokemon-knowledge",
	embedding_model: str = "text-embedding-004",
	api_key: Optional[str] = None,
) -> Chroma:
	"""Construir y persistir un almacén de vectores Chroma desde el CSV de Pokémon."""
	load_dotenv()
	persist_directory = str(persist_directory)
	csv_path = str(csv_path)
	os.makedirs(persist_directory, exist_ok=True)

	docs = build_documents_from_csv(csv_path)
	if not docs:
		raise RuntimeError("No se construyeron documentos desde el CSV. Verifica el formato del archivo.")

	# Dividir (son cortos pero esto mantiene consistencia para filas/formas más largas)
	splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=50)
	chunks = splitter.split_documents(docs)

	embeddings = get_embeddings(model=embedding_model, api_key=api_key)

	vs = Chroma.from_documents(
		documents=chunks,
		embedding=embeddings,
		persist_directory=persist_directory,
		collection_name=collection_name,
	)
	# Asegurar persistencia en disco
	vs.persist()
	return vs


if __name__ == "__main__":
	# Construir el almacén e imprimir estadísticas básicas
	store = build_vectorstore()
	print("Almacén de vectores construido y persistido en:", str(DEFAULT_PERSIST_DIR))
