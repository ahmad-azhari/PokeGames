import threading
from flask import Flask, render_template, jsonify, send_from_directory, request
import sqlite3
import json
import random
from pathlib import Path
import os
import pandas as pd
from dotenv import load_dotenv
import requests
from openai import OpenAI
import gradio as gr
import re

app = Flask(__name__, template_folder='templates', static_folder='static')
DB_SQLITE = Path(__file__).resolve().parent.parent / 'embeddings' / 'chroma_db' / 'poke.db'
DB_IMAGES = Path(__file__).resolve().parent.parent / 'embeddings' / 'chroma_db' / 'images'

load_dotenv()
OPENAI_API_KEY = os.getenv("GOOGLE_API_KEY")
MODEL = os.getenv("LLM_MODEL", "gemini-2.0-flash")
openai = OpenAI(base_url="https://generativelanguage.googleapis.com/v1beta", api_key=OPENAI_API_KEY)

ROOT = Path(__file__).resolve().parents[1]
POKEMON_CSV = ROOT / "scraping" / "pokemon.csv"

# Prompts del sistema
SYSTEM_PROMPT_BASE = (
    "Eres un experto en Pokémon competitivo. Responde usando solo la información del contexto proporcionado. "
    "Si el usuario te pide un equipo equilibrado de Pokémon, devuélvele 6 pokemon intentando que cada uno sea de diferente tipo teniendo en cuenta los dos tipos del pokemon si es que tiene más de uno, normalmente incluirás el porcentaje de uso que tienen los pokemon. "
    "Si la respuesta requiere datos fuera del contexto, di claramente que no está en el contexto. Responde en español."
)

SYSTEM_PROMPT_TOOL = SYSTEM_PROMPT_BASE + (
    " Si necesitas ejecutar una herramienta para obtener datos (por ejemplo, buscar cobertura de debilidades), responde exactamente con una o varias líneas en el formato:\n"
    "TOOL_CALL: Cobertura|<nombre_del_pokemon>\n"
    "y NADA más. Si no necesitas la herramienta, responde directamente en español con la respuesta final."
)

def normalize_for_api(name: str) -> str:
    s = (name or "").lower().strip()
    s = s.replace(" ", "-").replace(".", "").replace("'", "").replace("(", "").replace(")", "")
    return s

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

# -------------------- TOOLS -------------------- #

def recomendador_cobertura(pokemon_name: str, type_chart_csv: str):
    df = pd.read_csv(POKEMON_CSV)
    chart = pd.read_csv(type_chart_csv)

    # Detectar nombres de columnas
    col_attacker = next((c for c in chart.columns if c.lower() in ["attacker", "attacking_type"]), None)
    col_defender = next((c for c in chart.columns if c.lower() in ["defender", "defending_type"]), None)
    col_multiplier = next((c for c in chart.columns if c.lower() in ["multiplier", "effectiveness"]), None)

    if not all([col_attacker, col_defender, col_multiplier]):
        return "❌ No se reconocen las columnas del archivo de tipos."

    # Mapeo de abreviaciones → nombres completos
    type_map = {
        "NOR": "NORMAL", "FIR": "FIRE", "WAT": "WATER", "ELE": "ELECTRIC", "GRA": "GRASS",
        "ICE": "ICE", "FIG": "FIGHTING", "POI": "POISON", "GRO": "GROUND", "FLY": "FLYING",
        "PSY": "PSYCHIC", "BUG": "BUG", "ROC": "ROCK", "GHO": "GHOST", "DRA": "DRAGON",
        "DAR": "DARK", "STE": "STEEL", "FAI": "FAIRY"
    }

    # Normalizar tipos del CSV
    chart[col_attacker] = chart[col_attacker].apply(lambda x: type_map.get(str(x).upper(), str(x).upper()))
    chart[col_defender] = chart[col_defender].apply(lambda x: type_map.get(str(x).upper(), str(x).upper()))

    poke = df[df["name"].str.lower() == pokemon_name.lower()]
    if poke.empty:
        return f"No se encontró {pokemon_name}."

    poke_types = poke.iloc[0]["types"].replace(" ", "").upper().split(",")

    # Encontrar tipos que le hacen x2 de daño
    weaknesses = chart[
        (chart[col_defender].isin(poke_types)) & (chart[col_multiplier] >= 2)
    ][col_attacker].unique()

    if len(weaknesses) == 0:
        return f"{pokemon_name} no tiene debilidades claras en el gráfico de tipos."

    # Buscar Pokémon que sean fuertes contra esas debilidades
    counter_pokes = df[
        df["types"].apply(lambda t: any(w in t.upper() for w in weaknesses))
    ]
    top = (
        counter_pokes.sort_values("usage_pct", ascending=False)
        .head(5)["name"]
        .tolist()
    )

    return f"💪 Para cubrir las debilidades de {pokemon_name} ({', '.join(poke_types)}), considera: {', '.join(top)}"


