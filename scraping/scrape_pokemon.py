
from playwright.sync_api import sync_playwright
import pandas as pd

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

def get_generation(number: int) -> int:
    for start, end, gen_num in GEN_RANGES:
        if start <= number <= end:
            return gen_num
    return 0

def scrape_pokemon():
        import requests, re, os, glob
        img_dir = "scraping/images"
        if not os.path.exists(img_dir):
            os.makedirs(img_dir)
        # Borrar imágenes existentes antes de descargar
        for img_file in glob.glob(f"{img_dir}/*.png"):
            try:
                os.remove(img_file)
            except Exception:
                pass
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
                    data.append({
                        "number": number,
                        "name": name,
                        "generation": generation,
                        "types": types_str
                    })
                except Exception:
                    pass
            print(f"Pokémon extraídos: {len(data)}")
            df = pd.DataFrame(data)
            df.to_csv("scraping/pokemon.csv", index=False)
            print("✅ Datos guardados en scraping/pokemon.csv")

if __name__ == "__main__":
    scrape_pokemon()
