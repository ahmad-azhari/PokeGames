# PokéAgent MCP 🎮

Ecosistema avanzado para el análisis de Pokémon basado en el **Model Context Protocol (MCP)**. Utiliza agentes de IA (Gemini/OpenAI) para investigar, resumir y generar recursos multimedia sobre cualquier Pokémon.

## 🚀 Características
- **Servidor MCP**: Provee herramientas para recuperación de datos (RAG), procesamiento de estadísticas y generación de archivos.
- **RAG (ChromaDB)**: Recupera información técnica precisa desde el National Dex.
- **Multimedia**: Descarga imágenes oficiales de PokéAPI y genera briefings en audio con gTTS.
- **Análisis Estratégico**: Genera tácticas competitivas detalladas usando LLMs.
- **Interfaz Gradio**: UI intuitiva para interactuar con el ecosistema.

## 🛠️ Instalación

1.  **Clonar y preparar entorno**:
    ```bash
    python -m venv .venv
    # Activar entorno (Windows)
    .venv\Scripts\activate
    # Instalar dependencias
    pip install -r requirements.txt
    ```

2.  **Configurar variables de entorno**:
    Crea un archivo `.env` en la raíz con:
    ```env
    GOOGLE_API_KEY=tu_api_key_aqui
    OPENAI_API_KEY=tu_api_key_aqui
    MCP_SERVER_URL=http://127.0.0.1:8000/mcp/
    ```

## ⚡ Ejecución

Para que el ecosistema funcione, debes ejecutar el servidor y luego el cliente:

### 1. Iniciar el Servidor MCP
En una terminal:
```bash
python src/mcp_pokemon_server.py
```

### 2. Iniciar la Interfaz Web (Gradio)
En otra terminal:
```bash
python src/app.py
```
Accede a `http://127.0.0.1:7860` en tu navegador.

### 3. (Opcional) Cliente OpenAI SDK
Si prefieres probar el agente vía OpenAI SDK:
```bash
python src/main_mcp.py
```

## 📂 Estructura del Proyecto
- `src/`: Lógica del servidor MCP, clientes (Gradio, LangChain, OpenAI) y utilidades.
- `data/`: Base de datos Chroma y archivo CSV `NationalDex.csv`.
- `outputs/`: Carpeta donde se guardan los reportes, imágenes y audios generados.

---
*Desarrollado con ❤️ para entrenadores Pokémon y entusiastas de la IA.*
