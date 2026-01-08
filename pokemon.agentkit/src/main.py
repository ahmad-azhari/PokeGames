import os
from pathlib import Path

import gradio as gr
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import END, START, StateGraph

from poke_agents import make_nodes
from runtime import (
    configure_asyncio_exception_handler,
    configure_logging,
    configure_windows_asyncio,
)
from state import PokeState

PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUTPUTS_DIR = PROJECT_ROOT / "outputs"
OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

# Cargar .env desde la raíz del proyecto aunque el CWD sea /src
load_dotenv(PROJECT_ROOT / ".env")

configure_windows_asyncio()
configure_logging()
configure_asyncio_exception_handler()

api_key = os.getenv("GOOGLE_API_KEY")
if not api_key:
    raise RuntimeError(
        "Falta GOOGLE_API_KEY en el entorno/.env. Este proyecto requiere LLM (Gemini) siempre."
    )

llm = ChatGoogleGenerativeAI(
    model="gemini-1.5-flash",
    google_api_key=api_key,
    convert_system_message_to_human=True,
    temperature=0.2,
    max_tokens=900,
    request_timeout=45,
    retries=1,
)


(
    researcher_node,
    writer_node,
    reviewer_node,
    bump_retry_and_refine_query,
    publish_node,
) = make_nodes(llm)

builder = StateGraph(PokeState)
builder.add_node("investigador", researcher_node)
builder.add_node("redactor", writer_node)
builder.add_node("revisor", reviewer_node)
builder.add_node("refinar", bump_retry_and_refine_query)
builder.add_node("publicar", publish_node)
builder.add_edge(START, "investigador")
builder.add_edge("investigador", "redactor")
builder.add_edge("redactor", "revisor")
builder.add_edge("refinar", "investigador")
builder.add_edge("publicar", END)
builder.add_conditional_edges(
    "revisor",
    lambda s: (
        "publicar"
        if s.get("is_approved")
        else (
            "refinar"
            if int(s.get("retry_count") or 0) < int(s.get("max_retries") or 1)
            else END
        )
    ),
)
graph = builder.compile()

def run_app(pokemon):
    result = graph.invoke(
        {
            "pokemon_name": pokemon,
            "query": pokemon,
            "retry_count": 0,
            "max_retries": 2,
            "raw_data": "",
            "summary": "",
            "key_facts": [],
            "stats_analysis": "",
            "report": "",
            "is_approved": False,
            "revision_feedback": "",
            "image_path": "",
            "audio_path": "",
            "report_path": "",
            "messages": [],
        }
    )
    logs_list = []
    for m in result.get("messages", []):
        logs_list.append(m if isinstance(m, str) else getattr(m, 'content', str(m)))
    logs = "\n\n".join(logs_list)
    approved = bool(result.get("is_approved"))
    feedback = (result.get("revision_feedback") or "").strip()
    if not approved:
        rejected_md = "## ❌ Informe rechazado\n"
        if feedback:
            rejected_md += f"\n**Feedback del revisor:** {feedback}\n"
        rejected_md += "\n**No se han generado archivos finales** (MD/JPG/MP3) porque el revisor no aprobó.\n"
        rejected_md += "\n### Último borrador\n\n" + (result.get("report", "") or "")
        return logs, rejected_md, None, None

    audio_path = result.get("audio_path") or None
    image_path = result.get("image_path") or None
    return logs, result.get("report", ""), audio_path, image_path

CSS = """
#logs_box textarea { resize: vertical; min-height: 220px; }
#report_box { resize: vertical; overflow: auto; min-height: 320px; max-height: 75vh; }
"""

with gr.Blocks() as demo:
    gr.Markdown("# 🏭 PokeAgent Factory: Producción de Archivos Reales")
    with gr.Row():
        with gr.Column(scale=1):
            in_txt = gr.Textbox(label="Pokemon")
            btn = gr.Button("🚀 Generar Pack de Datos", variant="primary")
            img_out = gr.Image(label="Imagen Local (JPG)")
            aud_out = gr.Audio(label="Audio Local (MP3)")
        with gr.Column(scale=2):
            with gr.Tabs():
                with gr.Tab("Logs de Agentes"):
                    log_out = gr.TextArea(label="Logs", interactive=False, elem_id="logs_box")
                with gr.Tab("Informe"):
                    rep_out = gr.Markdown(label="Informe Final", elem_id="report_box")
    btn.click(run_app, inputs=in_txt, outputs=[log_out, rep_out, aud_out, img_out])

if __name__ == "__main__":
    demo.queue(max_size=16)
    demo.launch(theme=gr.themes.Soft(), allowed_paths=[str(OUTPUTS_DIR)], css=CSS)