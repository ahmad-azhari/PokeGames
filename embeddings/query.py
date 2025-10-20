"""Run retrieval over the Chroma vector DB and optionally synthesize answers with OpenAI Chat.

Usage:
    python embeddings/query.py "Tell me about Pikachu"

This script expects the vector DB to be persisted in `embeddings/chroma_db/vector_db`.
It will load `OPENAI_API_KEY` from the environment if present and use the OpenAI Chat API
to synthesize an answer from the retrieved documents. If no key is present it will print
the top-k retrieved documents.
"""
from __future__ import annotations

import os
import sys
from typing import List

try:
    import chromadb
    from chromadb.config import Settings
except Exception:
    chromadb = None

try:
    import openai
except Exception:
    openai = None

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VECTORDIR = ROOT / 'embeddings' / 'chroma_db' / 'vector_db'
SQLITE_DB = ROOT / 'embeddings' / 'chroma_db' / 'poke.db'
LOCAL_VECTOR_STORE = ROOT / 'embeddings' / 'chroma_db' / 'vector_db' / 'vector_store'


def get_chroma_client(persist_directory: Path):
    if chromadb is None:
        raise RuntimeError('chromadb is not installed in the environment')
    # Use local persistence
    settings = Settings(chroma_db_impl="duckdb+parquet", persist_directory=str(persist_directory))
    client = chromadb.Client(settings=settings)
    return client


def retrieve(query: str, k: int = 4) -> List[str]:
    # Prefer local vector_store if present (no-cost flow)
    if LOCAL_VECTOR_STORE.exists() and any(LOCAL_VECTOR_STORE.iterdir()):
        try:
            return retrieve_with_local_store(query, k=k)
        except Exception:
            # fall through to other retrieval methods
            pass

    # If a vector DB exists, use it. Otherwise fallback to a simple sqlite keyword search.
    if VECTORDIR.exists() and any(VECTORDIR.iterdir()):
        client = get_chroma_client(VECTORDIR)
        coll_name = 'poke_collection'
        try:
            collection = client.get_collection(name=coll_name)
        except Exception:
            names = [c.name for c in client.list_collections()]
            if coll_name not in names:
                raise RuntimeError(f'Collection {coll_name} not found. Available: {names}')
            collection = client.get_collection(name=coll_name)

        results = collection.query(query_texts=[query], n_results=k)
        docs = []
        for doc_row in results.get('documents', []) or results.get('ids', []):
            if isinstance(doc_row, list):
                for d in doc_row:
                    docs.append(d)
            else:
                docs.append(str(doc_row))
        # dedupe & return
        seen = set()
        out = []
        for d in docs:
            if d and d not in seen:
                out.append(d)
                seen.add(d)
        return out

    # SQLite fallback: simple keyword search across pokemons and types
    if not SQLITE_DB.exists():
        raise RuntimeError(f'No vector DB and no sqlite DB found at {SQLITE_DB}. Run create_index first.')
    import sqlite3
    conn = sqlite3.connect(str(SQLITE_DB))
    cur = conn.cursor()
    q = query.strip()
    terms = [t.lower() for t in q.split() if t.strip()]
    docs = []
    # First, try to match by pokemon name
    cur.execute("SELECT pokedex_number,name,image_path,data FROM pokemons WHERE lower(name) LIKE ? LIMIT ?", (f"%{q.lower()}%", k))
    for r in cur.fetchall():
        num, name, img, data = r
        docs.append(f"{name} (#{num})\nImage: {img or 'N/A'}\nData: {str(data)[:500]}")
    if len(docs) >= k:
        conn.close()
        return docs[:k]

    # Next, search types
    for term in terms:
        cur.execute(
            "SELECT p.pokedex_number,p.name,p.image_path,p.data FROM pokemons p JOIN pokemon_types pt ON p.id=pt.pokemon_id JOIN types t ON t.id=pt.type_id WHERE lower(t.name) LIKE ? LIMIT ?",
            (f"%{term}%", k),
        )
        for r in cur.fetchall():
            num, name, img, data = r
            entry = f"{name} (#{num})\nType match: {term}\nImage: {img or 'N/A'}\nData: {str(data)[:500]}"
            if entry not in docs:
                docs.append(entry)
        if len(docs) >= k:
            conn.close()
            return docs[:k]

    # Lastly, brute-force search JSON data text
    for term in terms:
        cur.execute("SELECT pokedex_number,name,image_path,data FROM pokemons WHERE lower(data) LIKE ? LIMIT ?", (f"%{term}%", k))
        for r in cur.fetchall():
            num, name, img, data = r
            entry = f"{name} (#{num})\nMatched in data: {term}\nImage: {img or 'N/A'}\nData: {str(data)[:500]}"
            if entry not in docs:
                docs.append(entry)
        if len(docs) >= k:
            conn.close()
            return docs[:k]

    conn.close()
    return docs[:k]


