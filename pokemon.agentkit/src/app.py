import gradio as gr
from orchestrator import Orchestrator
from style import autoresize_html

orch = Orchestrator()


def ejecutar(topic, style, goals):
    result = orch.run(topic=topic, style=style, goals=goals)
    # Map AgentState dict to the UI outputs
    return (
        result.get("raw_data", ""),
        result.get("draft_report", ""),
        result.get("critique", ""),
        result.get("draft_report", ""), # Final draft is the same as draft_report if approved
        f"Status: {result.get('final_status')}\nCritiques: {result.get('critique_count')}"
    )

with gr.Blocks() as demo:
    gr.Markdown("# 🧠 Multi-Agente con Gemini + RAG + Gradio")

    topic = gr.Textbox(label="Tema")
    style = gr.Textbox(label="Estilo", value="informativo y conciso")
    goals = gr.Textbox(label="Objetivos", value="Resumir hechos clave")

    btn = gr.Button("Ejecutar Workflow")

    out1 = gr.Textbox(label="Investigación (Investigator)", lines=16)
    out2 = gr.Textbox(label="Primer borrador (Writer)", lines=16)
    out3 = gr.Textbox(label="Crítica (Critic)", lines=12)
    out4 = gr.Textbox(label="Borrador final (Writer Revision)", lines=16)
    out5 = gr.Textbox(label="Workflow Log", lines=12)

    autoresize_html()
    

    btn.click(fn=ejecutar, inputs=[topic, style, goals], outputs=[out1, out2, out3, out4, out5])

demo.launch()
