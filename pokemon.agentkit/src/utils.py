# src/utils.py
import re
import json
from typing import Optional, Any

def extract_json_from_text(text: str) -> Optional[str]:
    """
    Extrae el primer bloque JSON válido de un texto largo.
    Busca el primer '{' o '[' y luego intenta cerrar el bloque con una búsqueda balanceada sencilla.
    Devuelve el texto JSON (string) o None.
    """
    # buscar inicio del JSON (lista o dict)
    start = None
    for i, ch in enumerate(text):
        if ch in ['{', '[']:
            start = i
            break
    if start is None:
        return None

    # Intento simple: buscar el bloque que va desde start hasta el último '}' o ']'
    # Mejor intentar varios cierres y parsear.
    for end in range(len(text), start, -1):
        candidate = text[start:end]
        try:
            parsed = json.loads(candidate)
            # si parsea, devolvemos el bloque original limpio
            return candidate
        except Exception:
            continue
    return None

def safe_json_load(text: str) -> Any:
    """
    Intenta convertir un texto (posiblemente con comentario) en JSON.
    Usa extract_json_from_text y json.loads y devuelve el objeto o lanza un ValueError.
    """
    # primer intento directo
    try:
        return json.loads(text)
    except Exception:
        pass
    # intentar extraer bloque JSON
    js = extract_json_from_text(text)
    if js:
        try:
            return json.loads(js)
        except Exception as e:
            raise ValueError(f"JSON parsing failed after extraction: {e}")
    raise ValueError("No JSON found in text.")
