from typing import Optional, Any

from prompts import WRITER_PROMPT

# Intentar soporte a distintos clientes (Gemini genai o OpenAI SDK)
try:
    import google.generativeai as genai
except Exception:
    genai = None

try:
    from openai import OpenAI
except Exception:
    OpenAI = None


class Writter:
    """
    Wrapper minimal para la capa de redacción usada por orchestrator.
    Métodos esperados: draft(topic, style, research_notes) y revise(topic, style, draft, critique).
    Acepta un cliente tipo Gemini (genai.GenerativeModel) o un cliente OpenAI().
    """

    def __init__(self, client: Optional[Any] = None):
        # client puede ser el objeto gemini (genai.GenerativeModel) pasado por Orchestrator,
        # o None -> se intentará usar OpenAI() si está disponible.
        if client is None and OpenAI is not None:
            try:
                client = OpenAI()
            except Exception:
                client = None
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
            raise RuntimeError("No model client available for Writter (provide Gemini client or install OpenAI).")

        # Gemini (genai) style
        if genai is not None and hasattr(self.client, "generate_content"):
            try:
                resp = self.client.generate_content(prompt)
                # genai response puede exponer texto en distintos atributos
                text = getattr(resp, "text", None)
                if not text and hasattr(resp, "candidates"):
                    # candidate-based responses
                    cand = resp.candidates[0] if resp.candidates else None
                    text = getattr(cand, "content", getattr(cand, "text", None)) if cand else None
                return text or str(resp)
            except Exception:
                pass

        # OpenAI SDK style (openai.OpenAI)
        if OpenAI is not None and isinstance(self.client, OpenAI) or hasattr(self.client, "chat"):
            try:
                resp = self.client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=[{"role": "user", "content": prompt}],
                )
                return resp.choices[0].message.content
            except Exception:
                # algunos wrappers devuelven directamente string
                try:
                    out = self.client(prompt)
                    if isinstance(out, str):
                        return out
                    if hasattr(out, "text"):
                        return out.text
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
        prompt = self._render_prompt(topic=topic, style=style, draft=draft, critique=critique)
        return self._call_model(prompt)