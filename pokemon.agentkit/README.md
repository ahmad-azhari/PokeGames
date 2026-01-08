# Pokémon AgentKit — Multi‑Agente con LangGraph

Este proyecto implementa una “Cadena de Montaje Inteligente” con LangGraph:

- **Investigador**: recupera información cruda (RAG/CSV) y la procesa.
- **Redactor**: transforma esa información en un reporte útil y genera artefactos.
- **Revisor**: evalúa calidad/consistencia y decide si se acepta o se reintenta.

La orquestación principal está en `src/main.py`.

## Requisitos

- Python 3.10+
- (Opcional) `GOOGLE_API_KEY` para usar Gemini al redactar.
  - Sin clave, el sistema genera el reporte con una plantilla a partir de los datos recuperados.

## Instalación

```powershell
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Ejecutar

### UI (Gradio)

```powershell
python .\src\main.py
```

Introduce un Pokémon (ej: `Blastoise`) y se generará un pack en `outputs/`.

### Smoke test (sin UI)

```powershell
python -c "from src.main import run_app; print(run_app('Blastoise')[1][:200])"
```

## Requisitos técnicos (LangGraph)

### Arquitectura del grafo

- Nodos/agentes: `investigador`, `redactor`, `revisor`.
- Enrutamiento: `add_conditional_edges` desde `revisor` decide `END` o reintento.
- Reintento: nodo `refinar` ajusta `query` y vuelve a `investigador`.

### Estado estructurado

El estado no es solo mensajes; incluye campos como:

- `pokemon_name`, `query`
- `raw_data`, `stats_analysis`, `report`
- `retry_count`, `max_retries`
- `report_path`, `audio_path`, `image_path`

### Herramientas (Tools)

Se integran herramientas de distintas categorías (mínimo 3) y con acciones reales:

- **Búsqueda/Input**: `retrieve_pokemon_context` (RAG si hay API key + fallback CSV offline)
- **Procesamiento**: `process_and_translate_stats`
- **Salida/Acción real**: `save_pokemon_markdown` (MD), `generate_audio_briefing` (MP3, si es posible), `download_pokemon_image` (JPG)

## Estructura

- `src/main.py`: Grafo LangGraph + UI.
- `src/state.py`: Estado tipado.
- `src/tools.py`: Tools (búsqueda/procesamiento/salida).
- `src/rag_agent.py`: Recuperación (Chroma opcional + fallback CSV `data/NationalDex.csv`).
- `data/NationalDex.csv`: Dataset local para fallback offline.
