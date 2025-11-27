# Pokémon AgentKit — Sistema de Agentes Colaborativos

Este proyecto implementa un sistema multi‑agente (Investigador → Redactor → Crítico) orquestado con OpenAI AgentKit‑style y componentes de LangChain (PromptTemplates, Data Loaders y RAG con Chroma).

## Requisitos

- Python 3.10+
- Cuenta y clave de OpenAI (`OPENAI_API_KEY`)

## Instalación

```powershell
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Ingesta (RAG)

Coloca PDFs en `data/` (por ejemplo: `National Pokedex 2024.xlsx - NACIONAL.pdf`). Luego:

Usa un archivo `.env` en la carpeta `pokemon.agentkit/` con:

```
GOOGLE_API_KEY=tu_api_key_de_google_ai_studio
```

Luego ejecuta:

```powershell
python .\src\ingest.py
```

Esto creará un vector store persistente en `data/chroma` usando OpenAI Embeddings y Chroma.

## Ejecutar el Workflow

```powershell
python .\src\orchestrator.py
```

Salida: un JSON con el borrador final y referencias de las fuentes.

## Notebook de Demostración

Abre `notebooks/demo.ipynb` y ejecuta celdas para: ingesta, ejecución del orquestador y visualización de resultados.

## Pruebas

```powershell
pytest -q
```

## Estructura

- `src/embeddings.py`: Wrapper de `OpenAIEmbeddings`.
- `src/ingest.py`: Carga PDF → chunks → Chroma.
- `src/rag_agent.py`: Agente RAG (`RetrievalQA`).
- `src/prompts.py`: `PromptTemplate` de LangChain para cada rol.
- `src/agents/`: `investigator.py`, `writter.py`, `critic.py`.
- `src/orchestrator.py`: Orquestación del flujo colaborativo.
