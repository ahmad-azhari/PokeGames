"""Create a SQLite DB with `types`, `pokemons`, and `pokemon_types` and copy pokemon images.

This script reads CSVs from the `scraping/` folder:
- `scraping/types.csv`
- `scraping/pokemon.csv`

It creates/updates `embeddings/chroma_db/poke.db` and copies images from
`scraping/images/` to `embeddings/chroma_db/images/`, storing the relative path
in `pokemons.image_path`.

The table `pokemons` stores the original CSV row as JSON in the `data` column
so we can easily extend fields later.
"""
from __future__ import annotations

import csv
import json
import os
import shutil
import sqlite3
from pathlib import Path
from typing import Dict, Optional

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    # dotenv is optional for this script
    pass

ROOT = Path(__file__).resolve().parents[1]
SCRAPING_DIR = ROOT / "scraping"
IMAGES_SRC = SCRAPING_DIR / "images"
DB_DIR = ROOT / "embeddings" / "chroma_db"
DB_PATH = DB_DIR / "poke.db"
IMAGES_DEST = DB_DIR / "images"


def ensure_dirs() -> None:
    DB_DIR.mkdir(parents=True, exist_ok=True)
    IMAGES_DEST.mkdir(parents=True, exist_ok=True)


def sanitize_column(name: str) -> str:
    # basic sanitize for CSV headers -> sqlite columns
    return "_".join(name.strip().lower().split())


def find_image_for(pokedex_number: str, name: str) -> Optional[Path]:
    """Try a few heuristics to find an image file in scraping/images."""
    if not IMAGES_SRC.exists():
        return None

    candidates = []
    if pokedex_number:
        candidates.append(pokedex_number)
        candidates.append(f"{int(pokedex_number):03d}" if pokedex_number.isdigit() else pokedex_number)
    if name:
        cleaned = name.lower().replace(" ", "-").replace("'", "")
        candidates.append(cleaned)
        candidates.append(name.lower().replace(" ", "_"))

    for c in candidates:
        for f in IMAGES_SRC.iterdir():
            if not f.is_file():
                continue
            stem = f.stem.lower()
            if c and (c.lower() == stem or stem.startswith(c.lower() + "-") or c.lower() in stem):
                return f
    # last resort: try name fuzzy match by startswith
    for f in IMAGES_SRC.iterdir():
        if not f.is_file():
            continue
        if name and f.stem.lower().startswith(name.split()[0].lower()):
            return f
    return None


