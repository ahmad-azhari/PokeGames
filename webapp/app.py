
from flask import Flask, render_template, jsonify, request, redirect, send_from_directory
import sqlite3
import json
import random
from pathlib import Path
import os
import pandas as pd
from dotenv import load_dotenv
from openai import OpenAI

app = Flask(__name__, template_folder='templates', static_folder='static')
DB_SQLITE = Path(__file__).resolve().parent.parent / 'embeddings' / 'chroma_db' / 'poke.db'
DB_IMAGES = Path(__file__).resolve().parent.parent / 'embeddings' / 'chroma_db' / 'images'

load_dotenv()
API_KEY = os.getenv("GOOGLE_API_KEY")
MODEL = os.getenv("LLM_MODEL", "gemini-2.0-flash")
openai = OpenAI(base_url="https://generativelanguage.googleapis.com/v1beta", api_key=API_KEY)

def _parse_types_field(v: str):
    if not isinstance(v, str) or v.strip() == "":
        return []
    v = v.strip()
    if v.startswith("[") and v.endswith("]"):
        try:
            arr = json.loads(v.replace("'", '"'))
            return [a.strip().upper() for a in arr if a]
        except Exception:
            v = v[1:-1]
    return [t.strip().upper() for t in v.split(",") if t.strip()]

def _build_context_from_csv(top_n: int = 1025):
    csv_path = Path(__file__).resolve().parent.parent / "scraping" / "pokemon.csv"
    if not csv_path.exists():
        return "ERROR: pokemon.csv not found on server."
    df = pd.read_csv(csv_path, dtype=str).fillna("")
    if "usage_pct" in df.columns:
        try:
            df["usage_pct"] = pd.to_numeric(df["usage_pct"], errors="coerce").fillna(0.0)
        except Exception:
            df["usage_pct"] = 0.0
    else:
        df["usage_pct"] = 0.0
    df["types_list"] = df.get("types", "").apply(_parse_types_field)
    if top_n:
        df = df.head(top_n)
    lines = []
    for _, r in df.iterrows():
        types = ", ".join(r["types_list"]) if r["types_list"] else "UNKNOWN"
        lines.append(f"{r.get('name','')} | types: {types} | usage_pct: {r.get('usage_pct', 0.0)}")
    extra = (
        "\n\nNotas: un equipo equilibrado busca cubrir debilidades y resistencias, incluir roles (sweeper, wall, pivot, support), "
        "evitar demasiados del mismo tipo principal y considerar checks/counters. Usa solo la info anterior para responder."
    )
    return "Pokémon (lista):\n" + "\n".join(lines) + extra

@app.route("/api/ask-model", methods=["POST"])
def api_ask_model():
    body = request.get_json(silent=True) or {}
    question = str(body.get("question", "")).strip()
    try:
        top_n = int(body.get("top_n", 1025))
    except Exception:
        top_n = 200

    if not question:
        return jsonify({"error": "Pregunta vacía"}), 400

    contexto = _build_context_from_csv(top_n=top_n)
    if contexto.startswith("ERROR:"):
        return jsonify({"error": contexto}), 500

    system_prompt = (
        "Eres un experto en Pokémon competitivo. Responde usando solo la información del contexto proporcionado. "
        "Si el usuario te pide un equipo equilibrado de Pokémon, devuelvele 6 pokemon intentando que cada uno sea de dierente tipo usando los dos tipos del pokemon si es que tiene más de uno, incluyendo el porcentaje de uso que tienen"
        "Si la respuesta requiere datos fuera del contexto, di claramente que no está en el contexto. Responde en español."
    )

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": f"Contexto:\n{contexto}\n\nPregunta: {question}"}
    ]

    try:
        resp = openai.chat.completions.create(model=MODEL, messages=messages)
        answer = resp.choices[0].message.content
    except Exception as e:
        return jsonify({"error": "Error al llamar al modelo", "details": str(e)}), 500

    return jsonify({"answer": answer})

@app.route('/showdown.html')
def showdown():
    return render_template('showdown.html')

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/quiz.html')
def quiz():
    return render_template('quiz.html')

@app.route('/api/sample-pokemon')
def sample_pokemon():
    if not DB_SQLITE.exists():
        return jsonify({'error': 'Database not found.'}), 500
    conn = sqlite3.connect(str(DB_SQLITE))
    cur = conn.cursor()
    r = cur.execute('SELECT id,pokedex_number,name,image_path,data FROM pokemons ORDER BY RANDOM() LIMIT 1').fetchone()
    conn.close()
    if not r:
        return jsonify({'error': 'No pokemons found.'}), 404
    pid, num, name, img, data = r
    try:
        parsed = json.loads(data)
    except Exception:
        parsed = {}
    image_file = Path(img).name if img else None
    types_field = parsed.get('types') or parsed.get('type') or ''
    ptypes = [t.strip().upper() for t in types_field.split(',') if t.strip()] if isinstance(types_field, str) else []
    return jsonify({'id': pid, 'pokedex_number': num, 'name': name, 'image_file': image_file, 'types': ptypes})