# -------------------- FUNCIONES SHOWDOWN -------------------- #

def _build_context_from_csv(top_n=None):
    if not POKEMON_CSV.exists():
        return "ERROR: pokemon.csv not found."
    df = pd.read_csv(POKEMON_CSV, dtype=str).fillna("")
    if "usage_pct" in df.columns:
        df["usage_pct"] = pd.to_numeric(df["usage_pct"], errors="coerce").fillna(0.0)
    else:
        df["usage_pct"] = 0.0
    df["types_list"] = df.get("types", "").apply(_parse_types_field)

    if top_n is not None:
        try:
            if int(top_n) > 0:
                df = df.head(int(top_n))
        except Exception:
            pass

    lines = []
    for _, r in df.iterrows():
        types = ", ".join(r["types_list"]) if r["types_list"] else "UNKNOWN"
        lines.append(f"{r.get('name','')} | types: {types} | usage_pct: {r.get('usage_pct',0.0)}")
    extra = ("\n\nNotas: un equipo equilibrado busca cubrir debilidades y resistencias, roles y cobertura. "
             "Usa solo la información incluida en el contexto para responder.")
    return "Pokémon (lista):\n" + "\n".join(lines) + extra

def ask_llm_with_context(question: str, context: str) -> str:
    system_prompt = SYSTEM_PROMPT_BASE
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": f"Contexto:\n{context}\n\nPregunta: {question}"}
    ]
    try:
        resp = openai.chat.completions.create(model=MODEL, messages=messages)
        return resp.choices[0].message.content
    except Exception as e:
        return f"LLM error: {e}"
    
# -------------------- FUNCIONES QUIZ -------------------- #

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

