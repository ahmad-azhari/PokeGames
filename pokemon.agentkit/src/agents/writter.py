from typing import Optional, Any
import re

from agents.prompts import WRITER_PROMPT

# Intentar soporte a Gemini (genai)
try:
    import google.generativeai as genai
except Exception:
    genai = None

class Writter:
    """
    Wrapper minimal para la capa de redacción usada por orchestrator.
    Métodos esperados: draft(topic, style, research_notes) y revise(topic, style, draft, critique).
    Soporta únicamente cliente Gemini (genai.GenerativeModel).
    """

    def __init__(self, client: Optional[Any] = None):
        # client debe ser el objeto gemini (genai.GenerativeModel) pasado por Orchestrator.
        self.client = client

    def _render_prompt(self, **kwargs) -> str:
        try:
            return WRITER_PROMPT.format(**kwargs)
        except Exception:
            # fallback simple si el template no coincide: concatena campos
            parts = []
            for k, v in kwargs.items():
                parts.append(f"{k}: {v}")
            return "\n\n".join(parts)

    def _call_model(self, prompt: str) -> str:
        if self.client is None:
            raise RuntimeError("No model client available for Writter (provide Gemini client).")

        # Gemini (genai) style
        if genai is not None and hasattr(self.client, "generate_content"):
            try:
                resp = self.client.generate_content(prompt)
                # genai response puede exponer texto en distintos atributos
                text = getattr(resp, "text", None)
                if not text and hasattr(resp, "candidates"):
                    cand = resp.candidates[0] if resp.candidates else None
                    text = getattr(cand, "content", getattr(cand, "text", None)) if cand else None
                return text or str(resp)
            except Exception:
                pass

        # Último recurso: intentar llamar al cliente como función
        try:
            out = self.client(prompt)
            if isinstance(out, str):
                return out
            if hasattr(out, "text"):
                return out.text
            if hasattr(out, "generations"):
                try:
                    return out.generations[0][0].text
                except Exception:
                    pass
            return str(out)
        except Exception as e:
            raise RuntimeError(f"Fallo al invocar el modelo desde Writter: {e}")

    def draft(self, topic: str, style: str, research_notes: str) -> str:
        prompt = self._render_prompt(topic=topic, style=style, research_notes=research_notes)
        return self._call_model(prompt)

    def revise(self, topic: str, style: str, draft: str, critique: str) -> str:
        # Construir prompt que fuerce salida en un bloque y sin explicaciones (instrucciones en español)
        base = self._render_prompt(topic=topic, style=style, draft=draft, critique=critique)
        prompt = (
            f"{base}\n\n"
            "INSTRUCCIONES PARA EL MODELO:\n"
            "- Revisa el BORRADOR según la CRÍTICA.\n"
            "- DEVUELVE SOLO EL TEXTO DEL BORRADOR REVISADO.\n"
            "- NO incluyas explicaciones, disculpas, confirmaciones ni meta-comentarios.\n"
            "- Rodea el borrador revisado con marcadores: <<<REVISADO>>> al inicio y <<<FIN>>> al final.\n"
            "\nResponde únicamente con los marcadores y el texto revisado entre ellos."
        )

        resp_text = self._call_model(prompt) or ""

        # Extraer contenido entre marcadores en español
        m = re.search(r"<<<REVISADO>>>(.*?)<<<FIN>>>", resp_text, flags=re.S | re.I)
        if m:
            revised = m.group(1).strip()
            return revised

        # Fallback: eliminar saludos/agradecimientos comunes al inicio y devolver el resto
        cleaned = re.sub(
            r"^\s*(Gracias(?: por)?[^\n]*[\.\!]?|¡Excelente revisión!.*?[\.\!]|Thank you[^\n]*[\.\!]?|I appreciate[^\n]*[\.\!]?)(\s+)",
            "",
            resp_text.strip(),
            flags=re.I | re.S,
        )
        # Intentar encontrar secciones marcadas alternativas
        m2 = re.search(r"(?:---\s*REVISADO\s*---|REVISADO:)(.*)", cleaned, flags=re.S | re.I)
        if m2:
            return m2.group(1).strip()

        # Último recurso: devolver todo el texto limpio
        return cleaned