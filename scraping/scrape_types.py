from playwright.sync_api import sync_playwright
import pandas as pd
import os

URL = "https://pokemondb.net/type"

# Versión limpia sin argparse, guarda directamente en scraping/types.csv
def scrape_types():
    os.makedirs("scraping", exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(URL)
        print("🕵️ Scrapeando tabla de tipos...")

        table = page.locator("table.type-table")
        headers_elements = table.locator("thead tr th").all()
        headers = [h.inner_text().strip() for h in headers_elements][1:]

        data = []
        rows = table.locator("tbody tr")
        for i in range(rows.count()):
            row = rows.nth(i)
            attacking_type = row.locator("th").inner_text().strip()
            cells = row.locator("td")
            for j in range(cells.count()):
                defending_type = headers[j]
                val_text = cells.nth(j).inner_text().strip()
                if val_text in ["0", "—", "–"]:
                    effectiveness = 0.0
                elif val_text in ["½", "1/2"]:
                    effectiveness = 0.5
                elif val_text == "2":
                    effectiveness = 2.0
                else:
                    effectiveness = 1.0
                data.append({
                    "attacking_type": attacking_type,
                    "defending_type": defending_type,
                    "effectiveness": effectiveness
                })

        browser.close()

        df = pd.DataFrame(data)
        df.to_csv("scraping/types.csv", index=False)
        print("✅ Datos guardados en scraping/types.csv")

if __name__ == "__main__":
    scrape_types()