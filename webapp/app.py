
from flask import Flask, render_template, jsonify, request, redirect, send_from_directory
import sqlite3
import json
import random
from pathlib import Path

app = Flask(__name__, template_folder='templates', static_folder='static')
DB_SQLITE = Path(__file__).resolve().parent.parent / 'embeddings' / 'chroma_db' / 'poke.db'
DB_IMAGES = Path(__file__).resolve().parent.parent / 'embeddings' / 'chroma_db' / 'images'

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
