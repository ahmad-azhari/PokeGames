from typing import Dict, Any
import google.generativeai as genai
from agents.prompts import INVESTIGATOR_PROMPT
from rag_agent import RAGAgent
from tools import gemini_tools


class Investigator:
    def __init__(self, rag: RAGAgent):
        self.rag = rag
        model_name = self.rag.model.model_name
        self.model = genai.GenerativeModel(
            model_name=model_name,
            tools=gemini_tools,
        )

    def research(self, topic: str, goals: str) -> Dict[str, Any]:
        # Obtener contexto del RAG (Lógica lineal, no Tool)
        question = f"{topic}. {goals}"
        rag_out = self.rag.ask(question)
        findings_text = rag_out.get("answer", "")

        # Preparar el Prompt
        messages = INVESTIGATOR_PROMPT.format_messages(
            topic=topic, goals=goals, findings=findings_text
        )
        prompt_text = "\n\n".join([m.content if hasattr(m, "content") else str(m) for m in messages])

        # Añadir instrucción de uso de tool al prompt (Para guiar la decisión)
        filename = f"notes_{topic.replace(' ', '_').lower()}.md"
        prompt_with_tool_instruction = (
            f"{prompt_text}\n\n"
            "INSTRUCCIÓN DE TOOL: Una vez que termines de sintetizar las notas, "
            "DEBES llamar a la herramienta 'save_text_to_file' con el contenido final de las notas "
            f"y el nombre de archivo '{filename}'. Luego, devuelve las notas al orquestador."
        )

        # 4. Ejecución con Automatic Function Calling (MODIFICADO)
        # Usamos start_chat para manejar el ciclo de Decisión->Ejecución->Respuesta
        chat = self.model.start_chat(enable_automatic_function_calling=True)

        # Lista para guardar los mensajes del chat (incluyendo Tool Calls)
        tool_log_messages = []

        try:
            # Enviamos el prompt al modelo con las tools activas
            resp = chat.send_message(prompt_with_tool_instruction)
            notes = getattr(resp, "text", str(resp))

            # Capturar el historial del chat después de la ejecución de la Tool
            for message in getattr(chat, "get_history", lambda: [])():
                if getattr(message, "parts", None):
                    tool_log_messages.append(message)

        except Exception as e:
            # Captura de errores de la Tool o API
            print(f"Error durante la ejecución de la tool o generación: {e}")
            notes = "Error: La investigación falló o la herramienta no se pudo usar."

        return {"notes": notes, "sources": rag_out.get("sources", []), "tool_messages": tool_log_messages}