"""
Cliente MCP avanzado para Pokémon usando LangChain + MCP Adapters.

Este cliente proporciona control granular sobre las herramientas MCP
y permite integración con LangGraph si es necesario.
"""

import asyncio
import os
import shutil
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_mcp_adapters.client import MultiServerMCPClient
from langgraph.prebuilt import create_react_agent

PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUTPUTS_DIR = PROJECT_ROOT / "outputs"
OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

# Cargar variables de entorno
load_dotenv(PROJECT_ROOT / ".env")

google_api_key = os.getenv("GOOGLE_API_KEY")
MCP_SERVER_URL = os.getenv("MCP_SERVER_URL", "http://127.0.0.1:8000/mcp/")

# LLM compatible con LangChain/LangGraph
chat_model = ChatGoogleGenerativeAI(
    model="gemini-2.0-flash",
    google_api_key=google_api_key,
    convert_system_message_to_human=True,
    temperature=0.3,
    max_tokens=2000,
)


async def run_pokemon_analysis_langchain(pokemon_name: str) -> str:
    """
    Ejecuta análisis del Pokémon usando LangChain + MCP + LangGraph.
    
    Args:
        pokemon_name: Nombre del Pokémon
        
    Returns:
        str con el resultado del análisis
    """
    
    print(f"\n{'='*60}")
    print(f"Análisis de Pokémon: {pokemon_name}")
    print(f"{'='*60}\n")
    
    # === Initialize MCP Client (propio + terceros) ===
    mcp_servers = {
        "pokemon": {
            "transport": "streamable_http",
            "url": MCP_SERVER_URL,
        },
    }

    # MCP de terceros: mcp-server-fetch (stdio)
    fetch_cmd = shutil.which("mcp-server-fetch")
    if fetch_cmd:
        mcp_servers["fetch"] = {
            "transport": "stdio",
            "command": "mcp-server-fetch",
            "args": [],
        }
        print("🌐 MCP de terceros (fetch) disponible")

    client = MultiServerMCPClient(mcp_servers)
    
    # === Get Tools from MCP Server ===
    print("📦 Obteniendo herramientas del servidor MCP...")
    try:
        tools = await client.get_tools()
        print(f"✅ {len(tools)} herramientas disponibles:")
        for tool in tools:
            print(f"   - {tool.name}: {tool.description}")
    except Exception as e:
        print(f"❌ Error al obtener herramientas: {e}")
        return f"Error: {e}"
    
    # === Create ReAct Agent ===
    print("\n🤖 Creando agente ReAct...")
    agent_executor = create_react_agent(chat_model, tools)
    
    # === Prepare Prompt ===
    user_prompt = f"""Realiza un análisis completo del Pokémon: {pokemon_name}

Por favor:
1. Recupera toda la información disponible usando 'retrieve_pokemon_context'
2. Procesa y traduce las estadísticas usando 'process_and_translate_stats'
3. Extrae un resumen breve usando 'extract_pokemon_brief'
4. Descarga la imagen usando 'download_pokemon_image'
5. Genera un audio briefing usando 'generate_audio_briefing'
6. Guarda un reporte Markdown usando 'save_pokemon_markdown'

Proporciona:
- Información básica y características
- Análisis de estadísticas
- Recomendaciones de estrategia
- Rutas a los archivos generados"""
    
    # === Run Agent ===
    print("\n🚀 Ejecutando agente...\n")
    try:
        response = await agent_executor.ainvoke(
            {
                "messages": [HumanMessage(content=user_prompt)],
                "intermediate_steps": [],
            }
        )
        
        # === Process Response ===
        print("\n" + "="*60)
        print("RESULTADO DEL ANÁLISIS")
        print("="*60 + "\n")
        
        messages = response.get("messages", [])
        for message in messages:
            if isinstance(message, AIMessage):
                if message.tool_calls:
                    print(f"🔧 IA invoca herramientas: {[tc['name'] for tc in message.tool_calls]}")
                else:
                    print(f"💬 IA:\n{message.content}\n")
            elif isinstance(message, HumanMessage):
                print(f"👤 Usuario: {message.content[:100]}...\n")
            elif isinstance(message, ToolMessage):
                print(f"🛠️  Resultado de herramienta ({message.tool_name}):\n{message.content[:200]}...\n")
        
        # Extrae el resultado final
        final_message = messages[-1]
        if isinstance(final_message, AIMessage):
            return final_message.content
        
        return str(response)
        
    except Exception as e:
        print(f"❌ Error durante ejecución: {e}")
        import traceback
        traceback.print_exc()
        return f"Error: {e}"
    finally:
        await client.close()


async def list_mcp_tools() -> None:
    """Lista todas las herramientas disponibles en el servidor MCP."""
    
    mcp_servers = {
        "pokemon": {
            "transport": "streamable_http",
            "url": MCP_SERVER_URL,
        },
    }
    client = MultiServerMCPClient(mcp_servers)

    try:
        tools = await client.get_tools()
        
        print("\n" + "="*60)
        print("HERRAMIENTAS DISPONIBLES EN EL SERVIDOR MCP")
        print("="*60 + "\n")
        
        for i, tool in enumerate(tools, 1):
            print(f"{i}. {tool.name}")
            print(f"   Descripción: {tool.description}")
            if hasattr(tool, 'schema') and tool.schema:
                params = tool.schema.get('properties', {})
                if params:
                    print(f"   Parámetros: {list(params.keys())}")
            print()
    
    except Exception as e:
        print(f"Error: {e}")
    
    finally:
        await client.close()


async def main():
    """Función principal."""
    
    # Listar herramientas disponibles
    await list_mcp_tools()
    
    # Ejecutar análisis
    result = await run_pokemon_analysis_langchain("Blastoise")
    print(result)


if __name__ == "__main__":
    # Verificar servidor MCP
    import requests
    try:
        response = requests.get(MCP_SERVER_URL, timeout=2)
        print(f"✅ Servidor MCP disponible en {MCP_SERVER_URL}")
    except Exception:
        print(f"⚠️  Servidor MCP NO disponible en {MCP_SERVER_URL}")
        print("Inicia el servidor con: python src/mcp_pokemon_server.py")
        exit(1)
    
    # Ejecutar cliente
    asyncio.run(main())
