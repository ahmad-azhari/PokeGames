"""
PokémonAgentKit con MCP y OpenAI SDK.

Este script implementa un agente multi-rol para análisis de Pokémon:
- Investigador: Recupera información
- Redactor: Genera reportes
- Revisor: Valida calidad

Usa MCP (Model Context Protocol) para acceder a herramientas y OpenAI SDK para el agente.
"""

import os
import asyncio
from pathlib import Path
from dotenv import load_dotenv

from openai import AsyncOpenAI
from agents import Agent, ModelSettings, OpenAIChatCompletionsModel, Runner
from agents.mcp import MCPServerStreamableHttp

from runtime import (
    configure_asyncio_exception_handler,
    configure_logging,
    configure_windows_asyncio,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUTPUTS_DIR = PROJECT_ROOT / "outputs"
OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

# Cargar .env
load_dotenv(PROJECT_ROOT / ".env")

configure_windows_asyncio()
configure_logging()
configure_asyncio_exception_handler()

# === Configuration ===
google_api_key = os.getenv('GOOGLE_API_KEY')
GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"

openai_client = AsyncOpenAI(base_url=GEMINI_BASE_URL, api_key=google_api_key)


MCP_SERVER_URL = os.getenv("MCP_SERVER_URL", "http://127.0.0.1:8000/mcp/")

# === OpenAI Client ===


async def run_pokemon_analysis(pokemon_name: str) -> dict:
    """
    Ejecuta un análisis completo del Pokémon usando el agente OpenAI con MCP.
    
    Args:
        pokemon_name: Nombre del Pokémon a analizar
        
    Returns:
        dict con el resultado del análisis
    """
    
    # === Setup OpenAI Model ===
    chat_model = OpenAIChatCompletionsModel(model="gemini-2.5-flash", openai_client=openai_client)
    
    # === Setup MCP Server Connection ===
    async with MCPServerStreamableHttp(
        name="pokemon",
        params={"url": MCP_SERVER_URL}
    ) as pokemon_mcp:
        
        # === Create Agent ===
        agent = Agent(
            name="PokémonAnalyzer",
            instructions=f"""Eres un experto en análisis de Pokémon. Tu tarea es investigar, 
redactar y revisar un reporte completo sobre {pokemon_name}.

Proceso:
1. **Investigación**: Usa la tool 'retrieve_pokemon_context' para obtener información cruda
2. **Procesamiento**: Usa 'process_and_translate_stats' para traducir y analizar estadísticas
3. **Resumen**: Usa 'extract_pokemon_brief' para crear un resumen conciso
4. **Descarga de recursos**: Descarga la imagen usando 'download_pokemon_image'
5. **Generación de audio**: Crea un briefing de audio con 'generate_audio_briefing'
6. **Guardado**: Guarda el reporte Markdown con 'save_pokemon_markdown'
7. **Revisión**: Valida la calidad del reporte y asegúrate de que es completo

Devuelve:
- Un reporte detallado y bien estructurado
- Rutas a los archivos generados (imagen, audio, markdown)
- Análisis de estadísticas y características clave
- Recomendaciones de estrategia de combate""",
            mcp_servers=[pokemon_mcp],
            model=chat_model,
            model_settings=ModelSettings(
                tool_choice="required",
                temperature=0.7,
                max_tokens=2000,
            ),
        )
        
        # === Run Agent ===
        print(f"\n{'='*60}")
        print(f"Iniciando análisis de: {pokemon_name}")
        print(f"{'='*60}\n")
        
        prompt = f"""Realiza un análisis completo del Pokémon: {pokemon_name}
        
Incluye:
1. Información básica (tipo, generación, habilidades)
2. Análisis detallado de estadísticas
3. Strengths y debilidades
4. Estrategias de combate recomendadas
5. Curiosidades o datos interesantes
6. Descarga su imagen oficial
7. Genera un audio briefing del análisis

Asegúrate de usar todas las herramientas disponibles y guardar los resultados."""
        
        result = await Runner.run(agent, prompt)
        
        return {
            "pokemon_name": pokemon_name,
            "analysis": result.final_output,
            "success": True,
        }


async def main():
    """Función principal para pruebas."""
    try:
        # Prueba con un Pokémon de ejemplo
        result = await run_pokemon_analysis("Charizard")
        print("\n" + "="*60)
        print("RESULTADO:")
        print("="*60)
        print(result["analysis"])
        print("\n✅ Análisis completado exitosamente")
        
    except Exception as e:
        print(f"\n❌ Error: {str(e)}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    # Verificar que el servidor MCP está disponible
    import requests
    try:
        requests.get(MCP_SERVER_URL, timeout=2)
        print(f"✅ Servidor MCP disponible en {MCP_SERVER_URL}")
    except Exception:
        print(f"⚠️  Servidor MCP no disponible en {MCP_SERVER_URL}")
        print("Asegúrate de ejecutar primero: python src/mcp_pokemon_server.py")
    
    # Ejecutar análisis
    asyncio.run(main())