def create_tables(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS types (
            id INTEGER PRIMARY KEY,
            name TEXT UNIQUE NOT NULL,
            description TEXT
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS pokemons (
            id INTEGER PRIMARY KEY,
            pokedex_number INTEGER,
            name TEXT,
            image_path TEXT,
            usage_pct REAL,
            data TEXT,
            UNIQUE(pokedex_number, name)
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS pokemon_types (
            pokemon_id INTEGER NOT NULL,
            type_id INTEGER NOT NULL,
            PRIMARY KEY (pokemon_id, type_id),
            FOREIGN KEY(pokemon_id) REFERENCES pokemons(id),
            FOREIGN KEY(type_id) REFERENCES types(id)
        )
        """
    )
    conn.commit()

def ensure_usage_column(conn: sqlite3.Connection) -> None:
    """Ensure pokemons.usage_pct exists on older DBs."""
    cur = conn.cursor()
    cols = [r[1] for r in cur.execute("PRAGMA table_info(pokemons)").fetchall()]
    if "usage_pct" not in cols:
        cur.execute("ALTER TABLE pokemons ADD COLUMN usage_pct REAL DEFAULT 0.0")
        conn.commit()


def load_types(conn: sqlite3.Connection, types_csv: Path) -> Dict[str, int]:
    """Load types.csv and return a mapping name -> id"""
    cur = conn.cursor()
    mapping: Dict[str, int] = {}
    if not types_csv.exists():
        print(f"Warning: {types_csv} not found. Skipping types load.")
        return mapping

    with types_csv.open(newline='', encoding='utf-8') as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            name = row.get('name') or row.get('type') or row.get('Name')
            if not name:
                continue
            desc = row.get('description') or row.get('desc') or ''
            cur.execute("INSERT OR IGNORE INTO types(name, description) VALUES (?,?)", (name.strip(), desc.strip()))
    conn.commit()

    for r in cur.execute("SELECT id,name FROM types").fetchall():
        mapping[r[1]] = r[0]
    return mapping


def upsert_pokemon(conn: sqlite3.Connection, pokedex_number: Optional[int], name: str, data_json: str, image_rel_path: Optional[str], usage_pct: Optional[float]) -> int:
    cur = conn.cursor()
    # Try to match by pokedex_number first
    if pokedex_number is not None:
        cur.execute("SELECT id FROM pokemons WHERE pokedex_number = ?", (pokedex_number,))
        r = cur.fetchone()
        if r:
            cur.execute(
                "UPDATE pokemons SET name=?, data=?, image_path=?, usage_pct=? WHERE id=?",
                (name, data_json, image_rel_path, usage_pct, r[0])
            )
            conn.commit()
            return r[0]

    # fallback: match by name
    cur.execute("SELECT id FROM pokemons WHERE name = ?", (name,))
    r = cur.fetchone()
    if r:
        cur.execute(
            "UPDATE pokemons SET pokedex_number=?, data=?, image_path=?, usage_pct=? WHERE id=?",
            (pokedex_number, data_json, image_rel_path, usage_pct, r[0])
        )
        conn.commit()
        return r[0]

    cur.execute("INSERT INTO pokemons(pokedex_number, name, data, image_path, usage_pct) VALUES (?,?,?,?,?)", (pokedex_number, name, data_json, image_rel_path, usage_pct))
    conn.commit()
    return cur.lastrowid


def link_pokemon_types(conn: sqlite3.Connection, pokemon_id: int, types_list: list[str], type_name_to_id: Dict[str, int]) -> None:
    cur = conn.cursor()
    for t in types_list:
        tclean = t.strip()
        if not tclean:
            continue
        type_id = type_name_to_id.get(tclean)
        if type_id is None:
            # insert on the fly
            cur.execute("INSERT OR IGNORE INTO types(name) VALUES (?)", (tclean,))
            conn.commit()
            cur.execute("SELECT id FROM types WHERE name=?", (tclean,))
            row = cur.fetchone()
            type_id = row[0]
            type_name_to_id[tclean] = type_id
        cur.execute("INSERT OR IGNORE INTO pokemon_types(pokemon_id, type_id) VALUES (?,?)", (pokemon_id, type_id))
    conn.commit()


def process():
    ensure_dirs()
    conn = sqlite3.connect(str(DB_PATH))
    create_tables(conn)
    ensure_usage_column(conn)

    type_map = load_types(conn, SCRAPING_DIR / 'types.csv')

    pokemon_csv = SCRAPING_DIR / 'pokemon.csv'
    if not pokemon_csv.exists():
        print(f"Error: {pokemon_csv} not found. Nothing to do.")
        return

    with pokemon_csv.open(newline='', encoding='utf-8') as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            # attempt to normalize fields
            number = None
            for key in ('pokedex_number', 'number', 'dex', 'id'):
                if key in row and row[key].strip():
                    try:
                        number = int(row[key].strip())
                    except Exception:
                        number = None
                    break

            name = row.get('name') or row.get('Name') or 'unknown'

            # detect types field (comma-separated)
            types_field = row.get('types') or row.get('type') or row.get('Type') or ''
            types_list = [t.strip() for t in types_field.split(',') if t.strip()]

            # find image file
            img_src = find_image_for(str(number) if number is not None else '', name)
            img_rel = None
            if img_src:
                # copy to images dest preserving extension
                dest_name = f"{(str(number) if number is not None else name).replace(' ','_')}{img_src.suffix}"
                dest = IMAGES_DEST / dest_name
                try:
                    shutil.copyfile(img_src, dest)
                    img_rel = str(Path('embeddings') / 'chroma_db' / 'images' / dest_name)
                except Exception as e:
                    print(f"Warning copying image {img_src} -> {dest}: {e}")

            # parse usage_pct safely
            usage_pct: Optional[float] = None
            if 'usage_pct' in row and row['usage_pct'] is not None and str(row['usage_pct']).strip() != '':
                try:
                    usage_pct = float(str(row['usage_pct']).strip())
                except Exception:
                    usage_pct = None

            data_json = json.dumps(row, ensure_ascii=False)
            pid = upsert_pokemon(conn, number, name, data_json, img_rel, usage_pct)
            if types_list:
                link_pokemon_types(conn, pid, types_list, type_map)

    # report counts
    cur = conn.cursor()
    tcount = cur.execute("SELECT COUNT(*) FROM types").fetchone()[0]
    pcount = cur.execute("SELECT COUNT(*) FROM pokemons").fetchone()[0]
    relcount = cur.execute("SELECT COUNT(*) FROM pokemon_types").fetchone()[0]
    print(f"Completed. types={tcount}, pokemons={pcount}, relations={relcount}")
    conn.close()


if __name__ == '__main__':
    process()