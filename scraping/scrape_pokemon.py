from playwright.sync_api import sync_playwright
import pandas as pd
import requests
import unicodedata
import re
import os
import glob

GEN_RANGES = [
    (1, 151, 1),
    (152, 251, 2),
    (252, 386, 3),
    (387, 493, 4),
    (494, 649, 5),
    (650, 721, 6),
    (722, 809, 7),
    (810, 898, 8),
    (899, 1025, 9)
]

SMOGON_URL = "https://www.smogon.com/stats/2025-09/gen9nationaldexubers-0.txt"  # ajusta si necesitas otro mes/archivo


def get_generation(number: int) -> int:
    for start, end, gen_num in GEN_RANGES:
        if start <= number <= end:
            return gen_num
    return 0


def normalize_name(name: str) -> str:
    s = (name or "").lower().strip()
    s = s.replace(" ", "-").replace(".", "").replace("'", "").replace("(", "").replace(")", "")
    s = ''.join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")
    special = {
        "indeedee-f": "indeedee-female",
        "indeedee": "indeedee-male",
        "lycanroc": "lycanroc-midday",
        "mimikyu": "mimikyu-disguised",
        "shaymin": "shaymin-land",
        "urshifu-single-strike": "urshifu",
        "nidoran♀": "nidoranF",
        "nidoran♂": "nidoranM"
        # añade más si hace falta
    }

    return special.get(s, s)


def load_smogon_usage(url: str) -> dict:
    """Devuelve dict {normalized_name: usage_pct}"""
    try:
        r = requests.get(url, timeout=15)
        r.raise_for_status()
    except Exception:
        return {}
    lines = r.text.strip().splitlines()
    mapping = {}
    for line in lines:
        if "|" not in line or "Rank" in line:
            continue
        parts = [p.strip() for p in line.split("|") if p.strip()]
        if len(parts) >= 3:
            name = parts[1]
            try:
                usage_pct = float(parts[2].replace("%", ""))
            except Exception:
                usage_pct = None
            if usage_pct is not None:
                mapping[normalize_name(name)] = usage_pct
                mapping[name.lower()] = usage_pct  # fallback
    return mapping


def scrape_pokemon():
    img_dir = "scraping/images"
    if not os.path.exists(img_dir):
        os.makedirs(img_dir)
    # Borrar imágenes existentes antes de descargar
    for img_file in glob.glob(f"{img_dir}/*.png"):
        try:
            os.remove(img_file)
        except Exception:
            pass

    # Cargar uso de Smogon
    print("📥 Cargando porcentajes de uso desde Smogon...")
    smogon_map = load_smogon_usage(SMOGON_URL)
    print(f"📊 Entradas de Smogon cargadas: {len(smogon_map)}")

    # Pokémon baneados con porcentaje "imaginario"
    banned_pokemon = {
        "Calyrex-Shadow": 25.0,
        "Koraidon": 20.0,
        "Miraidon": 18.0,
        "Xerneas": 15.0,
        "Shedinja": 1.0
    }
    # normalizar claves de banned
    banned_map = {normalize_name(k): v for k, v in banned_pokemon.items()}

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        url = "https://pokemondb.net/pokedex/national"
        page.goto(url)
        print("🕵️ Scrapeando Pokédex completa...")
        cards = page.locator("div.infocard").all()
        data = []
        for card in cards:
            try:
                # Extraer número
                number_elem = card.locator("small").first
                number = number_elem.inner_text().strip().replace("#", "") if number_elem.count() > 0 else ""
                if not number or not number.isdigit():
                    continue
                num_int = int(number)
                # Extraer nombre
                name_elem = card.locator("a.ent-name")
                name = name_elem.first.inner_text().strip() if name_elem.count() > 0 else ""
                if not name:
                    continue
                # Extraer tipos
                type_anchors = card.locator("a[href^='/type/']")
                types = [type_anchors.nth(i).inner_text().strip().upper() for i in range(type_anchors.count())]
                types_str = ', '.join(types)
                # Extraer generación usando get_generation
                generation = get_generation(num_int)
                # Extraer imagen SOLO de pokemondb.net/pokedex/national
                img_elem = card.locator("img").first
                img_url = img_elem.get_attribute("src") if img_elem.count() > 0 else None
                if img_url:
                    if img_url.startswith("/"):
                        img_url = f"https://pokemondb.net{img_url}"
                    # Limpiar nombre para archivo
                    clean_name = re.sub(r"[♀♂'.:/]", "", name.lower())
                    clean_name = re.sub(r"\(.*?\)", "", clean_name)
                    clean_name = clean_name.replace(" ", "_").replace("/", "-")
                    filename = f"{img_dir}/{str(number).zfill(4)}-{clean_name}.png"
                    try:
                        img_data = requests.get(img_url, timeout=10).content
                        with open(filename, "wb") as f:
                            f.write(img_data)
                    except Exception:
                        pass

                # Buscar porcentaje de uso en Smogon (por nombre normalizado)
                norm = normalize_name(name)
                usage_pct = None

                # 1) Si está en banned_map forzamos su porcentaje
                if norm in banned_map:
                    usage_pct = banned_map[norm]
                # 2) mirar en smogon_map por nombre normalizado
                elif norm in smogon_map:
                    usage_pct = smogon_map[norm]
                # 3) fallback por nombre en minúsculas
                elif name.lower() in smogon_map:
                    usage_pct = smogon_map[name.lower()]
                # 4) si no aparece, fijar a 0 (según lo solicitado)
                else:
                    usage_pct = 0.0

                data.append({
                    "number": number,
                    "name": name,
                    "generation": generation,
                    "types": types_str,
                    "usage_pct": usage_pct
                })
            except Exception:
                pass
        print(f"Pokémon extraídos: {len(data)}")
        df = pd.DataFrame(data)
        df.to_csv("scraping/pokemon.csv", index=False)
        print("✅ Datos guardados en scraping/pokemon.csv")


if __name__ == "__main__":
    scrape_pokemon()