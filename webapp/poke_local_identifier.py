import gradio as gr
import os
import logging
from dotenv import load_dotenv
from pathlib import Path
import pandas as pd

# --- Importamos las librerías locales ---
import torch
from PIL import Image
from transformers import AutoProcessor, AutoModelForZeroShotImageClassification

# --- 1. CONFIGURACIÓN INICIAL ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
POKEMON_LOGO_URL = "https://raw.githubusercontent.com/PokeAPI/media/master/logo/pokeapi_256.png"

# --- 2. LÓGICA DE IDENTIFICACIÓN (¡LOCAL!) ---
MODEL_ID = "openai/clip-vit-large-patch14"

# --- Cargamos la lista COMPLETA desde el CSV ---
def load_pokemon_names_from_csv():
    try:
        csv_path = Path(__file__).resolve().parent.parent / 'scraping' / 'pokemon.csv'
        if not csv_path.exists():
            logging.error(f"¡ERROR! No se encontró el archivo en {csv_path}")
            return ["Pikachu", "Charmander", "Bulbasaur", "No es un Pokémon"] # Fallback

        df = pd.read_csv(csv_path)
        names = [str(name) for name in df['name'].dropna().unique()]
        names.append("No es un Pokémon")
        logging.info(f"Cargados {len(names) - 1} nombres de Pokémon desde {csv_path}")
        return names
    except Exception as e:
        logging.error(f"Error al leer el CSV: {e}")
        return ["Pikachu", "Charmander", "Bulbasaur", "No es un Pokémon"] # Fallback

CANDIDATE_LABELS = load_pokemon_names_from_csv()
# -----------------------

# --- Cargamos el modelo CLIP en la memoria ---
try:
    logging.info(f"Cargando modelo '{MODEL_ID}' localmente...")
    device = "cuda" if torch.cuda.is_available() else "cpu"
    logging.info(f"Usando dispositivo: {device}")
    processor = AutoProcessor.from_pretrained(MODEL_ID)
    model = AutoModelForZeroShotImageClassification.from_pretrained(MODEL_ID).to(device)
    logging.info("¡Modelo CLIP cargado con éxito!")
except Exception as e:
    logging.error(f"No se pudo cargar el modelo local: {e}")
    processor = None
    model = None

def identify_pokemon(image_path, top_n=3):
    if not model or not processor:
        return "Error: El modelo de IA local no pudo cargarse al inicio."
    if image_path is None:
        logging.warning("No se ha subido ninguna imagen.")
        return "Por favor, sube una imagen primero."
    try:
        logging.info(f"Procesando imagen localmente con CLIP: {image_path}")
        image = Image.open(image_path)
    except Exception as e:
        logging.error(f"Error al procesar la imagen: {e}")
        return f"Error al leer la imagen. Detalle: {e}"
    try:
        inputs = processor(
            text=CANDIDATE_LABELS, images=image, return_tensors="pt",
            padding=True, truncation=True
        ).to(model.device)
        with torch.no_grad():
            outputs = model(**inputs)
        logits = outputs.logits_per_image[0]
        probs = logits.softmax(dim=-1).tolist()
        results = [{"label": label, "score": score} for label, score in zip(CANDIDATE_LABELS, probs)]
        sorted_results = sorted(results, key=lambda x: x['score'], reverse=True)
        logging.info(f"Top {top_n} resultados de la IA local (CLIP): {sorted_results[:top_n]}")
        output_lines = []
        for i, res in enumerate(sorted_results[:top_n]):
            pokemon_name = res['label']
            confidence = res['score'] * 100
            if i == 0 and (confidence < 10 or pokemon_name == "No es un Pokémon"):
                logging.warning(f"Confianza general muy baja ({confidence:.1f}%), probablemente no sea un Pokémon de la lista.")
                return "No parece ser un Pokémon conocido."
            output_lines.append(f"{i+1}. **{pokemon_name.capitalize()}** ({confidence:.1f}%)")
        return "\n".join(output_lines)
    except Exception as e:
        logging.error(f"Error durante la inferencia local con CLIP: {e}")
        return f"Hubo un problema al procesar la imagen localmente: {e}"

# --- 3. CREACIÓN DE LA INTERFAZ CON GRADIO ---

if __name__ == "__main__":

    # --- ¡CAMBIO 1! Eliminamos el bloque custom_css ---

    # --- CSS Mínimo para el output ---
   # --- CSS Mínimo para el output ---
  # --- CSS Mínimo para el output ---
    minimal_css = """
    /* Container styling */
    #output_text {
        background-color: #FFFFFF !important; /* White background */
        border-radius: 8px;
        padding: 15px !important;
    }
    /* Force ALL text elements inside the container to be dark */
    #output_text * { /* Target ALL descendants */
        font-size: 18px !important;
        text-align: center !important;
        color: #333 !important; /* Force dark gray color */
        font-weight: 500 !important;
        line-height: 1.6 !important;
    }
    """

    try:
        examples_path = Path(__file__).resolve().parent.parent / 'embeddings' / 'chroma_db' / 'images'
        example_images = [
            str(examples_path / "1.png"), str(examples_path / "4.png"), str(examples_path / "25.png")
        ] if examples_path.exists() else []
    except Exception:
        example_images = []
        logging.warning("No se pudieron cargar las imágenes de ejemplo.")

    # --- ¡CAMBIO 2! Usamos css=minimal_css ---
    with gr.Blocks(css=minimal_css, title="Poké-Identifier (Local)", theme=gr.themes.Soft()) as demo:
        gr.HTML(
            f'<div id="title_container"><img id="pokemon_logo" src="{POKEMON_LOGO_URL}" alt="Pokémon Logo"><h1>Poké-Identifier 📸 (Versión Local)</h1></div>'
        )
        gr.Markdown(
            "¿Quién es ese Pokémon? Sube una imagen y la IA te dirá los **3 más probables**."
        )
        with gr.Row():
            image_input = gr.Image(type="filepath", label="Sube una imagen de un Pokémon")
            # Apuntamos al ID correcto para el CSS
            text_output = gr.Markdown(elem_id="output_text")
        submit_btn = gr.Button("Identificar")
        if example_images:
            gr.Examples(examples=example_images, inputs=image_input, label="Imágenes de Ejemplo")

        submit_btn.click(fn=identify_pokemon, inputs=image_input, outputs=text_output)

    allowed_paths = []
    if example_images:
        allowed_paths.append(str(examples_path))

    print("Lanzando Poké-Identifier en Gradio (¡Versión LOCAL FINAL!)...")
    demo.launch(allowed_paths=allowed_paths)