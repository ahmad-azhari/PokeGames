"""
Gradio UI para PokémonAgentKit con MCP.

Conecta con el servidor MCP de Pokémon y opcionalmente con MCPs de terceros (mcp-server-fetch).
Usa LangGraph (create_react_agent) para orquestar las herramientas MCP.

Uso:
    1. Inicia el servidor MCP:  python src/mcp_pokemon_server.py
    2. Inicia esta app:         python src/app.py
"""

import os
import shutil
from pathlib import Path

import gradio as gr
from dotenv import load_dotenv
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_mcp_adapters.client import MultiServerMCPClient
from langgraph.prebuilt import create_react_agent

from runtime import (
    configure_asyncio_exception_handler,
    configure_logging,
    configure_windows_asyncio,
)

# === Setup ===
PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUTPUTS_DIR = PROJECT_ROOT / "outputs"
OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

load_dotenv(PROJECT_ROOT / ".env")

configure_windows_asyncio()
configure_logging()
configure_asyncio_exception_handler()

# === Config ===
MCP_SERVER_URL = os.getenv("MCP_SERVER_URL", "http://127.0.0.1:8000/mcp/")
google_api_key = os.getenv("GOOGLE_API_KEY")

if not google_api_key:
    raise RuntimeError(
        "Falta GOOGLE_API_KEY en .env. Este proyecto requiere LLM (Gemini)."
    )

# === LLM (LangChain-compatible, para LangGraph) ===
llm = ChatGoogleGenerativeAI(
    model="gemini-2.0-flash",
    google_api_key=google_api_key,
    convert_system_message_to_human=True,
    temperature=0.3,
    max_tokens=2000,
    request_timeout=60,
)


# === MCP Servers Config ===
def _build_mcp_config() -> dict:
    """Construye la configuración de servidores MCP disponibles."""
    servers = {
        # Servidor MCP propio — transporte streamable HTTP
        "pokemon": {
            "transport": "streamable_http",
            "url": MCP_SERVER_URL,
        },
    }

    # MCP de terceros: mcp-server-fetch (transporte stdio)
    # Permite al agente obtener info adicional de la web (Bulbapedia, etc.)
    fetch_cmd = shutil.which("mcp-server-fetch")
    if fetch_cmd:
        servers["fetch"] = {
            "transport": "stdio",
            "command": "mcp-server-fetch",
            "args": [],
        }

    return servers


# === Helper: detectar rutas de archivos en las respuestas de tools ===
def _detect_file_path(content: str, extensions: list[str]) -> str | None:
    """Detecta si el contenido de un ToolMessage es una ruta a un archivo."""
    text = (content or "").strip()
    for ext in extensions:
        if text.lower().endswith(ext) and os.path.isfile(text):
            return text
    return None


def _find_output_file(pokemon_name: str, extensions: list[str]) -> str | None:
    """Busca archivos generados en el directorio outputs/."""
    name_lower = pokemon_name.lower().replace(" ", "_")
    for ext in extensions:
        for pattern in [
            f"{pokemon_name}.{ext}",
            f"{name_lower}.{ext}",
            f"{pokemon_name}_report.{ext}",
            f"{name_lower}_report.{ext}",
            f"{pokemon_name}_briefing.{ext}",
            f"{name_lower}_briefing.{ext}",
        ]:
            candidate = OUTPUTS_DIR / pattern
            if candidate.exists():
                return str(candidate)
    return None


