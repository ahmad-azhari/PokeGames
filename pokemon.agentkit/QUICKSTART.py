#!/usr/bin/env python3
"""
Guía rápida para usar Pokémon AgentKit con MCP.

Pasos:
1. python src/mcp_pokemon_server.py         # Terminal 1
2. python src/main_mcp.py                   # Terminal 2
"""

import sys
from pathlib import Path

print("""
╔════════════════════════════════════════════════════════════════╗
║  🐉 POKÉMON AGENTKIT CON MCP + OPENAI SDK                    ║
║     Basado en conceptos del notebook 25_MCP.ipynb            ║
╚════════════════════════════════════════════════════════════════╝

📋 GUÍA RÁPIDA DE USO
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

1. REQUISITOS PREVIOS
   ✓ Python 3.10+
   ✓ Instalado: pip install -r requirements.txt
   ✓ Configurado: .env con OPENAI_API_KEY

2. ESTRUCTURA DEL PROYECTO
   
   mcp_pokemon_server.py    → Servidor MCP (FastMCP)
   │                          Expone herramientas
   │
   ├─→ main_mcp.py          → Cliente con OpenAI SDK Agent
   │                          Ejecuta análisis
   │
   ├─→ mcp_pokemon_client_langchain.py  → Cliente con LangChain
   │                                      Alternativa ReAct
   │
   └─→ examples_mcp.py      → Ejemplos de uso

3. PASO A PASO

   OPCIÓN A: Con OpenAI SDK (Recomendado)
   ──────────────────────────────────────
   
   Terminal 1:
   $ cd src
   $ python mcp_pokemon_server.py
   
   Output esperado:
   → "Iniciando servidor MCP en http://127.0.0.1:8000/mcp/"
   
   Terminal 2:
   $ cd src
   $ python main_mcp.py
   
   Output esperado:
   → Análisis del Pokémon
   → Rutas a archivos generados
   
   
   OPCIÓN B: Con LangChain ReAct
   ──────────────────────────────
   
   Terminal 1:
   $ cd src
   $ python mcp_pokemon_server.py
   
   Terminal 2:
   $ cd src
   $ python mcp_pokemon_client_langchain.py
   
   
   OPCIÓN C: Ver ejemplos
   ──────────────────────
   
   Terminal 1:
   $ cd src
   $ python mcp_pokemon_server.py
   
   Terminal 2:
   $ cd src
   $ python examples_mcp.py

4. CONCEPTOS MCP UTILIZADOS

   📦 SERVER (mcp_pokemon_server.py)
      • FastMCP: Framework para crear servidores MCP
      • Transporte: Streamable HTTP (stateless)
      • Componentes:
        - Resources: pokemon://context/{name}
        - Tools: retrieve_pokemon_context, process_and_translate_stats, etc.
        - Prompts: analyze_pokemon_prompt
   
   🤖 CLIENTS
      
      main_mcp.py:
      • Usa: OpenAI SDK + agents
      • Protocolo: HTTP Streamable
      • Agente: GPT-4o-mini
      • Patrón: Agentic loop (Plan → Act → Observe → Loop)
      
      mcp_pokemon_client_langchain.py:
      • Usa: LangChain + MCP Adapters
      • Protocolo: HTTP Streamable
      • Agente: ReAct con LangGraph
      • Patrón: Think → Act → Observe loop

5. HERRAMIENTAS DISPONIBLES

   ┌─────────────────────────────────────────────────────┐
   │ retrieve_pokemon_context(pokemon_name: str) → str   │
   │ Obtiene contexto desde Vector DB (Chroma)          │
   │                                                     │
   │ process_and_translate_stats(raw_text: str) → str   │
   │ Traduce estadísticas al español                    │
   │                                                     │
   │ extract_pokemon_brief(raw_context: str) → str      │
   │ Extrae resumen breve (max 5 líneas)                │
   │                                                     │
   │ download_pokemon_image(pokemon_name: str) → str    │
   │ Descarga imagen desde PokeAPI                      │
   │                                                     │
   │ generate_audio_briefing(name: str, text: str) → str│
   │ Genera MP3 con el análisis                         │
   │                                                     │
   │ save_pokemon_markdown(name: str, content: str) → str│
   │ Guarda reporte Markdown                            │
   │                                                     │
   │ extract_pokemon_brief(name: str) → str             │
   │ Extrae resumen breve                               │
   └─────────────────────────────────────────────────────┘

6. ARQUIVOS GENERADOS

   Después de ejecutar el análisis, en outputs/ encontrarás:
   
   Charizard_report.md           → Reporte en Markdown
   Charizard.png                 → Imagen oficial
   Charizard_briefing.mp3        → Audio del análisis
   
7. DIFERENCIAS CON VERSIÓN ANTERIOR

   ANTES (LangGraph + LangChain):
   • Nodos en el mismo proceso
   • Tools acopladas a LangChain
   • Estado complejo con TypedDict
   
   AHORA (MCP + OpenAI SDK):
   • Servidor MCP separado (separación de concerns)
   • Protocolo estándar abierto (compatible con Claude, etc.)
   • HTTP Streamable (escalable, seguro)
   • Reusabilidad de herramientas
   • Compatibilidad con diferentes modelos y frameworks

8. DEBUGGING

   ✓ Ver herramientas disponibles:
     python examples_mcp.py  (Ejemplo 1)
   
   ✓ Probar herramienta individual:
     python examples_mcp.py  (Ejemplo 2)
   
   ✓ Inspector visual (web UI):
     npx @modelcontextprotocol/inspector
     Abre: http://localhost:8000
     URL: http://127.0.0.1:8000/mcp/
   
   ✓ Logs del servidor:
     Ejecuta con: python -m pdb mcp_pokemon_server.py

9. REFERENCIAS

   📚 Conceptos MCP:
      Revisar notebook: Digitalización/IA-para-desarrolladores/25_MCP.ipynb
   
   🔗 Links útiles:
      • https://modelcontextprotocol.io
      • https://github.com/jlowin/FastMCP
      • https://github.com/openai/openai-python
      • https://github.com/langchain-ai/langchain

10. TROUBLESHOOTING

    ❌ "Servidor MCP no disponible"
        → Verifica que mcp_pokemon_server.py esté ejecutándose
        → Comprueba: curl http://127.0.0.1:8000/mcp/
    
    ❌ "OPENAI_API_KEY no configurada"
        → Crea .env con: OPENAI_API_KEY=sk-...
        → Obtén en: https://platform.openai.com/api-keys
    
    ❌ "No modules named 'openai_agents'"
        → pip install openai-agents>=0.6.1
    
    ❌ "Connection refused"
        → Espera 2-3 segundos después de iniciar servidor
        → Verifica puerto 8000 disponible

11. ARQUITECTURA RESUMIDA

    ┌──────────────────────────────────────────────────┐
    │         Aplicación Cliente (main_mcp.py)        │
    │    (OpenAI SDK Agent o LangChain ReAct)         │
    └─────────────────┬────────────────────────────────┘
                      │
                      │ HTTP Streamable Protocol
                      ↓
    ┌──────────────────────────────────────────────────┐
    │       Servidor MCP (mcp_pokemon_server.py)       │
    │                 (FastMCP)                        │
    │                                                  │
    │  ┌──────────────┐ ┌──────────────────────────┐  │
    │  │   Tools      │ │  Resources / Prompts    │  │
    │  │              │ │                        │  │
    │  │ retrieve_    │ │ pokemon://context/{} │  │  │
    │  │   context    │ │ pokemon://list-avail    │  │  │
    │  │ process_     │ │                        │  │  │
    │  │   stats      │ │                        │  │  │
    │  │ download_    │ │                        │  │  │
    │  │   image      │ │                        │  │  │
    │  │ save_md      │ │                        │  │  │
    │  └──────────────┘ └──────────────────────────┘  │
    └──────────────────────────────────────────────────┘
                      │
                      ↓
    ┌──────────────────────────────────────────────────┐
    │        Vector DB / Chroma / APIs Externas       │
    │    (embeddings.py, PokeAPI, gTTS)               │
    └──────────────────────────────────────────────────┘

═══════════════════════════════════════════════════════════════

¡Listo! 🚀 Ejecuta los comandos de arriba para empezar.

Preguntas? Revisa README_MCP.md o los ejemplos en examples_mcp.py
""")
