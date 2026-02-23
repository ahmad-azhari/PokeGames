"""
MCP Server for Pokémon tools.

Expone las herramientas de Pokémon (búsqueda, procesamiento, salida) como resources y tools MCP.
Se comunica con el cliente MCP usando transporte Streamable HTTP.
"""

import argparse
import os
import re
import sys
from pathlib import Path
from typing import Optional

import requests
from dotenv import load_dotenv
from fastmcp import FastMCP

# Cargar .env desde la raíz del proyecto
load_dotenv(Path(__file__).resolve().parents[1] / ".env")

# === Utilities ===
def _project_root() -> Path:
    """Obtiene la raíz del proyecto."""
    return Path(__file__).resolve().parents[1]


def _outputs_dir() -> Path:
    """Obtiene el directorio de salida."""
    out = _project_root() / "outputs"
    out.mkdir(parents=True, exist_ok=True)
    return out


# === Resource: Vector DB / RAG ===
def _chroma_retrieve(query: str) -> str:
    """Recupera contexto desde la Vector DB (Chroma)."""
    q = (query or "").strip()
    if not q:
        return ""

    try:
        from embeddings import retrieve_pokemon_context

        return retrieve_pokemon_context(q, k=3)
    except Exception:
        return ""


# === Initialize MCP Server ===
mcp = FastMCP(
    name="PokemonMCP"
)


# === RESOURCES ===
@mcp.resource("pokemon://context/{name}")
def pokemon_context(name: str) -> str:
    """Recupera el contexto crudo del Pokémon desde Chroma/Vector DB."""
    return _chroma_retrieve(name)


@mcp.resource("pokemon://list-available")
def list_available_pokemon() -> str:
    """Lista de todos los Pokémon disponibles en la base de datos."""
    try:
        import pandas as pd
        csv_path = _project_root() / "data" / "NationalDex.csv"
        if csv_path.exists():
            df = pd.read_csv(csv_path)
            pokemon_names = df['Pokemon Name'].unique().tolist()
            return ", ".join(pokemon_names[:50]) + "\n... y más"
        return "Base de datos no disponible"
    except Exception as e:
        return f"Error al listar Pokémon: {str(e)}"


# === TOOLS ===
@mcp.tool(description="Recupera información cruda del Pokémon desde la Vector DB")
def retrieve_pokemon_context(pokemon_name: str) -> str:
    """Recupera el contexto del Pokémon desde Chroma."""
    return _chroma_retrieve(pokemon_name)


@mcp.tool(description="Procesa y traduce estadísticas del Pokémon al español")
def process_and_translate_stats(raw_text: str) -> str:
    """
    Normaliza el contexto al español y añade análisis derivado.
    Traduce abreviaturas comunes de estadísticas.
    """
    if not raw_text:
        return ""

    translations = {
        "HP": "Puntos de Vida",
        "Atk": "Ataque",
        "Def": "Defensa",
        "SpA": "Ataque Especial",
        "SpD": "Defensa Especial",
        "Spe": "Velocidad",
    }

    translated = raw_text
    for eng, esp in translations.items():
        translated = re.sub(rf"\b{eng}\b", esp, translated)

    # Extrae estadísticas base
    key_map = {
        "hp": "Puntos de Vida",
        "attack": "Ataque",
        "defense": "Defensa",
        "special attack": "Ataque Especial",
        "special defense": "Defensa Especial",
        "speed": "Velocidad",
        "total": "Total",
    }

    found: dict[str, int] = {}
    for line in translated.splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        k_norm = k.strip().lower()
        v_num = re.findall(r"\d+", v)
        if not v_num:
            continue
        if k_norm in key_map:
            found[key_map[k_norm]] = int(v_num[0])

    # Añade análisis
    if found:
        total_stats = sum(found.values())
        avg_stat = total_stats / len(found) if found else 0
        analysis = f"\n\nAnálisis:\n- Total de estadísticas: {total_stats}\n- Promedio por estadística: {avg_stat:.1f}"
        return translated + analysis
    
    return translated


@mcp.tool(description="Guarda el reporte del Pokémon en Markdown")
def save_pokemon_markdown(pokemon_name: str, content: str) -> str:
    """
    Guarda el reporte en un archivo Markdown.
    Devuelve la ruta al archivo guardado.
    """
    try:
        output_dir = _outputs_dir()
        file_path = output_dir / f"{pokemon_name}_report.md"
        
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(f"# Reporte de {pokemon_name}\n\n")
            f.write(content)
        
        return str(file_path)
    except Exception as e:
        return f"Error al guardar Markdown: {str(e)}"


@mcp.tool(description="Descarga la imagen del Pokémon desde PokeAPI")
def download_pokemon_image(pokemon_name: str) -> str:
    """
    Descarga la imagen oficial del Pokémon desde PokeAPI.
    Devuelve la ruta local al archivo de imagen.
    """
    try:
        output_dir = _outputs_dir()
        pokemon_name_lower = pokemon_name.lower().replace(" ", "_")
        
        # Intenta obtener desde PokéAPI
        response = requests.get(
            f"https://pokeapi.co/api/v2/pokemon/{pokemon_name_lower}",
            timeout=5
        )
        response.raise_for_status()
        data = response.json()
        
        # Extrae URL de imagen
        image_url = data.get('sprites', {}).get('other', {}).get(
            'official-artwork', {}
        ).get('front_default')
        
        if not image_url:
            return "No se encontró imagen en PokeAPI"
        
        # Descarga la imagen
        img_response = requests.get(image_url, timeout=5)
        img_response.raise_for_status()
        
        file_path = output_dir / f"{pokemon_name}.png"
        with open(file_path, "wb") as f:
            f.write(img_response.content)
        
        return str(file_path)
    except Exception as e:
        return f"Error al descargar imagen: {str(e)}"


