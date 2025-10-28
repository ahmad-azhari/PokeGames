import pandas as pd
from pathlib import Path
import random

ROOT = Path(__file__).resolve().parents[1]
POKEMON_CSV = ROOT / "scraping" / "pokemon.csv"

def recomendador_cobertura(pokemon_name: str, type_chart_csv: str):
    df = pd.read_csv(POKEMON_CSV)
    chart = pd.read_csv(type_chart_csv)

    # Detectar nombres de columnas
    col_attacker = next((c for c in chart.columns if c.lower() in ["attacker", "attacking_type"]), None)
    col_defender = next((c for c in chart.columns if c.lower() in ["defender", "defending_type"]), None)
    col_multiplier = next((c for c in chart.columns if c.lower() in ["multiplier", "effectiveness"]), None)

    if not all([col_attacker, col_defender, col_multiplier]):
        return "❌ No se reconocen las columnas del archivo de tipos."

    # Mapeo de abreviaciones → nombres completos
    type_map = {
        "NOR": "NORMAL", "FIR": "FIRE", "WAT": "WATER", "ELE": "ELECTRIC", "GRA": "GRASS",
        "ICE": "ICE", "FIG": "FIGHTING", "POI": "POISON", "GRO": "GROUND", "FLY": "FLYING",
        "PSY": "PSYCHIC", "BUG": "BUG", "ROC": "ROCK", "GHO": "GHOST", "DRA": "DRAGON",
        "DAR": "DARK", "STE": "STEEL", "FAI": "FAIRY"
    }

    # Normalizar tipos del CSV
    chart[col_attacker] = chart[col_attacker].apply(lambda x: type_map.get(str(x).upper(), str(x).upper()))
    chart[col_defender] = chart[col_defender].apply(lambda x: type_map.get(str(x).upper(), str(x).upper()))

    poke = df[df["name"].str.lower() == pokemon_name.lower()]
    if poke.empty:
        return f"No se encontró {pokemon_name}."

    poke_types = poke.iloc[0]["types"].replace(" ", "").upper().split(",")

    # Encontrar tipos que le hacen x2 de daño
    weaknesses = chart[
        (chart[col_defender].isin(poke_types)) & (chart[col_multiplier] >= 2)
    ][col_attacker].unique()

    if len(weaknesses) == 0:
        return f"{pokemon_name} no tiene debilidades claras en el gráfico de tipos."

    # Buscar Pokémon que sean fuertes contra esas debilidades
    counter_pokes = df[
        df["types"].apply(lambda t: any(w in t.upper() for w in weaknesses))
    ]
    top = (
        counter_pokes.sort_values("usage_pct", ascending=False)
        .head(5)["name"]
        .tolist()
    )

    return f"💪 Para cubrir las debilidades de {pokemon_name} ({', '.join(poke_types)}), considera: {', '.join(top)}"


def analisis_uso(pokemon_name: str):

    try:
        df = pd.read_csv(POKEMON_CSV, dtype=str).fillna("")
    except Exception:
        return "❌ No se pudo leer el CSV de pokémon."

    if "usage_pct" not in df.columns or "name" not in df.columns or "types" not in df.columns:
        return "❌ El CSV no contiene las columnas necesarias ('name', 'types' y 'usage_pct')."

    # Normalizar uso a float
    df["usage_pct_num"] = pd.to_numeric(df["usage_pct"], errors="coerce").fillna(0.0)

    # Buscar Pokémon objetivo (case-insensitive)
    target_mask = df["name"].str.lower() == str(pokemon_name).strip().lower()
    if not target_mask.any():
        return f"No se encontró {pokemon_name} en el CSV."

    target = df[target_mask].iloc[0]
    target_usage = float(target["usage_pct_num"])

    # parsear tipos del objetivo
    def parse_types(s):
        return [t.strip().upper() for t in str(s).split(",") if t and t.strip()]

    target_types = parse_types(target.get("types", ""))

    if not target_types:
        return f"{target['name']} no tiene tipos en el CSV."

    # Filtrar candidatos que compartan al menos un tipo (excluyendo el propio)
    others = df[~target_mask].copy()

    def shares_type(s):
        types = set(parse_types(s))
        return bool(types & set(target_types))

    others = others[others["types"].apply(shares_type)]
    if others.empty:
        return f"No se encontraron pokémon que compartan tipo con {target['name']}."

    # Calcular diferencia absoluta en uso y elegir el más cercano
    others["diff"] = (others["usage_pct_num"] - target_usage).abs()
    others_sorted = others.sort_values(by=["diff", "usage_pct_num"])
    closest = others_sorted.iloc[0]

    # tipos compartidos entre target y closest
    closest_types = set(parse_types(closest.get("types", "")))
    shared = sorted(list(set(target_types) & closest_types))

    return (
        f"{closest['name']} — comparte tipo(s): {', '.join(shared)} | "
        f"uso: {closest['usage_pct_num']:.5f}% | diferencia: {closest['diff']:.5f}%"
    )