# -------------------- GRADIO -------------------- #
def start_gradio():
    theme = gr.themes.Soft()

    def ask_model(q):

        if not q:
            return "❌ Escribe una pregunta primero."

        context = _build_context_from_csv()

        system_prompt = SYSTEM_PROMPT_TOOL

        user_message = f"Contexto:\n{context}\n\nPregunta: {q}"

        try:
            # Definir la descripción de la herramienta para que el modelo pueda invocarla de forma nativa (como en el ejemplo del notebook).
            cobertura_function = {
                "name": "recomendador_cobertura",
                "description": "Recomienda Pokémon para cubrir las debilidades de un Pokémon dado. Recibe 'pokemon_name' como string.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "pokemon_name": {"type": "string", "description": "Nombre del Pokémon (ej: Pikachu)"}
                    },
                    "required": ["pokemon_name"],
                    "additionalProperties": False
                }
            }
            tools = [{"type": "function", "function": cobertura_function}]

            # Primera llamada: preguntar al modelo y permitir que solicite herramientas si lo desea
            try:
                resp = openai.chat.completions.create(model=MODEL, messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message}
                ], tools=tools)
            except TypeError:
                # Si el cliente no soporta el parámetro 'tools', usar la llamada simple como respaldo
                resp = openai.chat.completions.create(model=MODEL, messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message}
                ])

            first_message = resp.choices[0].message
            first_text = getattr(first_message, 'content', None) or (first_message.get('content') if isinstance(first_message, dict) else '')

            # Recoger descriptores de llamadas a herramientas devueltos por el modelo (estilo nuevo) si existen
            tool_calls = []
            try:
                tc = first_message.tool_calls
                if tc:
                    tool_calls = tc
            except Exception:
                # Try dict-style
                try:
                    tc = first_message.get('tool_calls', []) if isinstance(first_message, dict) else []
                    tool_calls = tc or []
                except Exception:
                    tool_calls = []

            executed_tools = []

            # Maneja cada llamada a la tool
            if tool_calls:
                for call in tool_calls:
                    # call.function.arguments puede ser un string JSON o un dict según el cliente
                    try:
                        fn = call.function
                        args_raw = fn.arguments if hasattr(fn, 'arguments') else (fn.get('arguments') if isinstance(fn, dict) else None)
                    except Exception:
                        # Reintento a toda costa
                        args_raw = None

                    args = {}
                    if args_raw:
                        try:
                            args = json.loads(args_raw) if isinstance(args_raw, str) else args_raw
                        except Exception:
                            args = {}

                    fn_name = call.function.name if hasattr(call.function, 'name') else (call.function.get('name') if isinstance(call.function, dict) else None)
                    if not fn_name:
                        continue

                    if fn_name.lower() == 'recomendador_cobertura' or fn_name.lower() == 'cobertura':
                        pname = args.get('pokemon_name') or args.get('pokemon') or args.get('pokemon_name')
                        if pname:
                            tool_out = recomendador_cobertura(pname, ROOT / 'scraping' / 'types.csv')
                        else:
                            tool_out = 'Argumento pokemon_name no proporcionado.'
                    else:
                        tool_out = f"Tool {fn_name} not implemented."

                    tool_out = ' '.join(str(tool_out).split())
                    MAX_TOOL_CHARS = 3000
                    if len(tool_out) > MAX_TOOL_CHARS:
                        tool_out = tool_out[:MAX_TOOL_CHARS] + '... (truncado)'

                    executed_tools.append({"name": fn_name, "arg": pname if 'pname' in locals() else None, "result": tool_out})

            # Mecanismo alternativo: si el modelo devolvió texto plano como 'TOOL_CALL: Cobertura|Pikachu' en una o varias líneas
            if not tool_calls and first_text:
                lines = [l.strip() for l in first_text.splitlines() if l.strip()]
                tc_lines = []
                for ln in lines:
                    m = re.match(r"^TOOL_CALL:\s*(\w+)\|(.+)$", ln, flags=re.IGNORECASE)
                    if m:
                        tc_lines.append((m.group(1), m.group(2).strip()))

                if tc_lines:
                    for tool_name, tool_arg in tc_lines:
                        if tool_name.lower() == 'cobertura' or tool_name.lower() == 'recomendador_cobertura':
                            tool_out = recomendador_cobertura(tool_arg, ROOT / 'scraping' / 'types.csv')
                        else:
                            tool_out = f"Tool {tool_name} is not implemented."

                        tool_out = ' '.join(str(tool_out).split())
                        MAX_TOOL_CHARS = 3000
                        if len(tool_out) > MAX_TOOL_CHARS:
                            tool_out = tool_out[:MAX_TOOL_CHARS] + '... (truncado)'

                        executed_tools.append({"name": tool_name, "arg": tool_arg, "result": tool_out})

            # Si se ejecutaron herramientas, construir mensajes de seguimiento incluyendo sus salidas y pedir al modelo que continúe
            if executed_tools:
                # El contenido asistente debe ser el texto original devuelto por el primer paso (si existe)
                assistant_content = first_text or ''
                follow_messages = [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message},
                ]

                if assistant_content:
                    follow_messages.append({"role": "assistant", "content": assistant_content})

                # Añadir un mensaje de sistema por cada herramienta ejecutada con su resultado
                for t in executed_tools:
                    follow_messages.append({
                        "role": "system",
                        "content": f"Se ha ejecutado la herramienta {t['name']} con argumento '{t.get('arg')}'. Resultado:\n{t['result']}"
                    })

                follow_messages.append({"role": "user", "content": "Usa la salida de las herramientas anteriores junto con el contexto para responder la pregunta originalmente formulada."})

                resp2 = openai.chat.completions.create(model=MODEL, messages=follow_messages)
                return resp2.choices[0].message.content

            # Si no se solicitaron ni ejecutaron herramientas, devolver la respuesta del modelo directamente
            return first_text
        except Exception as e:
            return f"LLM error: {e}"

    def cobertura_interface(pokemon_name):
        return recomendador_cobertura(pokemon_name, ROOT / 'scraping' / 'types.csv')

    with gr.Blocks(title="PokeDown", theme=theme) as demo:
        gr.Markdown("## 🧠 Chat + Recomendador de Cobertura Pokémon")

        with gr.Tab("🤖 Chat con LLM"):
            question = gr.Textbox(label="Pregunta al modelo", lines=2, placeholder="Ej: Crea un equipo equilibrado de tipo fuego")
            output = gr.Textbox(label="Respuesta", lines=10)
            ask_btn = gr.Button("Preguntar")
            ask_btn.click(ask_model, inputs=question, outputs=output)

        with gr.Tab("🛡️ Cobertura de debilidades"):
            poke_input = gr.Textbox(label="Nombre del Pokémon", placeholder="Ej: Charizard", lines=2)
            coverage_output = gr.Textbox(label="Pokémon recomendados", lines=5)
            cover_btn = gr.Button("Recomendar cobertura")
            cover_btn.click(cobertura_interface, inputs=poke_input, outputs=coverage_output)

    demo.launch(server_name="127.0.0.1", server_port=None, prevent_thread_lock=True)

    


# -------------------- RUTAS FLASK -------------------- #
@app.route('/showdown.html')
def showdown():
    # pasamos el puerto de gradio para el iframe
    gradio_port = 7861
    return render_template('showdown.html', gradio_port=gradio_port)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/quiz.html')
def quiz():
    return render_template('quiz.html')

@app.route('/images/<path:filename>')
def images(filename):
    images_dir = Path(__file__).resolve().parent.parent / 'embeddings' / 'chroma_db' / 'images'
    return send_from_directory(images_dir, filename)

# -------------------- LANZAMIENTO -------------------- #
if __name__ == '__main__':
    # Lanzar Gradio en otro hilo
    threading.Thread(target=start_gradio, daemon=True).start()

    # Ejecutar Flask normalmente
    app.run(debug=True, port=5000)
