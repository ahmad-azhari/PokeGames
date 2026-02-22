import argparse
import csv
import os
import re
import shutil
from functools import lru_cache
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_google_genai import GoogleGenerativeAIEmbeddings

def get_embeddings(model: str = "models/text-embedding-004", api_key: Optional[str] = None):
    load_dotenv()
    return GoogleGenerativeAIEmbeddings(
        model=model,
        google_api_key=api_key or os.getenv("GOOGLE_API_KEY")
    )


_VS: Chroma | None = None

DEFAULT_COLLECTION_NAME = "pokemon-knowledge"


def _default_persist_path(persist_directory: str | Path | None = None) -> Path:
    root_dir = Path(__file__).resolve().parents[1]
    persist_path = Path(persist_directory) if persist_directory else (root_dir / "data" / "chroma")
    persist_path.mkdir(parents=True, exist_ok=True)
    return persist_path


@lru_cache(maxsize=4)
def _build_name_index(persist_path_str: str, collection_name: str) -> dict[str, str]:
    """Carga una vez todos los docs y crea un índice name(casefold)->document.

    Esto permite recuperar por nombre sin embeddings/API keys.
    """
    import chromadb

    client = chromadb.PersistentClient(path=persist_path_str)
    collection = client.get_or_create_collection(collection_name)
    res = collection.get(include=["documents", "metadatas"])

    documents = res.get("documents") or []
    metadatas = res.get("metadatas") or []

    index: dict[str, str] = {}
    for doc, meta in zip(documents, metadatas):
        if not doc or not meta:
            continue
        name = (meta.get("pokemon_name") or "").strip()
        if not name:
            continue
        key = name.casefold()
        # Preferimos el primero que aparezca (suele ser la forma base).
        index.setdefault(key, doc)
    return index


def retrieve_pokemon_context_no_embeddings(
    pokemon_name: str,
    *,
    persist_directory: str | Path | None = None,
    collection_name: str = DEFAULT_COLLECTION_NAME,
) -> str:
    """Recupera el documento por nombre desde Chroma sin embeddings.

    Útil cuando no se dispone de GOOGLE_API_KEY.
    """
    name = (pokemon_name or "").strip()
    if not name:
        return ""

    persist_path = _default_persist_path(persist_directory)

    # Primero intento exacto (rápido) y luego índice case-insensitive.
    try:
        import chromadb

        client = chromadb.PersistentClient(path=str(persist_path))
        collection = client.get_or_create_collection(collection_name)
        exact = collection.get(where={"pokemon_name": name}, include=["documents"])
        docs = exact.get("documents") or []
        if docs and docs[0]:
            return (docs[0] or "").strip()
    except Exception:
        # Si falla el filtro exacto (cambios de API), caemos al índice.
        pass

    index = _build_name_index(str(persist_path), collection_name)
    return (index.get(name.casefold()) or "").strip()


def retrieve_pokemon_context(
    query: str,
    *,
    persist_directory: str | Path | None = None,
    collection_name: str = DEFAULT_COLLECTION_NAME,
    k: int = 3,
    embedding_model: str = "models/text-embedding-004",
    api_key: Optional[str] = None,
) -> str:
    """Recupera contexto de Pokémon.

    - Primero intenta match por nombre (sin embeddings, sin API key).
    - Si no hay match, intenta búsqueda semántica con embeddings (requiere GOOGLE_API_KEY).
    """
    q = (query or "").strip()
    if not q:
        return ""

    # 1) Intento determinista por nombre
    by_name = retrieve_pokemon_context_no_embeddings(
        q,
        persist_directory=persist_directory,
        collection_name=collection_name,
    )
    if by_name:
        return by_name

    # 2) Fallback semántico (si hay credenciales)
    try:
        vs = get_vectorstore(
            persist_directory=persist_directory,
            collection_name=collection_name,
            embedding_model=embedding_model,
            api_key=api_key,
        )
        retriever = vs.as_retriever(search_kwargs={"k": int(k)})
        docs = retriever.invoke(q)
        context = "\n\n".join([d.page_content for d in docs])
        return (context or "").strip()
    except Exception:
        return ""


