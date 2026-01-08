import os
import re
import requests
from langchain_core.tools import tool
from gtts import gTTS

@tool
def process_and_translate_stats(raw_text: str) -> str:
    """Traduce terminos de Pokemon al español y calcula promedios."""
    translations = {
        "HP": "Puntos de Vida", "Atk": "Ataque", "Def": "Defensa",
        "SpA": "Ataque Especial", "SpD": "Defensa Especial", "Spe": "Velocidad"
    }
    numbers = re.findall(r'\d+', raw_text)
    nums = [int(n) for n in numbers if 10 <= int(n) <= 255]
    avg_text = f"Promedio base: {sum(nums)/len(nums):.2f}" if nums else ""
    translated = raw_text
    for eng, esp in translations.items():
        translated = re.sub(rf'\b{eng}\b', esp, translated)
    return f"{translated}\n\nAnalisis: {avg_text}"

@tool
def download_pokemon_image(pokemon_name: str) -> str:
    """Descarga la imagen oficial del Pokemon y devuelve la ruta local del archivo."""
    os.makedirs("outputs", exist_ok=True)
    name = pokemon_name.lower().strip()
    url = f"https://img.pokemondb.net/artwork/large/{name}.jpg"
    path = f"outputs/{name}.jpg"
    try:
        response = requests.get(url, timeout=10)
        if response.status_code == 200:
            with open(path, "wb") as f:
                f.write(response.content)
            return path
    except Exception:
        pass
    return "" 

@tool
def save_pokemon_markdown(pokemon: str, content: str) -> str:
    """Guarda el informe en formato Markdown."""
    os.makedirs("outputs", exist_ok=True)
    path = f"outputs/{pokemon.lower()}_report.md"
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    return path

@tool
def generate_audio_briefing(pokemon: str, text: str) -> str:
    """Genera un archivo de audio MP3 en español."""
    os.makedirs("outputs", exist_ok=True)
    clean_text = text.replace("#", "").replace("*", "").replace(":", ".")
    tts = gTTS(text=clean_text[:500], lang='es')
    path = f"outputs/{pokemon.lower()}.mp3"
    tts.save(path)
    return path