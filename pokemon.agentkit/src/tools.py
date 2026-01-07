import os
from agents import function_tool
import json
from typing import Optional
import re

@function_tool
def save_text_to_file(filename: str, content: str) -> str:
    """
    Guarda texto (reportes, notas, borradores) en un archivo local dentro de la carpeta 'outputs'.
    Útil para persistir el trabajo del agente escritor.
    
    Args:
        filename (str): Nombre del archivo (ej: 'informe_pikach u.md').
        content (str): El contenido de texto a guardar.
    """
    output_dir = "outputs"
    os.makedirs(output_dir, exist_ok=True)
    
    file_path = os.path.join(output_dir, filename)
    try:
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content)
        return f"ÉXITO: Archivo guardado correctamente en {file_path}"
    except Exception as e:
        return f"ERROR: No se pudo guardar el archivo. Detalle: {str(e)}"


@function_tool
def count_words(text: str) -> str:
    """
    Cuenta el número exacto de palabras en un texto, ignorando espacios en blanco extra.
    Útil para que el Crítico verifique si un borrador cumple con los requisitos de longitud mínima.
    
    Args:
        text (str): El texto cuya longitud se desea verificar.
    """
    if not text:
        return "El texto está vacío (0 palabras)."
    
    words = text.split()
    count = len(words)
    return f"Conteo de palabras: {count} palabras."

@function_tool
def normalize_text(text: str) -> str:
    """
    Normaliza el texto de entrada: convierte a minúsculas, elimina espacios extra, 
    y elimina tildes/acentos.
    Útil para estandarizar nombres o consultas de Pokémon antes de una búsqueda.
    
    Args:
        text (str): La cadena de texto a normalizar.
    """
    if not text:
        return ""
    
    normalized = text.lower().strip()
    
    replacements = {
        'á': 'a', 'é': 'e', 'í': 'i', 'ó': 'o', 'ú': 'u',
        'Á': 'a', 'É': 'e', 'Í': 'i', 'Ó': 'o', 'Ú': 'u',
        'ñ': 'n', 'Ñ': 'n',
    }
    for original, replacement in replacements.items():
        normalized = normalized.replace(original, replacement)
        
    return normalized

@function_tool
def calculate_stats_average(text: str) -> str:
    """
    Analiza el texto en busca de estadísticas de Pokémon (HP, Atk, Def, etc.)
    y calcula el promedio.
    
    Args:
        text (str): Texto que contiene las estadísticas (ej: "Stats: HP 45, Atk 49...").
    """
    if not text:
        return "No hay texto para analizar."

    # Patrón para encontrar "StatName Value" (ej: HP 45)
    # Busca palabras clave comunes de stats seguidas de números
    pattern = r"(?:HP|Atk|Def|SpA|SpD|Spe|Speed|Attack|Defense)\s+(\d+)"
    matches = re.findall(pattern, text, re.IGNORECASE)
    
    if not matches:
        return "No se encontraron estadísticas numéricas en el texto proporcionado."
    
    values = [int(v) for v in matches]
    avg = sum(values) / len(values)
    
    return (f"Análisis de Estadísticas:\n"
            f"- Valores encontrados: {values}\n"
            f"- Total Stats: {sum(values)}\n"
            f"- Promedio: {avg:.2f}")