@mcp.tool(description="Genera un audio briefing del Pokémon usando gTTS")
def generate_audio_briefing(pokemon_name: str, text_content: str) -> str:
    """
    Genera un archivo de audio MP3 con el briefing del Pokémon.
    Devuelve la ruta local al archivo de audio.
    """
    try:
        from gtts import gTTS
        
        if not text_content:
            return "Contenido vacío para generar audio"
        
        output_dir = _outputs_dir()
        
        # Limita el texto a 500 caracteres para gTTS
        text_to_speak = text_content[:500]
        
        tts = gTTS(text=text_to_speak, lang="es", slow=False)
        file_path = output_dir / f"{pokemon_name}_briefing.mp3"
        tts.save(str(file_path))
        
        return str(file_path)
    except ImportError:
        return "gTTS no instalado. Instala con: pip install gTTS"
    except Exception as e:
        return f"Error al generar audio: {str(e)}"


@mcp.tool(description="Extrae un resumen breve del Pokémon")
def extract_pokemon_brief(raw_context: str, max_lines: int = 5) -> str:
    """
    Extrae un resumen breve del contexto del Pokémon.
    Limita a las primeras líneas significativas.
    """
    if not raw_context:
        return ""
    
    lines = [line.strip() for line in raw_context.split('\n') if line.strip()]
    brief = '\n'.join(lines[:max_lines])
    return brief


@mcp.tool(description="Analiza la estrategia de combate y debilidades del Pokémon usando un LLM (Gemini)")
def analyze_pokemon_strategy(pokemon_name: str, pokemon_context: str) -> str:
    """
    Usa un LLM (Gemini) para analizar la estrategia de combate del Pokémon.
    Proporciona debilidades de tipo, fortalezas, movimientos recomendados
    y tácticas de combate competitivo.
    Requiere GOOGLE_API_KEY en el entorno.
    """
    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        return "Error: GOOGLE_API_KEY no configurada. No se puede usar el análisis LLM."

    try:
        import google.generativeai as genai

        genai.configure(api_key=api_key)
        model = genai.GenerativeModel("gemini-2.0-flash")

        prompt = (
            f"Eres un experto en Pokémon competitivo. "
            f"Analiza el siguiente Pokémon y proporciona un análisis detallado en español.\n\n"
            f"Pokémon: {pokemon_name}\n"
            f"Contexto disponible:\n{pokemon_context[:2000]}\n\n"
            f"Proporciona:\n"
            f"1. **Debilidades de tipo**: Contra qué tipos es vulnerable\n"
            f"2. **Resistencias de tipo**: Contra qué tipos resiste\n"
            f"3. **Movimientos recomendados**: Los 4 mejores movimientos para sets competitivos\n"
            f"4. **Estrategia de combate**: Cómo usarlo eficazmente en batalla\n"
            f"5. **Compañeros de equipo**: Pokémon que complementan bien\n"
            f"6. **Counters principales**: Pokémon que lo amenazan\n\n"
            f"Basa tu análisis en los datos del contexto. Responde en español."
        )

        response = model.generate_content(prompt)
        return response.text
    except Exception as e:
        return f"Error en análisis LLM: {str(e)}"


# === Prompts ===
@mcp.prompt(description="Plantilla para análisis de Pokémon")
def analyze_pokemon_prompt(pokemon_name: str, context: str) -> list:
    """Prompt reutilizable para analizar un Pokémon."""
    from fastmcp.prompts import base
    return [
        base.UserMessage(f"Analiza la siguiente información del Pokémon {pokemon_name}:"),
        base.UserMessage(context),
        base.UserMessage(
            "Proporciona:\n"
            "1. Resumen de características principales\n"
            "2. Análisis de estadísticas\n"
            "3. Recomendaciones de estrategia\n"
            "4. Curiosidades interesantes"
        ),
    ]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Servidor MCP de Pokémon")
    parser.add_argument(
        "--transport",
        choices=["stdio", "streamable-http"],
        default="streamable-http",
        help="Tipo de transporte MCP (default: streamable-http)",
    )
    parser.add_argument("--host", default="127.0.0.1", help="Host del servidor HTTP")
    parser.add_argument("--port", type=int, default=8000, help="Puerto del servidor HTTP")
    args = parser.parse_args()

    if args.transport == "stdio":
        print("Iniciando servidor MCP de Pokémon en modo stdio", file=sys.stderr)
        mcp.run(transport="stdio")
    else:
        print(f"Iniciando servidor MCP de Pokémon en http://{args.host}:{args.port}/mcp/")
        mcp.run(
            transport="streamable-http",
            host=args.host,
            port=args.port,
            stateless_http=True,
        )
