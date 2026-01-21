# 📑 Índice de Archivos - Pokémon AgentKit con MCP

## 🏗️ Estructura del Proyecto

```
pokemon.agentkit/
│
├── 📄 ARCHIVOS PRINCIPALES
│   ├── README_MCP.md              ← Documentación completa
│   ├── MIGRATION.md               ← Guía de migración (LangGraph → MCP)
│   ├── QUICKSTART.py              ← Guía rápida interactiva
│   ├── INDEX.md                   ← Este archivo
│   ├── setup.py                   ← Script de instalación automática
│   └── .env.example               ← Plantilla de configuración
│
├── 📂 src/ (Código fuente)
│   ├── 🆕 mcp_pokemon_server.py           ← SERVIDOR MCP (FastMCP)
│   ├── 🆕 main_mcp.py                     ← Cliente con OpenAI SDK Agent
│   ├── 🆕 mcp_pokemon_client_langchain.py ← Cliente alternativo (LangChain)
│   ├── 🆕 examples_mcp.py                 ← Ejemplos de uso
│   │
│   ├── ⚠️  main.py                   (Legacy - LangGraph)
│   ├── ⚠️  poke_agents.py            (Legacy)
│   ├── ⚠️  tools.py                  (Legacy)
│   ├── ⚠️  rag_agent.py              (Legacy)
│   ├── ⚠️  state.py                  (Legacy)
│   │
│   ├── ✅ embeddings.py             (Reutilizado)
│   ├── ✅ prompt.py                 (Reutilizado)
│   ├── ✅ runtime.py                (Reutilizado)
│   └── __pycache__/
│
├── 📊 data/
│   ├── NationalDex.csv             ← Dataset de Pokémon
│   └── chroma/                      ← Vector store persistente
│
├── 📁 outputs/                      ← Reportes generados
│   ├── Charizard_report.md
│   ├── Charizard.png
│   └── Charizard_briefing.mp3
│
├── ⚙️ requirements.txt              ← Dependencias (actualizado)
├── .env                            ← Configuración (crear desde .env.example)
├── .gitignore
└── README.md                       ← README original
```

---

## 🆕 Archivos Nuevos (MCP)

### 1. **mcp_pokemon_server.py** ⭐
**Servidor MCP que expone herramientas de Pokémon**

```python
# Componentes:
# - 6 Tools
# - 2 Resources
# - 1 Prompt
# - Transporte: HTTP Streamable (stateless)
# - Puerto: 8000
```

**Uso:**
```bash
python src/mcp_pokemon_server.py
# Output: "Iniciando servidor MCP en http://127.0.0.1:8000/mcp/"
```

**Herramientas expuestas:**
- `retrieve_pokemon_context(pokemon_name)` - Obtiene contexto del Pokémon
- `process_and_translate_stats(raw_text)` - Traduce estadísticas
- `extract_pokemon_brief(raw_context)` - Resumen breve
- `download_pokemon_image(pokemon_name)` - Descarga imagen
- `generate_audio_briefing(pokemon_name, text)` - Genera audio
- `save_pokemon_markdown(pokemon_name, content)` - Guarda reporte

---

### 2. **main_mcp.py** ⭐
**Cliente con OpenAI SDK Agent (RECOMENDADO)**

```python
# Usa: OpenAI SDK + agents
# Modelo: GPT-4o-mini (configurable)
# Patrón: Agentic loop automático
```

**Uso:**
```bash
python src/main_mcp.py
# Análisis completo: retrieve → process → download → generate → save
```

**Flujo:**
1. Conecta con servidor MCP en http://127.0.0.1:8000/mcp/
2. OpenAI Agent planifica pasos
3. Invoca herramientas vía HTTP
4. Genera reporte final

---

### 3. **mcp_pokemon_client_langchain.py**
**Cliente alternativo con LangChain ReAct Agent**

```python
# Usa: LangChain + MCP Adapters + LangGraph
# Patrón: ReAct explícito (Think → Act → Observe)
# Ventaja: Mayor control sobre razonamiento
```

**Uso:**
```bash
python src/mcp_pokemon_client_langchain.py
# Muestra razonamiento intermedio
```

---

### 4. **examples_mcp.py**
**Ejemplos prácticos de uso de MCP**

