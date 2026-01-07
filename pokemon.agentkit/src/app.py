import gradio as gr
from orchestrator import Orchestrator
from style import autoresize_html

orch = Orchestrator()


def ejecutar(topic):
    # El método run del nuevo orquestador solo requiere el tema
    result = orch.run(topic=topic)
    
    # Crear una cadena de registro para el estado y el proceso de revisión
    log_message = (
        f"Estado Final: {result.get('final_status', 'DESCONOCIDO')}\n"
        f"Conteo de Críticas: {result.get('critique_count', 0)}\n\n"
        f"Última Crítica:\n{result.get('critique', 'No hay crítica disponible.')}"
    )

    # El informe final es el último 'draft_report' en el estado
    final_report = result.get("draft_report", "La generación del informe falló o no se produjo.")

    return (
        final_report,
        result.get("raw_data", "No se recuperaron datos crudos."),
        log_message
    )

with gr.Blocks() as demo:
    gr.Markdown("# 🤖 Generador de Informes Pokémon (LangGraph)")
    gr.Markdown("Ingresa un nombre de Pokémon para generar un informe detallado usando un flujo de trabajo multi-agente.")

    with gr.Row():
        topic = gr.Textbox(label="Nombre del Pokémon", placeholder="ej., Pikachu")
        btn = gr.Button("Generar Informe")

    final_report_output = gr.Textbox(label="Informe Final (Nodos Analista y Publicador)", lines=20, interactive=False)

    with gr.Accordion("Detalles del Flujo de Trabajo", open=False):
        raw_data_output = gr.Textbox(label="Datos Recuperados (Nodo Investigador)", lines=15)
        review_log_output = gr.Textbox(label="Registro de Revisión y Estado (Nodo Revisor)", lines=10)

    autoresize_html()
    
    btn.click(
        fn=ejecutar, 
        inputs=[topic], 
        outputs=[final_report_output, raw_data_output, review_log_output]
    )

demo.launch()
