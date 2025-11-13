import gradio as gr
import os
import logging
import time 
from pathlib import Path
import pandas as pd
import torch
from PIL import Image
from transformers import AutoProcessor, AutoModelForZeroShotImageClassification, pipeline 

# ==============================================================================
# 1. CONFIGURACIÓN Y CONSTANTES
# ==============================================================================

# --- Configuración Básica ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
POKEMON_LOGO_URL = "https://raw.githubusercontent.com/PokeAPI/media/master/logo/pokeapi_256.png"
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

# --- IDs de Modelos ---
CLIP_MODEL_ID = "openai/clip-vit-large-patch14"
ES_TO_EN_MODEL_ID = "Helsinki-NLP/opus-mt-es-en" 
VQA_MODEL_ID = "dandelin/vilt-b32-finetuned-vqa" 
EN_TO_ES_MODEL_ID = "Helsinki-NLP/opus-mt-en-es" 

# --- Variables Globales de Estado ---
POKEMON_DF = None
CANDIDATE_LABELS_NAMES = []
clip_processor, clip_model, vqa_pipeline, translator_en_es, translator_es_en = None, None, None, None, None


# ==============================================================================
# 2. FUNCIONES AUXILIARES (Utilidades y Carga de Datos)
# ==============================================================================

def safe_get_time_value(status_string):
    """Extrae el valor del tiempo de una cadena de estado (ej: 'X.XX segundos') o devuelve el error."""
    try:
        return status_string.split(': ')[1]
    except IndexError:
        return status_string

def is_factual_question(question_es):
    """Comprueba si la pregunta busca información fáctica del CSV (tipo/poderes)."""
    if not question_es:
        return False
    keywords = ["poderes", "tipo", "tipos", "habilidad", "habilidades", "evolución", "número"]
    q_lower = question_es.lower()
    return any(k in q_lower for k in keywords)


def load_pokemon_data():
    """Carga el DataFrame de Pokémon y las etiquetas candidatas para CLIP."""
    global POKEMON_DF, CANDIDATE_LABELS_NAMES
    try:
        # Asume la estructura: .../GitHub/scraping/pokemon.csv
        csv_path = Path(__file__).resolve().parent.parent / 'scraping' / 'pokemon.csv' 
        if not csv_path.exists():
            logging.error(f"¡ERROR! No se encontró el archivo CSV en {csv_path}")
            CANDIDATE_LABELS_NAMES = ["Pikachu", "Charmander", "Bulbasaur", "No es un Pokémon"] 
            POKEMON_DF = None
            return 
        
        POKEMON_DF = pd.read_csv(csv_path)
        names = [str(name) for name in POKEMON_DF['name'].dropna().unique()]
        names.append("No es un Pokémon")
        CANDIDATE_LABELS_NAMES = names
        
        logging.info(f"Cargados {len(CANDIDATE_LABELS_NAMES) - 1} nombres de Pokémon.")
    except Exception as e:
        logging.error(f"Error al cargar datos de Pokémon: {e}")
        CANDIDATE_LABELS_NAMES = ["Pikachu", "Charmander", "Bulbasaur", "No es un Pokémon"] 

def get_pokemon_types(pokemon_name):
    """Busca el tipo(s) de Pokémon en el DataFrame cargado (Información Fáctica)."""
    global POKEMON_DF
    if POKEMON_DF is None:
        return "Tipos no disponibles (CSV no cargado)."
    
    match = POKEMON_DF[POKEMON_DF['name'].str.lower() == pokemon_name.lower()]
    
    if not match.empty:
        types_str = match['types'].iloc[0]
        return types_str.replace(',', ' / ')
    else:
        return "Desconocido (No encontrado en el CSV)."


# ==============================================================================
# 3. CARGA DE MODELOS DE IA
# ==============================================================================

