"""Build a Chroma vector index from the SQLite poke DB using OpenAI embeddings.

This script reads pokemons from `embeddings/chroma_db/poke.db`, composes a text
for each entry, computes embeddings (OpenAI preferred, fallback to sentence-transformers),
and persists them into a Chroma collection at `embeddings/chroma_db/vector_db/`.
"""
from __future__ import annotations

import os
import sqlite3
from pathlib import Path
from typing import List
import json
import numpy as np
try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

ROOT = Path(__file__).resolve().parents[1]
DB_SQLITE = ROOT / 'embeddings' / 'chroma_db' / 'poke.db'
VECTOR_DIR = ROOT / 'embeddings' / 'chroma_db' / 'vector_db'

try:
    import chromadb
    from chromadb.config import Settings
except Exception:
    chromadb = None

try:
    import openai
except Exception:
    openai = None

def read_pokemons(limit: int | None = None):
    conn = sqlite3.connect(str(DB_SQLITE))
    cur = conn.cursor()
    q = 'SELECT id,pokedex_number,name,image_path,data FROM pokemons'
    if limit:
        q += f' LIMIT {limit}'
    rows = cur.execute(q).fetchall()
    conn.close()
    return rows


def make_doc(row) -> str:
    pid, num, name, img, data = row
    parts = [f"Name: {name}"]
    if num:
        parts.append(f"Pokedex: {num}")
    if img:
        parts.append(f"Image: {img}")
    parts.append(f"Data: {str(data)}")
    return "\n".join(parts)


def get_openai_embeddings(texts: List[str], model: str = 'text-embedding-3-small') -> List[List[float]]:
    # support both openai>=1.0 (OpenAI client) and legacy
    if openai is None:
        raise RuntimeError('openai package not installed')
    api_key = os.environ.get('OPENAI_API_KEY')
    if not api_key:
        raise RuntimeError('OPENAI_API_KEY not set in environment')

    # Try new style
    try:
        if hasattr(openai, 'OpenAI'):
            client = openai.OpenAI(api_key=api_key)
            resp = client.embeddings.create(model=model, input=texts)
            return [e.embedding for e in resp.data]
        # legacy
        resp = openai.Embedding.create(model=model, input=texts)
        return [d['embedding'] for d in resp['data']]
    except Exception as e:
        raise


def fallback_local_embeddings(texts: List[str]) -> List[List[float]]:
    try:
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer('all-MiniLM-L6-v2')
        embs = model.encode(texts, show_progress_bar=False)
        return [e.tolist() for e in embs]
    except Exception as e:
        raise RuntimeError('No embedding provider available: ' + str(e))


def ensure_chroma_client(persist_dir: Path):
    if chromadb is None:
        raise RuntimeError('chromadb not installed')
    settings = Settings(chroma_db_impl='duckdb+parquet', persist_directory=str(persist_dir))
    client = chromadb.Client(settings=settings)
    return client


def build(persist_dir: Path = VECTOR_DIR, batch_size: int = 128):
    persist_dir.mkdir(parents=True, exist_ok=True)
    rows = read_pokemons()
    ids = [str(r[0]) for r in rows]
    docs = [make_doc(r) for r in rows]

    # Use local sentence-transformers only (no OpenAI calls)
    embed_fn = lambda texts: fallback_local_embeddings(texts)
    print('ℹ️ Using local sentence-transformers embeddings (no OpenAI)')

    # batch embed and add to collection (or fallback to local store)
    use_chroma = False
    chroma_client = None
    try:
        chroma_client = ensure_chroma_client(persist_dir)
        use_chroma = True
    except Exception as e:
        print('Chroma client not available or failed to init, will fallback to local vector store:', e)

    all_vectors = []
    for i in range(0, len(docs), batch_size):
        batch_docs = docs[i:i+batch_size]
        batch_ids = ids[i:i+batch_size]
        print(f'Embedding batch {i}..{i+len(batch_docs)-1} (size={len(batch_docs)})')
        vectors = embed_fn(batch_docs)
        all_vectors.extend(vectors)
        if use_chroma and chroma_client is not None:
            coll_name = 'poke_collection'
            try:
                collection = chroma_client.get_collection(name=coll_name)
            except Exception:
                collection = chroma_client.create_collection(name=coll_name)
            collection.add(ids=batch_ids, documents=batch_docs, embeddings=vectors)

    if use_chroma and chroma_client is not None:
        try:
            chroma_client.persist()
            print('Vector DB built and persisted to', str(persist_dir))
            return
        except Exception as e:
            print('Chroma persist failed, will save a local vector store instead:', e)

    # Fallback: save local vector store (ids.npy, embeddings.npy, docs.jsonl)
    store_dir = persist_dir / 'vector_store'
    store_dir.mkdir(parents=True, exist_ok=True)
    ids_arr = np.array(ids, dtype='U')
    emb_arr = np.array(all_vectors, dtype=np.float32)
    np.save(store_dir / 'ids.npy', ids_arr)
    np.save(store_dir / 'embeddings.npy', emb_arr)
    # docs as json lines
    with open(store_dir / 'docs.jsonl', 'w', encoding='utf-8') as fh:
        for d in docs:
            fh.write(json.dumps({'doc': d}, ensure_ascii=False) + '\n')
    print('Saved local vector store to', str(store_dir))


if __name__ == '__main__':
    build()
