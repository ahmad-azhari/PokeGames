import os
from typing import List

def save_text_to_file(filename: str, content: str) -> str:
    """
    Guarda el contenido de un reporte o notas en un archivo local en la carpeta 'outputs'.
    
    Args:
        filename (str): El nombre del archivo (ej: 'investigacion_charizard.txt').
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


def calculate_average_stat(stats_list: List[int]) -> float:
    """
    Calcula el promedio de una lista de estadísticas numéricas (ej. base stats de Pokémon).
    Útil para determinar el poder o el balance numérico.
    
    Args:
        stats_list (List[int]): Lista de números enteros positivos (ej: [90, 100, 80]).
    """
    print(f"\n>>> 🛠️ TOOL EJECUTADA: Calculando promedio para la lista de {len(stats_list)} números. <<<") 
    
    if not stats_list:
        return 0.0
    return sum(stats_list) / len(stats_list)

# Lista de Tools que se inyectarán en los agentes que usan Gemini
gemini_tools = [save_text_to_file, calculate_average_stat]