def load_ai_models():
    """Carga todos los modelos de Hugging Face y los asigna a las variables globales."""
    global clip_processor, clip_model, vqa_pipeline, translator_en_es, translator_es_en
    try:
        # Tarea 1: CLIP (Clasificación Cero-Disparo)
        clip_processor = AutoProcessor.from_pretrained(CLIP_MODEL_ID)
        clip_model = AutoModelForZeroShotImageClassification.from_pretrained(CLIP_MODEL_ID).to(DEVICE)

        # Tarea 3: VQA (Respuesta Visual a Preguntas)
        vqa_pipeline = pipeline(
            "visual-question-answering",
            model=VQA_MODEL_ID,
            device=0 if DEVICE == "cuda" else -1
        )
        
        # Tarea 4: Traducción EN -> ES
        translator_en_es = pipeline(
            "translation",
            model=EN_TO_ES_MODEL_ID,
            device=0 if DEVICE == "cuda" else -1
        )
        
        # Tarea 2: Traducción ES -> EN
        translator_es_en = pipeline(
            "translation",
            model=ES_TO_EN_MODEL_ID,
            device=0 if DEVICE == "cuda" else -1
        )
        logging.info(f"Modelos CLIP, VQA, y 2x Traducción cargados en {DEVICE}.")

    except Exception as e:
        logging.error(f"Error al cargar un modelo: {e}")


# ==============================================================================
# 4. FUNCIONES DE INFERENCIA DE IA (Tareas 2, 3, 4)
# ==============================================================================

def translate_es_to_en(text_es, pokemon_name=None): # <--- SE AÑADE pokemon_name
    """Tarea 2: Traduce del español al inglés, priorizando el contexto del Pokémon."""
    if not translator_es_en:
        return "Error: Translation ES->EN model not available.", "Modelo de traducción ES->EN no disponible." 
    
    # Lógica de Contexto: Si tenemos un Pokémon, lo agregamos para forzar la 3ª persona.
    if pokemon_name and ("su" in text_es.lower() or "sus" in text_es.lower()):
        # Se añade el nombre del Pokémon al inicio de la pregunta para dar contexto.
        contextual_text_es = f"{pokemon_name}, {text_es.lower()}"
    else:
        contextual_text_es = text_es
        
    start_trans_time = time.time()
    try:
        # Usamos el texto contextual si está disponible
        result = translator_es_en(contextual_text_es)
        translated_text_en = result[0]['translation_text']
        trans_time = time.time() - start_trans_time
        return translated_text_en, f"Traducción ES->EN realizada en {trans_time:.2f} segundos."
    except Exception as e:
        return f"FALLO_EN_TRADUCCION({text_es})", f"Error de traducción: Fallo durante la inferencia ({str(e)})."
        
def perform_vqa(image, question_en):
    """Tarea 3: Realiza la Respuesta Visual a Preguntas (VQA)."""
    if not vqa_pipeline:
        return "Error: VQA model not available.", "Modelo de VQA no disponible."
    start_vqa_time = time.time()
    try:
        result = vqa_pipeline(image=image, question=question_en)
        vqa_answer_en = result[0]['answer'] 
        vqa_time = time.time() - start_vqa_time
        return vqa_answer_en, f"VQA realizado en {vqa_time:.2f} segundos."
    except Exception as e:
        return "FALLO_EN_VQA", f"Error de VQA: Fallo durante la inferencia ({str(e)})."

def translate_en_to_es(text_en):
    """Tarea 4: Traduce del inglés al español."""
    if not translator_en_es:
        return "Error: Translation EN->ES model not available.", "Modelo de traducción EN->ES no disponible."
    start_trans_time = time.time()
    try:
        result = translator_en_es(text_en)
        translated_text_es = result[0]['translation_text']
        trans_time = time.time() - start_trans_time
        return translated_text_es, f"Traducción EN->ES realizada en {trans_time:.2f} segundos."
    except Exception as e:
        return f"FALLO_EN_TRADUCCION({text_en})", f"Error de traducción: Fallo durante la inferencia ({str(e)})."


# ==============================================================================
# 5. FUNCIONES DE CONTROL DE GRADIO (Flujo de la Interfaz)
# ==============================================================================

