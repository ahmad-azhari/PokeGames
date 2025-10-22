import os
import json
from pathlib import Path
import requests
import pandas as pd
import re
from dotenv import load_dotenv
from openai import OpenAI
import gradio as gr

load_dotenv()
API_KEY = os.getenv("GOOGLE_API_KEY")
MODEL = os.getenv("LLM_MODEL", "gemini-2.0-flash")
openai = OpenAI(base_url="https://generativelanguage.googleapis.com/v1beta", api_key=API_KEY)

ROOT = Path(__file__).resolve().parents[1]
POKEMON_CSV = ROOT / "scraping" / "pokemon.csv"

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

def _build_context_from_csv(top_n=None):
    if not POKEMON_CSV.exists():
        return "ERROR: pokemon.csv not found."
    df = pd.read_csv(POKEMON_CSV, dtype=str).fillna("")
    if "usage_pct" in df.columns:
        df["usage_pct"] = pd.to_numeric(df["usage_pct"], errors="coerce").fillna(0.0)
    else:
        df["usage_pct"] = 0.0
    df["types_list"] = df.get("types", "").apply(_parse_types_field)
    if top_n and int(top_n) > 0:
        df = df.head(int(top_n))
    lines = [f"{r.get('name','')} | types: {', '.join(r['types_list']) if r['types_list'] else 'UNKNOWN'} | usage_pct: {r.get('usage_pct',0.0)}"
             for _, r in df.iterrows()]
    extra = ("\nNotas: un equipo equilibrado busca cubrir debilidades/resistencias y roles. "
             "Usa solo la información incluida en el contexto para responder.")
    return "Pokémon (lista):\n" + "\n".join(lines) + "\n\n" + extra

def normalize_for_api(name: str) -> str:
    s = (name or "").lower().strip()
    s = s.replace(" ", "-").replace(".", "").replace("'", "").replace("(", "").replace(")", "")
    return s

# Tools
def tool_pokeapi(name: str) -> str:
    if not name:
        return "No se proporcionó nombre para PokeAPI."
    slug = normalize_for_api(name)
    url = f"https://pokeapi.co/api/v2/pokemon/{slug}"
    try:
        r = requests.get(url, timeout=8)
        r.raise_for_status()
        data = r.json()
        types = [t["type"]["name"] for t in data.get("types", [])]
        stats = {s["stat"]["name"]: s["base_stat"] for s in data.get("stats", [])}
        abilities = [a["ability"]["name"] for a in data.get("abilities", [])]
        out = {
            "name": name,
            "types": types,
            "abilities": abilities,
            "base_stats": stats
        }
        return "PokeAPI:\n" + json.dumps(out, ensure_ascii=False, indent=2)
    except Exception as e:
        return f"PokeAPI error: {e}"

def tool_smogon(name_or_top: str = "") -> str:
    # si name_or_top es nombre -> buscar usage; si es vacío -> devolver top 20 OU (ejemplo)
    SMOGON_URL = "https://www.smogon.com/stats/2025-09/gen9ou-0.txt"
    try:
        r = requests.get(SMOGON_URL, timeout=12)
        r.raise_for_status()
        lines = r.text.strip().splitlines()
        rows = []
        for line in lines:
            if "|" not in line or "Rank" in line:
                continue
            parts = [p.strip() for p in line.split("|") if p.strip()]
            if len(parts) >= 3:
                try:
                    rank = int(parts[0])
                except Exception:
                    continue
                name = parts[1]
                try:
                    pct = float(parts[2].replace("%", ""))
                except Exception:
                    pct = None
                rows.append((rank, name, pct))
        if not name_or_top:
            top = rows[:20]
            return "Smogon top 20 OU:\n" + "\n".join([f"{r[0]}. {r[1]} - {r[2]}%" for r in top])
        # buscar nombre
        q = name_or_top.lower()
        for _, n, pct in rows:
            if n.lower() == q or normalize_for_api(n) == normalize_for_api(name_or_top):
                return f"Smogon usage for {n}: {pct}%"
        return f"No se encontró {name_or_top} en Smogon dump (top list)."
    except Exception as e:
        return f"Smogon error: {e}"


