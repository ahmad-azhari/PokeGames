from http import client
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
from tools import recomendador_cobertura, analisis_uso

app = Flask(__name__, template_folder='templates', static_folder='static')
DB_SQLITE = Path(__file__).resolve().parent.parent / 'embeddings' / 'chroma_db' / 'poke.db'
DB_IMAGES = Path(__file__).resolve().parent.parent / 'embeddings' / 'chroma_db' / 'images'

load_dotenv()

OPENAI_API_KEY = os.getenv("GOOGLE_API_KEY")
MODEL = os.getenv("LLM_MODEL", "gemini-2.0-flash")

openai = OpenAI(
    base_url="https://generativelanguage.googleapis.com/v1beta",
    api_key=OPENAI_API_KEY
)

app = Flask(__name__)

# ROOT must point to the repository root (un nivel arriba de /webapp)
ROOT = Path(__file__).resolve().parents[1]
POKEMON_CSV = ROOT / "scraping" / "pokemon.csv"
TYPE_CHART_CSV = ROOT / "scraping" / "type_chart.csv"


# Prompts del sistema
SYSTEM_PROMPT_BASE = (
    "Eres un experto en Pokémon competitivo. Responde usando solo la información del contexto proporcionado. "
    "Si el usuario te pide un equipo equilibrado de Pokémon, devuélvele 6 pokemon intentando que cada uno sea de diferente tipo teniendo en cuenta los dos tipos del pokemon si es que tiene más de uno, normalmente incluirás el porcentaje de uso que tienen los pokemon. "
    "Si el usuario solicita explícitamente un equipo compuesto únicamente por un mismo tipo, atiende esa petición y genera el equipo solicitado."
    "Si la respuesta requiere datos fuera del contexto, di claramente que no está en el contexto. Responde en español."
)

SYSTEM_PROMPT_TOOL = SYSTEM_PROMPT_BASE + (
    " Si necesitas ejecutar una herramienta para obtener datos, responde exactamente con una o varias líneas en el formato:\n"
    "TOOL_CALL: Cobertura|<nombre_del_pokemon>\n"
    "o\n"
    "TOOL_CALL: Analisis|<nombre_del_pokemon>\n"
    "y NADA más. No solicites archivos externos (por ejemplo pokemon.csv): el contexto necesario ya se incluye en la conversación. \n"
    "Si necesitas datos adicionales, ejecuta las herramientas disponibles mediante 'TOOL_CALL' o llamadas de función; no pidas que se suban ficheros.\n"
    "Si no necesitas la herramienta, responde directamente en español con la respuesta final.\n\n"
    "Herramientas disponibles:\n"
    "- recomendador_cobertura(pokemon_name): devuelve una lista de Pokémon que cubren las debilidades del pokemon indicado. "
    "Formato de llamada textual: TOOL_CALL: Cobertura|<nombre>\n"
    "- analisis_uso(pokemon_name): devuelve análisis de uso (uso %, percentil y pokémon con uso cercano que comparte tipo). "
    "Formato textual: TOOL_CALL: Analisis|<nombre>\n"
)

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

# --- TOOLS ---

functions = [
    {
        "name": "recomendador_cobertura",
        "description": "Recomienda Pokémon que cubran las debilidades de otro según su tipo y datos de uso.",
        "parameters": {
            "type": "object",
            "properties": {
                "pokemon_name": {"type": "string"},
                "type_chart_csv": {"type": "string"},
            },
            "required": ["pokemon_name", "type_chart_csv"],
        },
    },
    {
        "name": "analisis_uso",
        "description": "Analiza el porcentaje de uso de un Pokémon y su similitud con otros del mismo tipo.",
        "parameters": {
            "type": "object",
            "properties": {
                "pokemon_name": {"type": "string"},
            },
            "required": ["pokemon_name"],
        },
    },
]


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

    # Se inyectan todas las filas del CSV (sin truncado). Si el CSV es muy grande,
    # controlar token-length desde fuera o modificar esta función manualmente.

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

    # Tool dispatcher (ahora maneja varias tools)
def ejecutar_tool(nombre_tool, argumento):
    nombre = (nombre_tool or "").lower()
     # Recomendador de coberturas
    if nombre in ("recomendador_cobertura", "cobertura", "coberturas"):
        if not argumento:
            return "❌ Debes indicar un Pokémon."
        return recomendador_cobertura(argumento, str(ROOT / "scraping" / "types.csv"))
    # Análisis de uso 
    if nombre in ("analisis_uso", "analisis", "análisis", "reemplazo", "alternativa", "opcion", "opción", "sustituto", "sustituir"):
        if not argumento:
            return "❌ Debes indicar un Pokémon."
        return analisis_uso(argumento)