def identify_pokemon_name(image_path):
    """Paso 1: Identifica el Pokémon usando CLIP (Tarea 1)."""
    start_time = time.time()
    
    if not clip_model or not clip_processor:
        return "Error: El modelo CLIP no se cargó correctamente.", gr.update(visible=False), None 
    if image_path is None:
        return "Por favor, sube una imagen primero.", gr.update(visible=False), None
        
    try:
        image = Image.open(image_path) 
    except Exception as e:
        return f"Error al leer la imagen: {e}", gr.update(visible=False), None

    # Lógica de Clasificación CLIP
    inputs_name = clip_processor(
        text=CANDIDATE_LABELS_NAMES, images=image, return_tensors="pt",
        padding=True, truncation=True
    ).to(clip_model.device)
    
    with torch.no_grad():
        outputs_name = clip_model(**inputs_name)
    
    logits_name = outputs_name.logits_per_image[0]
    probs_name = logits_name.softmax(dim=-1).tolist()
    results_name = [{"label": label, "score": score} for label, score in zip(CANDIDATE_LABELS_NAMES, probs_name)]
    sorted_results_name = sorted(results_name, key=lambda x: x['score'], reverse=True)
    
    top_result_name = sorted_results_name[0]
    top_pokemon_name = top_result_name['label'].capitalize()
    top_confidence_name = top_result_name['score'] * 100
    factual_types = get_pokemon_types(top_pokemon_name)
    
    end_time = time.time()
    clip_time = end_time - start_time
    
    # Se añade formato Markdown para mejor visibilidad
    output_text = f"""
### ⚡ TAREA 1: CLASIFICACIÓN CERO-DISPARO (CLIP)

POKÉMON IDENTIFICADO: **{top_pokemon_name}**

---
#### DETALLES:
* Tipos Factuales (CSV): **{factual_types}**
* Confianza de la IA: **{top_confidence_name:.1f}%**
* Tiempo de Procesamiento: **{clip_time:.2f} segundos**
"""
    
    return output_text, gr.update(visible=True), (image_path, top_pokemon_name)


def answer_question(current_state, question_es):
    """Paso 2: Ejecuta la lógica de respuesta, priorizando el CSV o la cadena VQA."""
    start_total_time = time.time()
    
    if not current_state:
        return "Error: Primero debe identificar el Pokémon en el Paso 1.", ""

    image_path, pokemon_name = current_state

    if not question_es or not question_es.strip():
        return "Por favor, introduce una pregunta en español.", ""
    
    # LÓGICA DE PRIORIZACIÓN FÁCTICA (CSV)
    if is_factual_question(question_es):
        factual_answer_types = get_pokemon_types(pokemon_name)
        
        output_lines = []
        output_lines.append(f"--- PREGUNTA Y RESPUESTA (MODO FÁCTICO - CSV) ---")
        output_lines.append(f"Pregunta Original (ES): {question_es}")
        output_lines.append(f"POKÉMON IDENTIFICADO: {pokemon_name}")
        output_lines.append("\n" + ("-"*40) + "\n")
        
        output_lines.append(f"RESPUESTA FÁCTICA (CSV): ")
        
        if "tipo" in question_es.lower() or "tipos" in question_es.lower():
            output_lines.append(f"El tipo de **{pokemon_name}** es: **{factual_answer_types}**.")
        elif "poderes" in question_es.lower() or "habilidad" in question_es.lower():
            output_lines.append(f"Los poderes o tipos de **{pokemon_name}** son: **{factual_answer_types}**.")
        else:
            output_lines.append(f"Información fáctica (Tipo): {factual_answer_types}")
            
        output_lines.append(f"\nProcesado en {(time.time() - start_total_time):.2f} segundos (No se utilizó VQA).")
        
        return "\n".join(output_lines)
    
    # LÓGICA DE RESPUESTA VISUAL (VQA)
    try:
        image = Image.open(image_path)
    except Exception as e:
        return f"Error al leer la imagen almacenada: {e}", ""

    # 🚨 CAMBIO CLAVE: Se pasa el nombre del Pokémon para dar contexto al pronombre posesivo.
    question_en, trans_es_en_status = translate_es_to_en(question_es, pokemon_name)
    
    vqa_answer_en, vqa_status = perform_vqa(image, question_en)
    translated_answer_es, trans_en_es_status = translate_en_to_es(vqa_answer_en)
    end_total_time = time.time()
    total_processing_time = end_total_time - start_total_time

    output_lines = []
    output_lines.append(f"--- PREGUNTA Y RESPUESTA (VQA Y TRADUCCIÓN) ---")
    output_lines.append("\n")
    output_lines.append(f"Pregunta Original (ES): {question_es}")
    output_lines.append(f"Pregunta Traducida (EN): {question_en}")
    output_lines.append(f"Respuesta VQA (EN): {vqa_answer_en}")
    output_lines.append(f"Respuesta traducida (ES): {translated_answer_es}")
    output_lines.append("\n" + ("-"*40) + "\n")
    output_lines.append(f"TIEMPOS DE PROCESAMIENTO:")
    output_lines.append(f"Traducción ES -> EN: {safe_get_time_value(trans_es_en_status)}") 
    output_lines.append(f" VQA: {safe_get_time_value(vqa_status)}")
    output_lines.append(f"Traducción EN -> ES: {safe_get_time_value(trans_en_es_status)}")
    output_lines.append(f"Tiempo Total de Procesamiento: {total_processing_time:.2f} segundos")

    return "\n".join(output_lines)


