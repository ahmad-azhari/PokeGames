# Pokémon AgentKit con MCP y OpenAI SDK

Implementación refactorizada del proyecto PokémonAgentKit usando **Model Context Protocol (MCP)** y **OpenAI SDK**, basada en los conceptos del notebook `25_MCP.ipynb`.

## 🏗️ Arquitectura

### Antes (LangGraph + LangChain)
```
┌─────────────────────────────────┐
│      main.py (Grafo)            │
│  - Investigador                 │
│  - Redactor                      │
│  - Revisor                       │
└─────────────────────────────────┘
         ↓
┌─────────────────────────────────┐
│      Tools (LangChain)          │
│  - retrieve_pokemon_context     │
│  - process_and_translate_stats  │
│  - save_pokemon_markdown        │
└─────────────────────────────────┘
```

### Ahora (MCP + OpenAI SDK)
```
┌────────────────────────────┐
│   main_mcp.py              │
│   (OpenAI SDK Agent)       │
└─────────────┬──────────────┘
              │
              ↓
┌────────────────────────────┐
│   MCP Client (OpenAI)      │
│   o LangChain             │
└─────────────┬──────────────┘
              │
              ↓ (HTTP Protocol)
┌────────────────────────────┐
│ mcp_pokemon_server.py      │
│ (FastMCP Server)           │
│                            │
│ Tools:                     │
│ - retrieve_pokemon_context │
│ - process_and_translate    │
│ - save_pokemon_markdown    │
│ - download_pokemon_image   │
│ - generate_audio_briefing  │
└────────────────────────────┘
```

## 📋 Componentes MCP

### Servidor MCP (`mcp_pokemon_server.py`)

Expone herramientas, recursos y prompts a través de protocolo MCP:

**Resources (Datos de solo lectura):**
- `pokemon://context/{name}` - Contexto del Pokémon desde Vector DB
- `pokemon://list-available` - Lista de Pokémon disponibles

**Tools (Funciones ejecutables):**
- `retrieve_pokemon_context(pokemon_name)` - Obtiene información del Pokémon
- `process_and_translate_stats(raw_text)` - Traduce estadísticas al español
- `extract_pokemon_brief(raw_context)` - Extrae resumen breve
- `download_pokemon_image(pokemon_name)` - Descarga imagen de PokeAPI
- `generate_audio_briefing(pokemon_name, text)` - Genera MP3 del análisis
- `save_pokemon_markdown(pokemon_name, content)` - Guarda reporte MD

**Prompts (Plantillas reutilizables):**
- `analyze_pokemon_prompt(name, context)` - Template para análisis

### Cliente MCP - OpenAI SDK (`main_mcp.py`)

Usa OpenAI SDK con MCP para ejecutar agente:
```python
async with MCPServerStreamableHttp(name="pokemon", params={"url": "..."}) as mcp:
    agent = Agent(
        name="PokémonAnalyzer",
        mcp_servers=[mcp],
        model=model,
    )
    result = await Runner.run(agent, prompt)
```

### Cliente MCP - LangChain (`mcp_pokemon_client_langchain.py`)

Alternativa usando LangChain + LangGraph ReAct Agent:
```python
client = MultiServerMCPClient({
    "pokemon": {
        "transport": "streamable_http",
        "url": MCP_SERVER_URL,
    }
})
tools = await client.get_tools()
agent_executor = create_react_agent(model, tools)
```

## 🚀 Instalación

### 1. Dependencias

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Nuevas dependencias agregadas:
- `fastmcp>=0.7.0` - Framework para servidores MCP
- `mcp>=0.10.0` - Protocol de MCP
- `openai-agents>=0.6.1` - OpenAI Agents SDK
- `langchain-mcp-adapters` - Adaptadores MCP para LangChain
- `uvicorn>=0.27.0` - Servidor HTTP

### 2. Variables de Entorno

Crear `.env`:
```
OPENAI_API_KEY=sk-...
GOOGLE_API_KEY=...  # Opcional, para tests legacy
MCP_SERVER_URL=http://127.0.0.1:8000/mcp/
```

## 📖 Uso

### Opción 1: OpenAI SDK Agent (Recomendado)

**Terminal 1 - Iniciar servidor MCP:**
```powershell
cd src
python mcp_pokemon_server.py
```

**Terminal 2 - Ejecutar agente:**
```powershell
cd src
python main_mcp.py
```

### Opción 2: LangChain ReAct Agent

**Terminal 1 - Iniciar servidor MCP:**
```powershell
cd src
python mcp_pokemon_server.py
```

**Terminal 2 - Ejecutar cliente:**
```powershell
cd src
python mcp_pokemon_client_langchain.py
```

### Opción 3: Inspector MCP (Debug)

Para inspeccionar y testear el servidor MCP manualmente:

```powershell
npx @modelcontextprotocol/inspector
```

Luego:
1. Abre el navegador en http://localhost:8000
2. Conéctate al servidor: `http://127.0.0.1:8000/mcp/`
3. Prueba herramientas interactivamente

## 📁 Estructura del Proyecto