def tool_smogon_sets(name: str) -> str:
    """Try to extract commonly used sets from the Smogon dex page for a pokemon.
    This is a best-effort scraper: Smogon page structure can change, so the tool
    attempts several patterns and returns a short, human-readable list or a fallback message.
    """
    if not name:
        return "No se proporcionó nombre para Smogon Sets."
    slug = normalize_for_api(name)
    
    url = f"https://www.smogon.com/dex/sv/pokemon/{slug}/"
    try:
        r = requests.get(url, timeout=12)
        r.raise_for_status()
        text = r.text
        # Try to extract lists of common sets or movesets
        # Several patterns, because Smogon HTML can vary
        patterns = [
            r"Most common sets(?:.*?)</h3>(.*?)</ul>",
            r"Common sets(?:.*?)</h3>(.*?)</ul>",
            r"Most common movesets(?:.*?)</h3>(.*?)</ul>",
            r"aria-label=\"Popular movesets\">(.*?)</section>",
        ]
        for pat in patterns:
            m = re.search(pat, text, re.S | re.I)
            if m:
                html = m.group(1)
                items = re.findall(r"<li.*?>(.*?)</li>", html, re.S)
                cleaned = []
                for it in items[:6]:
                    s = re.sub(r"<.*?>", "", it)
                    s = re.sub(r"\s+", " ", s).strip()
                    if s:
                        cleaned.append(s)
                if cleaned:
                    return "Smogon common sets (best-effort):\n" + "\n".join([f"- {c}" for c in cleaned])

        # Fallback: search for text blocks indicating sets
        m2 = re.findall(r"(sets?:|moveset|Common moves)[^\n\<]{0,200}", text, re.I)
        if m2:
            return "Smogon sets (fallback snippet):\n" + "\n".join(m2[:6])

        return "No se encontraron sets estructurados en la página de Smogon para ese Pokémon."
    except Exception as e:
        return f"Smogon sets error: {e}"

# LLM call helper
def ask_llm_with_context(question: str, context: str) -> str:
    system_prompt = ("Eres un experto en Pokémon competitivo. Responde usando solo la información del contexto proporcionado. "
                     "Si la respuesta requiere datos fuera del contexto, dilo. Responde en español.")
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": f"Contexto:\n{context}\n\nPregunta: {question}"}
    ]
    try:
        resp = openai.chat.completions.create(model=MODEL, messages=messages)
        return resp.choices[0].message.content
    except Exception as e:
        return f"LLM error: {e}"

# Gradio UI
with gr.Blocks(title="PokeDown - Gradio Tools + LLM") as demo:
    gr.Markdown("## PokeDown — Tools (APIs) + Gradio\nUsa una tool para enriquecer el contexto y pregunta al LLM (respuesta en español).")
    with gr.Row():
        question = gr.Textbox(label="Pregunta al LLM", placeholder="Ej: Completa mi equipo: Infernape, Sceptile, Scizor", lines=2)
        top_n = gr.Number(value=200, label="Top N en contexto (0 = incluir todo)")
    with gr.Row():
        tool_select = gr.Dropdown(choices=["None","PokeAPI","Smogon","Smogon Sets"], value="None", label="Tool (opcional)")
        tool_input = gr.Textbox(label="Input para la tool (nombre o vacio)", placeholder="Ej: Koraidon")
        include_tool = gr.Checkbox(value=True, label="Incluir salida de la tool en el contexto")
    output = gr.Textbox(label="Respuesta / salida", lines=12)
    with gr.Row():
        ask_btn = gr.Button("Preguntar")
        run_tool_btn = gr.Button("Ejecutar tool (solo tool)")

    def run_tool_only(tool_choice, tool_arg):
        if tool_choice == "PokeAPI":
            return tool_pokeapi(tool_arg)
        if tool_choice == "Smogon":
            return tool_smogon(tool_arg)
        if tool_choice == "Smogon Sets":
            return tool_smogon_sets(tool_arg)
        return "No tool selected."

    def on_ask(q, top_n_val, tool_choice, tool_arg, include_tool_flag):
        if not q or q.strip() == "":
            return "Escribe una pregunta."
        # build context
        tn = None if (str(top_n_val) in ("0","0.0","None","NoneType")) else top_n_val
        context = _build_context_from_csv(top_n=tn)
        tool_out = ""
        if tool_choice != "None" and tool_arg and include_tool_flag:
            if tool_choice == "PokeAPI":
                tool_out = tool_pokeapi(tool_arg)
            elif tool_choice == "Smogon":
                tool_out = tool_smogon(tool_arg)
            elif tool_choice == "Smogon Sets":
                tool_out = tool_smogon_sets(tool_arg)
            # attach tool output
            context = f"Tool output:\n{tool_out}\n\n{context}"
        # ask LLM
        return ask_llm_with_context(q, context)

    run_tool_btn.click(run_tool_only, inputs=[tool_select, tool_input], outputs=output)
    ask_btn.click(on_ask, inputs=[question, top_n, tool_select, tool_input, include_tool], outputs=output)

if __name__ == "__main__":
    demo.launch(server_name="127.0.0.1", server_port=7861, share=False)