# ==============================================================================
# 6. INICIALIZACIÓN Y EJECUCIÓN DEL SCRIPT
# ==============================================================================

if __name__ == "__main__":
    # 1. Cargar datos CSV y Etiquetas
    load_pokemon_data()
    # 2. Cargar modelos de IA
    load_ai_models()

    try:
        # Configuración de ejemplos de imagen (ruta relativa)
        examples_path = Path(__file__).resolve().parent.parent / 'embeddings' / 'chroma_db' / 'images'
        example_images = [
            str(examples_path / "1.png"), str(examples_path / "4.png"), str(examples_path / "25.png")
        ] if examples_path.exists() else []
    except Exception:
        example_images = []
        logging.warning("No se pudieron cargar las imágenes de ejemplo.")

    # 3. Construcción de la Interfaz Gradio
    with gr.Blocks(title="Poké-Identifier Interactivo", theme=gr.themes.Soft()) as demo:
        
        pokemon_state = gr.State(value=None) 

        gr.HTML(
            f'<div style="text-align: center;"><img src="{POKEMON_LOGO_URL}" alt="Pokémon Logo" style="height: 50px;"><h1>Poké-Identifier Interactivo</h1></div>'
        )
        gr.Markdown(
            "**1. Identifica (CLIP) 2. Pregunta y Responde**"
        )

        gr.Markdown("## 📦 Paso 1: Identificación del Pokémon (Tarea 1)")
        with gr.Row():
            with gr.Column(scale=1):
                image_input = gr.Image(type="filepath", label="Sube una imagen de un Pokémon")
                identify_btn = gr.Button("1. Identificar (Tarea CLIP)")
            
            with gr.Column(scale=2):
                clip_output = gr.Textbox(label="Resultado Tarea 1 (CLIP)", lines=5)
            
        if example_images:
            gr.Examples(examples=example_images, inputs=image_input, label="Imágenes de Ejemplo")
            
        # Sección 2 (Oculta hasta el Paso 1)
        with gr.Group(visible=False) as question_group: 
            gr.Markdown("## 💬 Paso 2: Pregunta y Obtén Respuesta")
            gr.Markdown("**Modo de Prioridad:** Si la pregunta es sobre el **tipo/poder**, se usa el **CSV**. Si es sobre **apariencia**, se usa **VQA**.")
            
            with gr.Row():
                question_input = gr.Textbox(label="Tu Pregunta (en español)", lines=2, placeholder="Ej: ¿De qué color son sus ojos? (VQA) o ¿Qué tipos tiene? (CSV)")
                answer_btn = gr.Button("2. Responder (CSV o VQA)")
            
            final_output = gr.Textbox(label="Respuesta de la IA/CSV", lines=15)

            # Conexión del Paso 2
            answer_btn.click(
                fn=answer_question,
                inputs=[pokemon_state, question_input],
                outputs=final_output
            )

        # Conexión del Paso 1
        identify_btn.click(
            fn=identify_pokemon_name, 
            inputs=image_input, 
            outputs=[clip_output, question_group, pokemon_state] 
        )

    # 4. Lanzamiento de la App
    allowed_paths = []
    if example_images:
        allowed_paths.append(str(examples_path))
    allowed_paths.append(str(Path(__file__).resolve().parent.parent)) 

    demo.launch(allowed_paths=allowed_paths)