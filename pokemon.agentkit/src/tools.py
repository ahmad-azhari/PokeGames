# src/tools.py
import requests
import csv
from pathlib import Path
from functools import lru_cache
from typing import List, Dict, Any

POKEAPI_BASE = "https://pokeapi.co/api/v2"

@lru_cache(maxsize=1024)
def _get_pokemon_resource(pokemon_name: str) -> Dict[str, Any]:
    r = requests.get(f"{POKEAPI_BASE}/pokemon/{pokemon_name.lower()}")
    if r.status_code == 200:
        return r.json()
    else:
        return {"error": f"Not found: {pokemon_name}", "status_code": r.status_code}

@lru_cache(maxsize=512)
def _get_type_resource(type_name: str) -> Dict[str, Any]:
    r = requests.get(f"{POKEAPI_BASE}/type/{type_name.lower()}")
    if r.status_code == 200:
        return r.json()
    else:
        return {}

def pokeapi_lookup(pokemon_name: str) -> Dict[str, Any]:
    """
    Quick Pokémon summary: name, id, types, base_stats, abilities (list), moves (limited).
    """
    data = _get_pokemon_resource(pokemon_name)
    if "error" in data:
        return {"error": data["error"], "status_code": data.get("status_code")}
    types = [t["type"]["name"] for t in data.get("types", [])]
    stats = {s["stat"]["name"]: s["base_stat"] for s in data.get("stats", [])}
    abilities = [a["ability"]["name"] for a in data.get("abilities", [])]
    moves = [m["move"]["name"] for m in data.get("moves", [])][:30]
    return {
        "name": data.get("name"),
        "id": data.get("id"),
        "types": types,
        "base_stats": stats,
        "abilities": abilities,
        "moves": moves,
    }

def _attack_multiplier_from_attacker_to_defender(attacking_type: str, defender_types: List[str]) -> float:
    tr = _get_type_resource(attacking_type)
    dr = tr.get("damage_relations", {})
    double = {t["name"] for t in dr.get("double_damage_to", [])}
    half = {t["name"] for t in dr.get("half_damage_to", [])}
    no = {t["name"] for t in dr.get("no_damage_to", [])}
    mult = 1.0
    for d in defender_types:
        if d in double:
            mult *= 2.0
        elif d in half:
            mult *= 0.5
        elif d in no:
            mult *= 0.0
        else:
            mult *= 1.0
    return mult

def _get_team_types(team: List[Dict[str,Any]]) -> List[List[str]]:
    types_list = []
    for member in team:
        if "types" in member and member["types"]:
            types_list.append(member["types"])
            continue
        name = member.get("pokemon") or member.get("name")
        if not name:
            types_list.append([])
            continue
        info = pokeapi_lookup(name)
        types_list.append(info.get("types", []))
    return types_list

def get_team_weakness_counts(team: List[Dict[str,Any]]) -> Dict[str,int]:
    """
    Returns counts of which attacking types are strong against the team (how many members weak to that type).
    """
    types_per_member = _get_team_types(team)
    weakness_counts = {}
    for types in types_per_member:
        if not types:
            continue
        # types is list of defender types
        for enemy_type in ["normal","fire","water","electric","grass","ice","fighting","poison","ground","flying","psychic","bug","rock","ghost","dragon","dark","steel","fairy"]:
            mult = _attack_multiplier_from_attacker_to_defender(enemy_type, types)
            if mult > 1.0:
                weakness_counts[enemy_type] = weakness_counts.get(enemy_type, 0) + 1
    return weakness_counts

def recomendador_cobertura(team: List[Dict[str,Any]], candidates_csv: str, top_n: int = 8) -> Dict[str,Any]:
    """
    Reads candidates from a CSV (column 'name' or first column) and scores them by how many
    of the team's weaknesses they mitigate (resist or immune).
    """
    path = Path(candidates_csv)
    if not path.exists():
        return {"error": f"CSV not found: {candidates_csv}", "suggestions": []}

    candidates = []
    with open(path, newline='', encoding='utf-8') as fh:
        reader = csv.DictReader(fh)
        name_field = None
        if 'name' in reader.fieldnames:
            name_field = 'name'
        else:
            # fallback to first col
            name_field = reader.fieldnames[0]
        for r in reader:
            candidates.append(r[name_field].strip())

    weaknesses = get_team_weakness_counts(team)
    scored = []
    for cand in candidates:
        try:
            info = pokeapi_lookup(cand)
            types = info.get("types", [])
            score = 0
            details = {}
            for w in weaknesses.keys():
                mult = _attack_multiplier_from_attacker_to_defender(w, types)
                details[w] = mult
                if mult < 1.0:
                    score += 1
            scored.append({"candidate": cand, "score": score, "types": types, "details": details})
        except Exception:
            continue

    scored_sorted = sorted(scored, key=lambda x: x["score"], reverse=True)
    return {"weaknesses": weaknesses, "suggestions": scored_sorted[:top_n]}