@app.route('/api/generate-questions')
def generate_questions():
    # Generate 10 questions: 5 "guess the type" and 5 "guess the generation"
    if not DB_SQLITE.exists():
        return jsonify({'error': 'Database not found.'}), 500
    conn = sqlite3.connect(str(DB_SQLITE))
    cur = conn.cursor()
    pokemons = cur.execute('SELECT id,pokedex_number,name,image_path,data FROM pokemons ORDER BY RANDOM() LIMIT 10').fetchall()
    conn.close()
    questions = []
    for i, row in enumerate(pokemons):
        pid, num, name, img, data = row
        try:
            parsed = json.loads(data)
        except Exception:
            parsed = {}
        image_file = Path(img).name if img else None
        types_field = parsed.get('types') or parsed.get('type') or ''
        ptypes = [t.strip().upper() for t in types_field.split(',') if t.strip()] if isinstance(types_field, str) else []
        gen = parsed.get('generation', 'Desconocida')
        # Alternate question types
        if i % 2 == 0:
            # Guess the generation
            correct = str(gen)
            all_gens = [str(g) for g in range(1, 9)]
            options = [correct] + random.sample([g for g in all_gens if g != correct], 3)
            random.shuffle(options)
            questions.append({
                'type': 'generation',
                'pokemon': {'name': name, 'image_file': image_file},
                'question': f"¿De qué generación es {name}?",
                'options': options,
                'answer': correct
            })
        else:
            # Super-effective logic for single and dual-type Pokémon
            all_types = ["NORMAL","FIRE","WATER","ELECTRIC","GRASS","ICE","FIGHTING","POISON","GROUND","FLYING","PSYCHIC","BUG","ROCK","GHOST","DRAGON","DARK","STEEL","FAIRY"]
            # Type effectiveness table: attacker -> defender -> multiplier
            effectiveness = {
                "NORMAL":    {"ROCK":0.5,"STEEL":0.5,"GHOST":0},
                "FIRE":      {"GRASS":2,"ICE":2,"BUG":2,"STEEL":2,"FIRE":0.5,"WATER":0.5,"ROCK":0.5,"DRAGON":0.5},
                "WATER":     {"FIRE":2,"GROUND":2,"ROCK":2,"WATER":0.5,"GRASS":0.5,"DRAGON":0.5},
                "ELECTRIC":  {"WATER":2,"FLYING":2,"ELECTRIC":0.5,"GRASS":0.5,"DRAGON":0.5,"GROUND":0},
                "GRASS":     {"WATER":2,"GROUND":2,"ROCK":2,"FIRE":0.5,"GRASS":0.5,"POISON":0.5,"FLYING":0.5,"BUG":0.5,"DRAGON":0.5,"STEEL":0.5},
                "ICE":       {"GRASS":2,"GROUND":2,"FLYING":2,"DRAGON":2,"FIRE":0.5,"WATER":0.5,"ICE":0.5,"STEEL":0.5},
                "FIGHTING":  {"NORMAL":2,"ICE":2,"ROCK":2,"DARK":2,"STEEL":2,"POISON":0.5,"FLYING":0.5,"PSYCHIC":0.5,"BUG":0.5,"FAIRY":0.5,"GHOST":0},
                "POISON":    {"GRASS":2,"FAIRY":2,"POISON":0.5,"GROUND":0.5,"ROCK":0.5,"GHOST":0.5,"STEEL":0},
                "GROUND":    {"FIRE":2,"ELECTRIC":2,"POISON":2,"ROCK":2,"STEEL":2,"GRASS":0.5,"BUG":0.5,"FLYING":0},
                "FLYING":    {"GRASS":2,"FIGHTING":2,"BUG":2,"ELECTRIC":0.5,"ROCK":0.5,"STEEL":0.5},
                "PSYCHIC":   {"FIGHTING":2,"POISON":2,"PSYCHIC":0.5,"STEEL":0.5,"DARK":0},
                "BUG":       {"GRASS":2,"PSYCHIC":2,"DARK":2,"FIRE":0.5,"FIGHTING":0.5,"POISON":0.5,"FLYING":0.5,"GHOST":0.5,"STEEL":0.5,"FAIRY":0.5},
                "ROCK":      {"FIRE":2,"ICE":2,"FLYING":2,"BUG":2,"FIGHTING":0.5,"GROUND":0.5,"STEEL":0.5},
                "GHOST":     {"PSYCHIC":2,"GHOST":2,"DARK":0.5,"NORMAL":0},
                "DRAGON":    {"DRAGON":2,"STEEL":0.5,"FAIRY":0},
                "DARK":      {"PSYCHIC":2,"GHOST":2,"FIGHTING":0.5,"DARK":0.5,"FAIRY":0.5},
                "STEEL":     {"ICE":2,"ROCK":2,"FAIRY":2,"FIRE":0.5,"WATER":0.5,"ELECTRIC":0.5,"STEEL":0.5},
                "FAIRY":     {"FIGHTING":2,"DRAGON":2,"DARK":2,"FIRE":0.5,"POISON":0.5,"STEEL":0.5},
            }
            # For each attack type, calculate total multiplier against the Pokémon
            super_effective = []
            for atk_type in all_types:
                multiplier = 1.0
                for def_type in ptypes:
                    m = effectiveness.get(atk_type, {}).get(def_type, 1.0)
                    multiplier *= m
                if multiplier >= 2.0:
                    super_effective.append(atk_type)
            # Only generate question if there is at least one super-effective type
            if super_effective:
                correct = random.choice(super_effective)
                # Get all types that are NOT super-effective
                not_effective = [t for t in all_types if t not in super_effective]
                # If not enough not-effective types, fill with random types
                if len(not_effective) < 3:
                    not_effective += [t for t in all_types if t != correct and t not in not_effective]
                options = [correct] + random.sample(not_effective, 3)
                random.shuffle(options)
                questions.append({
                    'type': 'type',
                    'pokemon': {'name': name, 'image_file': image_file, 'types': ptypes},
                    'question': f"¿Qué tipo es crítico contra {name}?",
                    'options': options,
                    'answer': correct
                })
    return jsonify({'questions': questions})

@app.route('/images/<path:filename>')
def images(filename):
    images_dir = Path(__file__).resolve().parent.parent / 'embeddings' / 'chroma_db' / 'images'
    return send_from_directory(images_dir, filename)

if __name__ == '__main__':
    app.run(debug=True, port=5000)