# === Main analysis function ===
async def analyze_pokemon(pokemon_name: str) -> tuple:
    """
    Ejecuta análisis completo del Pokémon usando MCP + LangGraph.

    Returns:
        (logs, report_markdown, audio_path, image_path)
    """
    if not pokemon_name or not pokemon_name.strip():
        return "⚠️ Introduce un nombre de Pokémon", "", None, None

    pokemon_name = pokemon_name.strip()
    logs: list[str] = []

    try:
        # Construir config de servidores MCP
        mcp_config = _build_mcp_config()
        server_names = list(mcp_config.keys())
        logs.append(f"🔌 Conectando a servidores MCP: {', '.join(server_names)}")

        client = MultiServerMCPClient(mcp_config)
        # Obtener herramientas de todos los servidores MCP
        tools = await client.get_tools()
        tool_names = [t.name for t in tools]
        logs.append(
            f"✅ {len(tools)} herramientas disponibles:\n"
            + "\n".join(f"   • {name}" for name in tool_names)
        )

        # Crear agente ReAct con LangGraph
        agent = create_react_agent(llm, tools)

        prompt = (
            f"Realiza un análisis completo del Pokémon: {pokemon_name}\n\n"
            "Sigue estos pasos en orden:\n"
            "1. Recupera información del Pokémon con 'retrieve_pokemon_context'\n"
            "2. Procesa y traduce las estadísticas con 'process_and_translate_stats'\n"
            "3. Extrae un resumen breve con 'extract_pokemon_brief'\n"
            "4. Analiza la estrategia de combate con 'analyze_pokemon_strategy'\n"
            "5. Descarga la imagen con 'download_pokemon_image'\n"
            "6. Genera un audio briefing con 'generate_audio_briefing'\n"
            "7. Guarda el reporte en Markdown con 'save_pokemon_markdown'\n\n"
            "Al final, genera un informe completo en español con formato Markdown que incluya:\n"
            "- Información básica (tipo, generación, habilidades)\n"
            "- Estadísticas detalladas\n"
            "- Análisis de debilidades y fortalezas\n"
            "- Estrategia de combate recomendada\n"
            "- Datos curiosos\n"
            "- Rutas a los archivos generados (imagen, audio, markdown)"
        )

        logs.append(f"\n🚀 Ejecutando análisis de {pokemon_name}...\n")

        # Ejecutar agente
        result = await agent.ainvoke(
            {"messages": [HumanMessage(content=prompt)]}
        )

        # Extraer resultados de los mensajes
        messages = result.get("messages", [])
        report = ""
        image_path = None
        audio_path = None

        for msg in messages:
            if isinstance(msg, ToolMessage):
                tool_name = getattr(msg, "name", "unknown")
                content = str(msg.content or "")
                logs.append(
                    f"🛠️ [{tool_name}]: "
                    f"{content[:200]}{'...' if len(content) > 200 else ''}"
                )

                # Detectar rutas a archivos de imagen
                img = _detect_file_path(content, ["png", "jpg", "jpeg"])
                if img:
                    image_path = img

                # Detectar rutas a archivos de audio
                aud = _detect_file_path(content, ["mp3"])
                if aud:
                    audio_path = aud

            elif isinstance(msg, AIMessage):
                if msg.tool_calls:
                    names = [tc["name"] for tc in msg.tool_calls]
                    logs.append(f"🤖 Invocando: {', '.join(names)}")
                elif msg.content:
                    report = msg.content

        # Fallback: buscar archivos en outputs/ si no se detectaron en mensajes
        if not image_path:
            image_path = _find_output_file(pokemon_name, ["png", "jpg", "jpeg"])
        if not audio_path:
            audio_path = _find_output_file(pokemon_name, ["mp3"])

        logs.append(f"\n✅ Análisis completado para {pokemon_name}")
        if image_path:
            logs.append(f"🖼️  Imagen: {image_path}")
        if audio_path:
            logs.append(f"🔊 Audio: {audio_path}")

        return (
            "\n".join(logs),
            report or "No se generó informe.",
            audio_path,
            image_path,
        )

    except ConnectionError:
        return (
            "❌ No se pudo conectar al servidor MCP.\n"
            "Asegúrate de ejecutar primero:\n"
            "  python src/mcp_pokemon_server.py",
            "",
            None,
            None,
        )
    except Exception as e:
        import traceback

        error_detail = traceback.format_exc()
        return f"❌ Error: {str(e)}\n\n{error_detail}", "", None, None


# === Gradio UI ===
CSS = """
#logs_box textarea {
    resize: vertical;
    min-height: 250px;
    font-family: 'Cascadia Code', 'Fira Code', monospace;
    font-size: 13px;
}
#report_box { min-height: 400px; }
"""

with gr.Blocks(theme=gr.themes.Soft(), css=CSS, title="PokéAgent MCP") as demo:
    gr.Markdown(
        "# 🎮 PokéAgent MCP — Analizador de Pokémon\n"
        "Introduce un nombre de Pokémon para generar un informe completo "
        "con imagen y audio.\n\n"
        "*Conectado al servidor MCP vía Streamable HTTP + MCPs de terceros vía stdio.*"
    )

    with gr.Row():
        with gr.Column(scale=1):
            pokemon_input = gr.Textbox(
                label="Nombre del Pokémon",
                placeholder="Ej: Charizard, Pikachu, Mewtwo...",
                info="Escribe el nombre en inglés",
            )
            analyze_btn = gr.Button(
                "🔍 Analizar Pokémon", variant="primary", size="lg"
            )

            gr.Markdown("### Resultados")
            image_output = gr.Image(label="Imagen del Pokémon", height=300)
            audio_output = gr.Audio(label="Audio Briefing")

        with gr.Column(scale=2):
            with gr.Tabs():
                with gr.Tab("📋 Informe"):
                    report_output = gr.Markdown(elem_id="report_box")
                with gr.Tab("📊 Logs del Agente"):
                    logs_output = gr.TextArea(
                        label="Logs",
                        interactive=False,
                        elem_id="logs_box",
                        lines=15,
                    )

    # Click handler
    analyze_btn.click(
        fn=analyze_pokemon,
        inputs=pokemon_input,
        outputs=[logs_output, report_output, audio_output, image_output],
    )

    # También al pulsar Enter
    pokemon_input.submit(
        fn=analyze_pokemon,
        inputs=pokemon_input,
        outputs=[logs_output, report_output, audio_output, image_output],
    )

if __name__ == "__main__":
    demo.queue(max_size=8)
    demo.launch(
        server_name="127.0.0.1",
        server_port=7860,
        allowed_paths=[str(OUTPUTS_DIR)],
    )