def synthesize_with_openai(query: str, docs: List[str]) -> str:
    if openai is None or not os.environ.get('OPENAI_API_KEY'):
        # no synth available
        return '\n\n'.join(docs)

    # Build a simple system + user prompt that includes retrieved docs
    system = "You are a helpful assistant that answers questions using the provided extracted documents. If the answer is not present, say 'I don't know.'"
    prompt = f"Use the following documents to answer the question.\n\nQuestion: {query}\n\nDocuments:\n"
    for i, d in enumerate(docs, start=1):
        prompt += f"[{i}] {d}\n\n"
    prompt += "\nAnswer concisely."

    # Use ChatCompletion if available, otherwise fallback to Completion
    try:
        # Newer openai clients use openai.ChatCompletion or client.chat
        if hasattr(openai, 'ChatCompletion'):
            resp = openai.ChatCompletion.create(model='gpt-3.5-turbo', messages=[{'role':'system','content':system},{'role':'user','content':prompt}], temperature=0.0)
            return resp['choices'][0]['message']['content'].strip()
        else:
            # Fallback older style
            resp = openai.Completion.create(model='text-davinci-003', prompt=prompt, max_tokens=300, temperature=0.0)
            return resp['choices'][0]['text'].strip()
    except Exception as e:
        return f"[OpenAI error: {e}]\n\n" + '\n\n'.join(docs)


def _load_local_vector_store(store_dir: Path):
    import numpy as np, json
    ids = np.load(store_dir / 'ids.npy')
    emb = np.load(store_dir / 'embeddings.npy')
    docs = []
    with open(store_dir / 'docs.jsonl', 'r', encoding='utf-8') as fh:
        for line in fh:
            docs.append(json.loads(line)['doc'])
    return ids.tolist(), emb, docs


def _embed_query_local(query: str):
    # try OpenAI embeddings first, then local sentence-transformers
    try:
        if openai is not None and os.environ.get('OPENAI_API_KEY'):
            # try new client
            if hasattr(openai, 'OpenAI'):
                client = openai.OpenAI(api_key=os.environ.get('OPENAI_API_KEY'))
                resp = client.embeddings.create(model='text-embedding-3-small', input=[query])
                return resp.data[0].embedding
            resp = openai.Embedding.create(model='text-embedding-3-small', input=[query])
            return resp['data'][0]['embedding']
    except Exception:
        pass
    # fallback local
    try:
        from sentence_transformers import SentenceTransformer
        m = SentenceTransformer('all-MiniLM-L6-v2')
        v = m.encode([query])[0]
        return v.tolist()
    except Exception:
        raise RuntimeError('No embedding method available for query')


def retrieve_with_local_store(query: str, k: int = 4) -> List[str]:
    if not LOCAL_VECTOR_STORE.exists():
        return []
    import numpy as np
    ids, emb_matrix, docs = _load_local_vector_store(LOCAL_VECTOR_STORE)
    qv = _embed_query_local(query)
    # cosine similarity
    qv = np.array(qv, dtype=np.float32)
    M = emb_matrix.astype(np.float32)
    # normalize
    qn = qv / (np.linalg.norm(qv) + 1e-8)
    Mn = M / (np.linalg.norm(M, axis=1, keepdims=True) + 1e-8)
    sims = Mn.dot(qn)
    idx = np.argsort(-sims)[:k]
    out = [docs[i] for i in idx]
    return out


def main():
    if len(sys.argv) < 2:
        print('Usage: python embeddings/query.py "your question"')
        return
    q = sys.argv[1]
    docs = retrieve(q, k=4)
    if not docs:
        print('No documents retrieved.')
        return
    if os.environ.get('OPENAI_API_KEY') and openai is not None:
        ans = synthesize_with_openai(q, docs)
        print('--- Answer ---')
        print(ans)
        print('\n--- Retrieved docs ---')
        for d in docs:
            print('-', d[:400].replace('\n',' '))
    else:
        print('No OpenAI key found or openai package missing. Showing retrieved documents:')
        for d in docs:
            print('-', d[:800].replace('\n',' '))


if __name__ == '__main__':
    main()