def generar_respuesta(prompt: str):

    try:
        # Construir contexto con el CSV de Pokémon para inyectarlo en el prompt
        context = _build_context_from_csv()
        user_with_context = f"Contexto:\n{context}\n\nPregunta: {prompt}"

        # Preparar metadata de tools
        tools_payload = [{"type": "function", "function": f} for f in functions]
        try:
            response = openai.chat.completions.create(
                model=MODEL,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT_TOOL},
                    {"role": "user", "content": user_with_context}
                ],
                tools=tools_payload,
                temperature=0.7,
            )
        except TypeError:
            # Cliente no soporta 'tools' param: llamar sin metadata
            response = openai.chat.completions.create(
                model=MODEL,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT_TOOL},
                    {"role": "user", "content": user_with_context}
                ],
                temperature=0.7,
            )

        # Extraer mensaje
        message = response.choices[0].message
        content = getattr(message, "content", "") or ""

        # Si el modelo invoca una función (tool call) en el formato estructurado
        if hasattr(message, "tool_calls") and message.tool_calls:
            results = []
            for tool_call in message.tool_calls:
                fn_name = getattr(tool_call.function, 'name', None)
                args_raw = getattr(tool_call.function, 'arguments', None)
                # intentar parsear args JSON
                args = {}
                if args_raw:
                    try:
                        args = json.loads(args_raw) if isinstance(args_raw, str) else args_raw
                    except Exception:
                        args = {}
                arg = args.get('pokemon_name') or args.get('name') or ''
                results.append(ejecutar_tool(fn_name, arg))
            # devolver concatenado de resultados
            return "\n\n".join(str(r) for r in results)

        # Fallback textual: buscar líneas tipo 'TOOL_CALL: Cobertura|Name' o 'TOOL_CALL: Analisis|Name'
        cov_matches = re.findall(r"TOOL_CALL:\s*Cobertura\|(.+)", content, flags=re.IGNORECASE)
        anal_matches = re.findall(r"TOOL_CALL:\s*(?:Analisis|An[aí]lisis)\|(.+)", content, flags=re.IGNORECASE)
        if cov_matches or anal_matches:
            executed = []
            for raw in cov_matches:
                name = raw.strip().splitlines()[0].strip()
                if name:
                    executed.append(("recomendador_cobertura", name, ejecutar_tool("recomendador_cobertura", name)))
            for raw in anal_matches:
                name = raw.strip().splitlines()[0].strip()
                if name:
                    executed.append(("analisis_uso", name, ejecutar_tool("analisis_uso", name)))

            # Preparar nuevo prompt: limpiar las líneas TOOL_CALL del assistant y re-preguntar al modelo incluyendo resultados
            assistant_clean = re.sub(r"(?im)^\s*TOOL_CALL:.*(?:\r?\n)?", "", content).strip()
            follow_messages = [
                {"role": "system", "content": SYSTEM_PROMPT_TOOL},
                {"role": "user", "content": user_with_context},
            ]
            if assistant_clean:
                follow_messages.append({"role": "assistant", "content": assistant_clean})
            for name, arg, res in executed:
                follow_messages.append({"role": "system", "content": f"Resultado de {name}({arg}): {res}"})

            # Pedir al modelo que use las salidas para dar la respuesta final
            follow_messages.append({"role": "user", "content": "Usa las salidas anteriores para responder la pregunta original."})
            resp2 = openai.chat.completions.create(model=MODEL, messages=follow_messages)
            return resp2.choices[0].message.content

        # Si solo devuelve texto
        if content:
            return content

        return "🤖 No se pudo generar una respuesta comprensible."

    except Exception as e:
        return f"⚠️ Error LLM: {e}"

# ---- Interfaz Gradio ----
def chatbot_respuesta(prompt):
    return generar_respuesta(prompt)

iface = gr.Interface(
    fn=chatbot_respuesta,
    inputs=gr.Textbox(lines=2, label="Pregunta", placeholder="Escribe tu pregunta aquí..."),
    outputs=gr.Textbox(lines=20, label="Respuesta", placeholder="Aquí aparecerá la respuesta del modelo..."),
    title="PokéAsistente Competitivo 🧠",
    description="Chatbot experto en Pokémon competitivo con herramientas de análisis y cobertura de tipos.",
)
# Lanzar la interfaz de Gradio (cuando start_gradio se ejecuta en un hilo, esto inicia el servidor)
def start_gradio():
    iface.launch(server_port=7861, share=False)

    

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

@app.route("/api/chat", methods=["POST"])
def api_chat():
    data = request.get_json()
    prompt = data.get("prompt", "")
    respuesta = generar_respuesta(prompt)
    return jsonify({"respuesta": respuesta})

# -------------------- LANZAMIENTO -------------------- #
if __name__ == '__main__':
    # Lanzar Gradio en otro hilo
    threading.Thread(target=start_gradio, daemon=True).start()

    # Ejecutar Flask normalmente
    app.run(debug=True, port=5000)