def get_vectorstore(
    persist_directory: str | Path | None = None,
    collection_name: str = DEFAULT_COLLECTION_NAME,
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

    persist_path = _default_persist_path(persist_directory)

    embeddings = get_embeddings(model=embedding_model, api_key=resolved_key)
    _VS = Chroma(
        embedding_function=embeddings,
        persist_directory=str(persist_path),
        collection_name=collection_name,
    )
    return _VS


def _normalize_header(header: str) -> str:
    h = (header or "").replace("\ufeff", "")
    h = re.sub(r"\s+", " ", h)
    return h.strip()


def _read_nationaldex_rows(csv_path: Path) -> list[dict[str, str]]:
    if not csv_path.exists():
        raise FileNotFoundError(f"No existe el CSV: {csv_path}")

    with open(csv_path, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            raise RuntimeError("CSV sin cabeceras.")

        # Normalizamos cabeceras que vienen con saltos de línea en el nombre.
        field_map = {name: _normalize_header(name) for name in reader.fieldnames}

        out: list[dict[str, str]] = []
        for row in reader:
            normalized: dict[str, str] = {}
            for raw_k, v in row.items():
                k = field_map.get(raw_k, _normalize_header(raw_k))
                normalized[k] = (v or "").strip()
            out.append(normalized)
        return out


def _row_to_text(row: dict[str, str]) -> str:
    dex = row.get("National Dex", "").strip()
    name = row.get("Pokemon Name", "").strip()
    gen = row.get("Generation", "").strip()

    type1 = row.get("Type I", "").strip()
    type2 = row.get("Type II", "").strip()
    types = "/".join([t for t in [type1, type2] if t])

    ab1 = row.get("Ability I", "").strip()
    ab2 = row.get("Ability II", "").strip()
    hidden = row.get("Hidden Ability", "").strip()
    abilities = ", ".join([a for a in [ab1, ab2] if a])

    hp = row.get("HP", "").strip()
    atk = row.get("Attack", "").strip()
    deff = row.get("Defense", "").strip()
    spa = row.get("Special Attack", "").strip()
    spd = row.get("Special Defense", "").strip()
    spe = row.get("Speed", "").strip()
    total = row.get("Total", "").strip()

    parts: list[str] = []
    header = f"#{dex} {name}".strip()
    if gen:
        header += f" (Gen {gen})"
    parts.append(header)

    if types:
        parts.append(f"Tipos: {types}.")

    if abilities or hidden:
        tail = ""
        if abilities:
            tail += abilities
        if hidden:
            tail += ("; " if tail else "") + f"Hidden: {hidden}"
        parts.append(f"Habilidades: {tail}.")

    # Usamos abreviaturas estándar para que process_and_translate_stats pueda
    # traducir y extraer números de forma fiable.
    stats_bits = []
    if hp:
        stats_bits.append(f"HP {hp}")
    if atk:
        stats_bits.append(f"Atk {atk}")
    if deff:
        stats_bits.append(f"Def {deff}")
    if spa:
        stats_bits.append(f"SpA {spa}")
    if spd:
        stats_bits.append(f"SpD {spd}")
    if spe:
        stats_bits.append(f"Spe {spe}")
    if total:
        stats_bits.append(f"Total {total}")
    if stats_bits:
        parts.append("Stats: " + ", ".join(stats_bits) + ".")

    # Añadimos un par de dex locales si existen (útil para queries que usen regiones).
    kanto = row.get("Kanto Dex # (RBYFRLG)", "").strip()
    if kanto:
        parts.append(f"Kanto Dex: {kanto}.")

    return " ".join(parts).strip()


def rebuild_chroma_from_csv(
    *,
    csv_path: Path,
    persist_directory: Path,
    collection_name: str = DEFAULT_COLLECTION_NAME,
    embedding_model: str = "models/text-embedding-004",
    api_key: Optional[str] = None,
    rebuild: bool = False,
    batch_size: int = 128,
) -> None:
    load_dotenv()
    resolved_key = api_key or os.getenv("GOOGLE_API_KEY")
    if not resolved_key:
        raise RuntimeError("GOOGLE_API_KEY no configurada (necesaria para generar embeddings).")

    persist_directory = Path(persist_directory)
    if rebuild and persist_directory.exists():
        shutil.rmtree(persist_directory)
    persist_directory.mkdir(parents=True, exist_ok=True)

    rows = _read_nationaldex_rows(csv_path)
    if not rows:
        raise RuntimeError("CSV sin filas de datos.")

    embeddings = get_embeddings(model=embedding_model, api_key=resolved_key)
    vs = Chroma(
        embedding_function=embeddings,
        persist_directory=str(persist_directory),
        collection_name=collection_name,
    )

    texts: list[str] = []
    metadatas: list[dict] = []
    ids: list[str] = []

    def flush() -> None:
        nonlocal texts, metadatas, ids
        if not texts:
            return
        vs.add_texts(texts=texts, metadatas=metadatas, ids=ids)
        texts, metadatas, ids = [], [], []

    for i, row in enumerate(rows, start=1):
        dex = row.get("National Dex", "").strip()
        name = row.get("Pokemon Name", "").strip()
        form = row.get("Form", "").strip()
        if not dex or not name:
            continue

        doc_id = f"dex:{dex}|name:{name}|form:{form}".lower()
        text = _row_to_text(row)
        if not text:
            continue

        texts.append(text)
        metadatas.append(
            {
                "national_dex": dex,
                "pokemon_name": name,
                "generation": row.get("Generation", "").strip(),
                "form": form,
                "type_1": row.get("Type I", "").strip(),
                "type_2": row.get("Type II", "").strip(),
            }
        )
        ids.append(doc_id)

        if len(texts) >= batch_size:
            flush()

        if i % 250 == 0:
            print(f"Indexando... {i}/{len(rows)}")

    flush()

    # Guardamos a disco explícitamente (según versión, puede ser noop, pero es seguro).
    try:
        vs.persist()  # type: ignore[attr-defined]
    except Exception:
        pass

    # Conteo aproximado (depende de implementación interna).
    try:
        count = vs._collection.count()  # type: ignore[attr-defined]
        print(f"OK: colección '{collection_name}' contiene {count} documentos.")
    except Exception:
        print(f"OK: embeddings generados en {persist_directory} (colección '{collection_name}').")


def main() -> None:
    root_dir = Path(__file__).resolve().parents[1]
    default_csv = root_dir / "data" / "NationalDex.csv"
    default_persist = root_dir / "data" / "chroma"

    p = argparse.ArgumentParser(description="(Re)genera embeddings y construye Chroma desde NationalDex.csv")
    p.add_argument("--csv", type=str, default=str(default_csv), help="Ruta al CSV NationalDex.csv")
    p.add_argument("--persist", type=str, default=str(default_persist), help="Directorio persistente de Chroma")
    p.add_argument("--collection", type=str, default=DEFAULT_COLLECTION_NAME, help="Nombre de la colección")
    p.add_argument("--model", type=str, default="models/text-embedding-004", help="Modelo de embeddings (Gemini)")
    p.add_argument("--rebuild", action="store_true", help="Borra el directorio de Chroma y lo reconstruye")
    p.add_argument("--batch-size", type=int, default=128, help="Tamaño de batch para add_texts")
    args = p.parse_args()

    rebuild_chroma_from_csv(
        csv_path=Path(args.csv),
        persist_directory=Path(args.persist),
        collection_name=args.collection,
        embedding_model=args.model,
        rebuild=bool(args.rebuild),
        batch_size=int(args.batch_size),
    )


if __name__ == "__main__":
    main()