Contiene 4 ejemplos:
```python
# Ejemplo 1: Listar herramientas disponibles
await example_1_list_tools()

# Ejemplo 2: Invocar una herramienta individual
await example_2_call_single_tool()

# Ejemplo 3: Cadena de herramientas (pipeline)
await example_3_chained_tools()

# Ejemplo 4: Manejo de errores
await example_4_error_handling()
```

**Uso:**
```bash
python src/examples_mcp.py
```

---

## 📚 Archivos de Documentación

### **README_MCP.md**
Documentación completa sobre:
- Arquitectura (antes/después)
- Componentes MCP
- Instalación paso a paso
- Uso de clientes
- Configuración avanzada
- Troubleshooting
- Referencias

### **MIGRATION.md**
Guía de migración detallada:
- Comparación de arquitecturas
- Cambios en archivos
- Flujos de ejecución
- Conceptos MCP implementados
- Próximos pasos

### **QUICKSTART.py**
Guía interactiva para:
- Requisitos previos
- Estructura del proyecto
- Paso a paso (3 opciones)
- Conceptos MCP
- Herramientas disponibles
- Debugging
- Troubleshooting

### **INDEX.md** (Este archivo)
Índice y navegación de todo el proyecto

---

## ⚙️ Archivos de Configuración

### **.env.example**
Plantilla de configuración:
```
OPENAI_API_KEY=sk-...      # Obligatorio
GOOGLE_API_KEY=...         # Opcional
MCP_SERVER_URL=...         # Servidor MCP
# y más...
```

**Crear .env:**
```bash
cp .env.example .env
# Edita .env y configura OPENAI_API_KEY
```

### **requirements.txt**
Dependencias actualizadas:
```
# Nuevas (MCP)
fastmcp>=0.7.0
mcp>=0.10.0
openai-agents>=0.6.1
uvicorn>=0.27.0

# Existentes (mantenidas)
langchain>=0.2.17
chromadb>=0.5.5
openai>=2.8.1
# ...
```

---

## 🚀 Scripts de Utilidad

### **setup.py**
Script de instalación automática:
```bash
python setup.py
```

Realiza:
1. ✅ Verifica Python 3.10+
2. ✅ Crea entorno virtual
3. ✅ Instala dependencias
4. ✅ Configura .env
5. ✅ Verifica conectividad

---

## ⚠️ Archivos Legacy (No usar)

### **main.py** (Deprecated)
Implementación anterior con LangGraph.
**No usar con la nueva arquitectura MCP.**

### **poke_agents.py** (Legacy)
Definiciones de nodos LangGraph.

### **tools.py** (Legacy)
Tools de LangChain originales.

---

## ✅ Archivos Reutilizados

### **embeddings.py**
Vector DB con Chroma. Utilizado por:
- `mcp_pokemon_server.py` → `_chroma_retrieve()`

### **runtime.py**
Utilidades de tiempo de ejecución:
- `configure_asyncio_exception_handler()`
- `configure_logging()`
- `configure_windows_asyncio()`

### **prompt.py**
Definiciones de prompts (si existen).

---

## 📊 Archivos de Datos

### **data/NationalDex.csv**
Dataset con información de 1000+ Pokémon.
Campos: Name, Type, Stats, Abilities, etc.

### **data/chroma/**
Vector store persistente (Chroma DB).
Contiene embeddings del dataset.

### **outputs/**
Directorio para reportes generados:
```
outputs/
├── Charizard_report.md
├── Charizard.png
└── Charizard_briefing.mp3
```

---

## 🔄 Flujo de Ejecución

```
1. INICIO
   └─ Ejecuta setup.py
      └─ Crea .venv y configura dependencias

2. CONFIGURACIÓN
   └─ Edita .env con OPENAI_API_KEY

3. EJECUCIÓN (Terminal 1)
   └─ python src/mcp_pokemon_server.py
      └─ Servidor escucha en :8000

4. EJECUCIÓN (Terminal 2) - Opción A
   └─ python src/main_mcp.py
      └─ OpenAI Agent análisis

   O Opción B
   └─ python src/mcp_pokemon_client_langchain.py
      └─ LangChain ReAct análisis

   O Opción C
   └─ python src/examples_mcp.py
      └─ Ver ejemplos

5. SALIDA
   └─ outputs/
      ├─ {Pokemon}_report.md
      ├─ {Pokemon}.png
      └─ {Pokemon}_briefing.mp3
```

---

## 📋 Checklist de Uso