```
pokemon.agentkit/
├── src/
│   ├── main_mcp.py                    # NEW: Cliente OpenAI SDK + MCP
│   ├── mcp_pokemon_server.py          # NEW: Servidor MCP (FastMCP)
│   ├── mcp_pokemon_client_langchain.py # NEW: Cliente LangChain + MCP
│   ├── main.py                        # OLD: LangGraph original (deprecated)
│   ├── poke_agents.py                 # Legacy: definiciones de nodos
│   ├── tools.py                       # Legacy: tools originales
│   ├── embeddings.py                  # Vector DB (Chroma)
│   ├── state.py                       # Estado tipado
│   ├── runtime.py                     # Utilities
│   └── __pycache__/
├── data/
│   ├── NationalDex.csv                # Dataset Pokémon
│   └── chroma/                        # Vector store persistente
├── outputs/                           # Reportes generados
├── .env                               # Variables de entorno
├── requirements.txt                   # Dependencias (actualizado)
└── README.md                          # Este archivo
```

## 🔄 Flujo de Ejecución

### Con OpenAI SDK Agent:

```
1. Cliente (main_mcp.py)
   └─→ Inicializa OpenAI SDK
   └─→ Conecta con servidor MCP vía HTTP
   └─→ Crea Agent con MCP tools
   └─→ Ejecuta prompt

2. Agent en OpenAI
   └─→ Recibe herramientas del servidor MCP
   └─→ Decide qué herramientas usar
   └─→ Invoca herramientas vía MCP

3. Servidor MCP (mcp_pokemon_server.py)
   └─→ Recibe solicitud de herramienta
   └─→ Ejecuta: retrieve_pokemon_context
   └─→ Ejecuta: process_and_translate_stats
   └─→ Ejecuta: extract_pokemon_brief
   └─→ Ejecuta: download_pokemon_image
   └─→ Ejecuta: generate_audio_briefing
   └─→ Ejecuta: save_pokemon_markdown
   └─→ Devuelve resultados al cliente

4. Agent completa la tarea
   └─→ Genera reporte final
   └─→ Devuelve resultados al cliente
```

## 🛠️ Ventajas de MCP

| Aspecto | Antes (LangChain) | Ahora (MCP) |
|--------|-----------------|----------|
| **Protocolo** | Específico de LangChain | Estándar abierto |
| **Integración** | Solo LangChain | LangChain, OpenAI, Claude, etc. |
| **Escalabilidad** | Monolítica | Servidores distribuidos |
| **Reusabilidad** | Tools acopladas | Tools reutilizables |
| **Seguridad** | Acceso directo | OAuth2, Bearer tokens |
| **Transporte** | En-proceso | HTTP, WebSocket, stdio |

## 📝 Ejemplos de Uso

### Análisis Simple
```python
import asyncio
from src.main_mcp import run_pokemon_analysis

result = asyncio.run(run_pokemon_analysis("Pikachu"))
print(result)
```

### Listar Herramientas Disponibles
```python
import asyncio
from src.mcp_pokemon_client_langchain import list_mcp_tools

asyncio.run(list_mcp_tools())
```

### Ejecutar con Servidor MCP Remoto
```python
# En .env
MCP_SERVER_URL=https://mcp-pokemon.example.com/mcp/
```

## 🔧 Configuración Avanzada

### Cambiar Modelo OpenAI
```python
# En main_mcp.py
model = OpenAIChatCompletionsModel(
    model="gpt-4",  # Cambiar a gpt-4
    openai_client=openai_client,
)
```

### Autenticación MCP (OAuth2)
```python
# En mcp_pokemon_server.py
from fastmcp.server.auth.providers.bearer import BearerAuthProvider

auth = BearerAuthProvider(
    jwks_uri="https://auth0.com/.well-known/jwks.json",
    issuer="https://auth0.com/",
    audience="http://localhost:8000/mcp",
)

mcp = FastMCP(name="...", auth=auth)
```

## ⚠️ Troubleshooting

**Error: "Servidor MCP no disponible"**
```
→ Asegúrate de ejecutar mcp_pokemon_server.py en otra terminal
→ Verifica que MCP_SERVER_URL sea correcto en .env
```

**Error: "OPENAI_API_KEY no configurada"**
```
→ Crea .env con OPENAI_API_KEY
→ Obtén clave en https://platform.openai.com/api-keys
```

**Error: "No tools available"**
```
→ Verifica que el servidor MCP esté ejecutándose
→ Prueba con el inspector: npx @modelcontextprotocol/inspector
```

## 📚 Referencias

- [Model Context Protocol - Anthropic](https://modelcontextprotocol.io)
- [FastMCP Documentation](https://github.com/jlowin/FastMCP)
- [OpenAI SDK](https://github.com/openai/openai-python)
- [LangChain MCP Adapters](https://github.com/langchain-ai/langchain)

## 🎓 Conceptos Clave (del notebook 25_MCP.ipynb)

### MCP Hosts
Aplicaciones donde usuarios interactúan (Claude Desktop, VS Code, Apps personalizadas)

### MCP Clients
Componentes que mantienen conexión 1:1 con servidores MCP

### MCP Servers
Programas que exponen capabilities (tools, resources, prompts)

### Transporte HTTP Streamable
- POST para requests
- SSE para responses
- Soporta sesiones con header `Mcp-Session-Id`

### Tools vs Resources
- **Tools**: Ejecutan acciones (read/write), requieren autenticación
- **Resources**: Datos de solo lectura, exponen contexto

## 📄 Licencia

Este proyecto es parte del material educativo de IA para Desarrolladores.

## ✉️ Preguntas

¿Dudas? Revisa el notebook `25_MCP.ipynb` en `Digitalización/IA-para-desarrolladores/`
