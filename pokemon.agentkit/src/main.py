import os
import asyncio
from dotenv import load_dotenv
import gradio as gr
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import StateGraph, START, END
from state import PokeState
from tools import (
    process_and_translate_stats, 
    download_pokemon_image, 
    save_pokemon_markdown, 
    generate_audio_briefing
)
from rag_agent import RAGAgent

load_dotenv()

llm = ChatGoogleGenerativeAI(
    model="gemini-2.5-flash", 
    google_api_key=os.getenv("GOOGLE_API_KEY"),
    convert_system_message_to_human=True
)
rag_tool = RAGAgent()

def researcher_node(state: PokeState):
    pokemon = state["pokemon_name"]
    search_res = asyncio.run(rag_tool.ask(pokemon))
    data_raw = search_res.get("answer", "Sin datos.")
    data_processed = process_and_translate_stats.invoke(data_raw)
    log = f"🔍 [INVESTIGADOR]: Datos procesados y traducidos."
    return {"raw_data": data_processed, "messages": [log]}

def writer_node(state: PokeState):
    pokemon = state["pokemon_name"]
    image_path = download_pokemon_image.invoke(pokemon)
    
    prompt = f"Eres un Profesor Pokemon. Redacta un informe de {pokemon} usando: {state['raw_data']}."
    try:
        reporte = llm.invoke(prompt).content
    except Exception:
        reporte = f"# Informe: {pokemon}\n\n{state['raw_data']}"
    
    save_pokemon_markdown.invoke({"pokemon": pokemon, "content": reporte})
    generate_audio_briefing.invoke({"pokemon": pokemon, "text": reporte})
    
    log = f"✍️ [REDACTOR]: Informe y archivos locales (JPG, MP3, MD) generados."
    return {"report": reporte, "file_path": image_path, "messages": [log]}

def reviewer_node(state: PokeState):
    content = state.get("report", "")
    approved = len(content) > 100
    log = f"⚖️ [REVISOR]: Control de calidad finalizado."
    return {"is_approved": approved, "messages": [log]}

builder = StateGraph(PokeState)
builder.add_node("investigador", researcher_node)
builder.add_node("redactor", writer_node)
builder.add_node("revisor", reviewer_node)
builder.add_edge(START, "investigador")
builder.add_edge("investigador", "redactor")
builder.add_edge("redactor", "revisor")
builder.add_conditional_edges("revisor", lambda x: END if x["is_approved"] else "redactor")
graph = builder.compile()

def run_app(pokemon):
    result = graph.invoke({"pokemon_name": pokemon, "messages": []})
    logs_list = []
    for m in result.get("messages", []):
        logs_list.append(m if isinstance(m, str) else getattr(m, 'content', str(m)))
    logs = "\n\n".join(logs_list)
    return logs, result.get("report", ""), f"outputs/{pokemon.lower()}.mp3", result.get("file_path", "")

with gr.Blocks(theme=gr.themes.Soft()) as demo:
    gr.Markdown("# 🏭 PokeAgent Factory: Producción de Archivos Reales")
    with gr.Row():
        with gr.Column(scale=1):
            in_txt = gr.Textbox(label="Pokemon")
            btn = gr.Button("🚀 Generar Pack de Datos", variant="primary")
            img_out = gr.Image(label="Imagen Local (JPG)")
            aud_out = gr.Audio(label="Audio Local (MP3)")
        with gr.Column(scale=2):
            log_out = gr.TextArea(label="Logs de Agentes", interactive=False)
            rep_out = gr.Markdown(label="Informe Final")
    btn.click(run_app, inputs=in_txt, outputs=[log_out, rep_out, aud_out, img_out])

if __name__ == "__main__":
    demo.launch()