### Primera Vez
- [ ] Leer README_MCP.md
- [ ] Ejecutar setup.py
- [ ] Editar .env con API Key
- [ ] Ejecutar python QUICKSTART.py

### Desarrollo
- [ ] Terminal 1: mcp_pokemon_server.py
- [ ] Terminal 2: main_mcp.py o examples_mcp.py
- [ ] Revisar outputs/
- [ ] Inspeccionar con npx @modelcontextprotocol/inspector

### Debugging
- [ ] Ver ejemplo 1 de examples_mcp.py (lista tools)
- [ ] Ver ejemplo 2 (tool individual)
- [ ] Usar inspector web
- [ ] Revisar logs del servidor

---

## 🎯 Decisiones de Diseño

### ¿Por qué MCP?
✅ Protocolo estándar (compatible con Claude, OpenAI, etc.)
✅ Escalable (servidor independiente)
✅ Reutilizable (tools compartibles)
✅ Seguro (OAuth2 compatible)

### ¿Por qué OpenAI SDK Agent?
✅ Simple de usar
✅ Manejo automático de tool calling
✅ Soporta instrucciones complejas
✅ Integración directa con OpenAI

### ¿Por qué mantener cliente LangChain?
✅ Mayor control sobre razonamiento
✅ Compatible con LangGraph
✅ Opción ReAct explícita
✅ Alternativa si se prefiere

---

## 🔍 Búsqueda Rápida

| Quiero... | Archivo | Líneas |
|-----------|---------|--------|
| Ver arquitectura | README_MCP.md | Inicio |
| Entender migración | MIGRATION.md | Todo |
| Instalación rápida | setup.py | - |
| Ejemplos prácticos | examples_mcp.py | - |
| Guía interactiva | QUICKSTART.py | - |
| Modificar servidor | mcp_pokemon_server.py | 1-300 |
| Usar OpenAI Agent | main_mcp.py | 1-200 |
| Usar LangChain | mcp_pokemon_client_langchain.py | 1-250 |
| Ver documentación | README_MCP.md | Todo |
| Variables de entorno | .env.example | Todo |

---

## 🆘 Troubleshooting Rápido

| Problema | Solución |
|----------|----------|
| "Servidor no disponible" | Ejecuta: `python src/mcp_pokemon_server.py` |
| "OPENAI_API_KEY no definida" | Edita .env: `OPENAI_API_KEY=sk-...` |
| "No modules named 'openai_agents'" | `pip install openai-agents>=0.6.1` |
| "Connection refused" | Espera 2-3s después de iniciar servidor |
| "No tools available" | Verifica que servidor esté ejecutándose |
| "Pokémon no encontrado" | Intenta con nombre válido (ej: Pikachu) |

---

## 📞 Recursos

### Documentación
- 📖 [Model Context Protocol](https://modelcontextprotocol.io)
- 📖 [FastMCP GitHub](https://github.com/jlowin/FastMCP)
- 📖 [OpenAI SDK](https://github.com/openai/openai-python)
- 📖 [LangChain Documentation](https://python.langchain.com)

### Notebooks de Referencia
- 📓 Digitalización/IA-para-desarrolladores/25_MCP.ipynb

### Ejemplos en Este Proyecto
- 📝 src/examples_mcp.py (4 ejemplos)
- 📝 QUICKSTART.py (guía interactiva)

---

## ✨ Resumen

```
┌─────────────────────────────────────────┐
│  POKÉMON AGENTKIT CON MCP               │
│  Migración: LangGraph → MCP + OpenAI    │
└─────────────────────────────────────────┘

Archivos clave:
├─ mcp_pokemon_server.py (Servidor MCP)
├─ main_mcp.py (Cliente OpenAI - RECOMENDADO)
├─ mcp_pokemon_client_langchain.py (Cliente LangChain)
├─ examples_mcp.py (Ejemplos)
├─ README_MCP.md (Documentación)
├─ MIGRATION.md (Guía migración)
├─ QUICKSTART.py (Guía rápida)
└─ setup.py (Instalación automática)

Inicio rápido:
1. python setup.py
2. Edita .env con OPENAI_API_KEY
3. Terminal 1: python src/mcp_pokemon_server.py
4. Terminal 2: python src/main_mcp.py
```

---

**¡Listo para empezar! 🚀 Consulta README_MCP.md o QUICKSTART.py para más detalles.**
