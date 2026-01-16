import re
from pathlib import Path
import concurrent.futures

import requests
from langchain_core.tools import tool


def _project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def _outputs_dir() -> Path:
    out = _project_root() / "outputs"
    out.mkdir(parents=True, exist_ok=True)
    return out


# --- Input/Search tool (RAG: Chroma) ---
@tool
def chroma_retrieve(query: str) -> str:
    """Recupera contexto del Pokémon desde Chroma.

    Devuelve texto crudo (page_content) concatenado; no inventa datos.
    """
    q = (query or "").strip()
    if not q:
        return ""

    try:
        # Import local para evitar imports pesados / ciclos.
        from embeddings import get_vectorstore

        vs = get_vectorstore()
        retriever = vs.as_retriever(search_kwargs={"k": 3})
        docs = retriever.invoke(q)
        context = "\n\n".join([d.page_content for d in docs])
        return (context or "").strip()
    except Exception:
        return ""


@tool
def retrieve_pokemon_context(query: str) -> str:
    """Recupera contexto 'crudo' del Pokémon desde la Vector DB (Chroma)."""
    try:
        # Llamada directa a Chroma (sin pasar por un agente LLM).
        return (chroma_retrieve.invoke((query or "").strip()) or "").strip()  # type: ignore[attr-defined]
    except Exception:
        return ""

@tool
def process_and_translate_stats(raw_text: str) -> str:
    """Normaliza el contexto al español y añade un análisis derivado (sin inventar datos)."""
    translations = {
        "HP": "Puntos de Vida",
        "Atk": "Ataque",
        "Def": "Defensa",
        "SpA": "Ataque Especial",
        "SpD": "Defensa Especial",
        "Spe": "Velocidad",
    }

    if not raw_text:
        return ""

    # 1) Traducción de abreviaturas comunes
    translated = raw_text
    for eng, esp in translations.items():
        translated = re.sub(rf"\b{eng}\b", esp, translated)

    # 2) Extraer stats base (desde líneas tipo "HP: 70" o frase "Stats: ...")
    # Intento 1: formato tipo "Hp: 71" / "Attack: 102" etc.
    key_map = {
        "hp": "Puntos de Vida",
        "attack": "Ataque",
        "defense": "Defensa",
        "special attack": "Ataque Especial",
        "special defense": "Defensa Especial",
        "speed": "Velocidad",
        "total": "Total",
    }

    found: dict[str, int] = {}
    for line in translated.splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        k_norm = k.strip().lower()
        v_num = re.findall(r"\d+", v)
        if not v_num:
            continue
        if k_norm in key_map:
            found[key_map[k_norm]] = int(v_num[0])

    # Intento 2: formato frase "Stats: Puntos de Vida 71, Ataque 102, ..."
    if not found:
        m = re.search(r"Stats:\s*(.+)", translated, flags=re.IGNORECASE)
        if m:
            blob = m.group(1)
            pairs = re.findall(
                r"(Puntos de Vida|Ataque Especial|Defensa Especial|Ataque|Defensa|Velocidad)\s*(\d+)",
                blob,
                flags=re.IGNORECASE,
            )
            canonical = {
                "puntos de vida": "Puntos de Vida",
                "ataque": "Ataque",
                "defensa": "Defensa",
                "ataque especial": "Ataque Especial",
                "defensa especial": "Defensa Especial",
                "velocidad": "Velocidad",
            }
            for k, v in pairs:
                k_norm = k.strip().lower()
                found[canonical.get(k_norm, k.strip())] = int(v)

    base_stats_keys = [
        "Puntos de Vida",
        "Ataque",
        "Defensa",
        "Ataque Especial",
        "Defensa Especial",
        "Velocidad",
    ]
    base_stats = {k: found[k] for k in base_stats_keys if k in found}

    # 3) Cálculos derivados
    avg_text = ""
    if base_stats:
        avg_text = f"{sum(base_stats.values()) / len(base_stats):.2f}"

    total = found.get("Total")
    if total is None and len(base_stats) == 6:
        total = sum(base_stats.values())

    # 4) Interpretación simple (derivada de stats)
    role_lines: list[str] = []
    if base_stats:
        top = sorted(base_stats.items(), key=lambda kv: kv[1], reverse=True)
        (top_stat, top_val) = top[0]
        (second_stat, second_val) = top[1] if len(top) > 1 else (None, None)
        role_lines.append(f"- Stat dominante: {top_stat} ({top_val}).")
        if second_stat is not None:
            role_lines.append(f"- Segundo stat: {second_stat} ({second_val}).")

        atk = base_stats.get("Ataque", 0)
        spa = base_stats.get("Ataque Especial", 0)
        spe = base_stats.get("Velocidad", 0)
        bulk = base_stats.get("Puntos de Vida", 0) + base_stats.get("Defensa", 0) + base_stats.get("Defensa Especial", 0)

        style = []
        if spe >= 95:
            style.append("rápido")
        if max(atk, spa) >= 100:
            style.append("ofensivo")
        if bulk >= 220:
            style.append("resistente")
        if style:
            role_lines.append("- Perfil (derivado): " + ", ".join(style) + ".")

    # 5) Construir salida final
    stats_section = ""
    if base_stats:
        stats_lines = [f"- {k}: {base_stats[k]}" for k in base_stats_keys if k in base_stats]
        if total is not None:
            stats_lines.append(f"- Total (calculado): {total}")
        if avg_text:
            stats_lines.append(f"- Promedio (calculado): {avg_text}")
        stats_section = "\n".join(stats_lines)

    analysis_lines = []
    if stats_section:
        analysis_lines.append("### Estadísticas base")
        analysis_lines.append(stats_section)
    if role_lines:
        analysis_lines.append("\n### Interpretación")
        analysis_lines.extend(role_lines)

    analysis_block = "\n".join(analysis_lines).strip()
    return f"{translated}\n\n---\n\n{analysis_block}"


@tool
def extract_pokemon_brief(pokemon_name: str, raw_text: str) -> str:
    """Extrae resumen y hechos clave del formato narrativo de Chroma."""

    name = (pokemon_name or "").strip()
    if not name or not raw_text:
        return ""

    name_l = name.lower()
    target_line = next(
        (
            ln.strip()
            for ln in raw_text.splitlines()
            if ln.strip().startswith("#") and name_l in ln.lower()
        ),
        "",
    )
    if not target_line:
        return "RESUMEN: No se encontró una entrada clara del Pokémon en el contexto."

    # Acepta variaciones de formato:
    # - National Dex con decimales (ej: 3.1)
    # - Espacios antes de (Gen ...)
    # - Paréntesis extra opcionales (formas) antes de (Gen ...)
    m = re.search(
        r"^#(?P<dex>[\d.]+)\s+(?P<n>.+?)\s*(?:\([^\)]*\)\s*)*\(Gen\s+(?P<g>\d+)\)\s+Tipos:\s+(?P<t>[^.]+)\.\s+Habilidades:\s+(?P<tail>.+)$",
        target_line,
        flags=re.IGNORECASE,
    )
    if not m:
        return "RESUMEN: No se pudo parsear la línea principal del Pokémon."

    dex = (m.group("dex") or "").strip()
    parsed_name = (m.group("n") or "").strip()
    gen = (m.group("g") or "").strip()
    types_raw = (m.group("t") or "").strip()
    tail = (m.group("tail") or "").strip()

    types = [t.strip() for t in types_raw.split("/") if t.strip()]

    hidden = ""
    m_hidden = re.search(r"\bHidden:\s*([^.;]+)", tail, flags=re.IGNORECASE)
    if m_hidden:
        hidden = (m_hidden.group(1) or "").strip()

    abilities_part = re.split(r";\s*Hidden:\s*", tail, maxsplit=1, flags=re.IGNORECASE)[0]
    abilities_part = re.split(r"\.\s*Stats:\s*", abilities_part, maxsplit=1, flags=re.IGNORECASE)[0]
    abilities = [a.strip() for a in abilities_part.split(",") if a.strip()]

    m_stats = re.search(r"\bStats:\s*(.+)$", target_line, flags=re.IGNORECASE)
    stats_tail = ""
    if m_stats:
        stats_tail = (m_stats.group(1) or "").strip().rstrip(".")
        stats_tail = re.split(r"\b[A-Za-z]+\s+Dex:\s*\d+", stats_tail, maxsplit=1)[0].strip().rstrip(".")

    facts: list[str] = []
    def add(k: str, v: str) -> None:
        if v:
            facts.append(f"{k}: {v}")

    add("National Dex", dex)
    add("Pokemon Name", parsed_name)
    add("Generation", gen)
    add("Type I", types[0] if len(types) >= 1 else "")
    add("Type II", types[1] if len(types) >= 2 else "")
    add("Ability I", abilities[0] if len(abilities) >= 1 else "")
    add("Ability II", abilities[1] if len(abilities) >= 2 else "")
    add("Hidden Ability", hidden)
    add("Stats", stats_tail)

    summary_parts: list[str] = []
    if dex:
        summary_parts.append(f"National Dex {dex}")
    if gen:
        summary_parts.append(f"Gen {gen}")
    if types:
        summary_parts.append("Tipo " + "/".join(types))
    if abilities:
        summary_parts.append(f"Habilidad {abilities[0]}")
    if hidden:
        summary_parts.append(f"Oculta {hidden}")
    summary = (
        f"{name}: " + "; ".join(summary_parts) + "."
        if summary_parts
        else f"{name}: resumen no disponible en el contexto."
    )

    return "RESUMEN: " + summary + "\n" + "\n".join(f"- {f}" for f in facts)

@tool
def download_pokemon_image(pokemon_name: str) -> str:
    """Descarga la imagen oficial del Pokemon y devuelve la ruta local del archivo."""
    out_dir = _outputs_dir()
    name = pokemon_name.lower().strip()
    url = f"https://img.pokemondb.net/artwork/large/{name}.jpg"
    path = out_dir / f"{name}.jpg"
    try:
        response = requests.get(url, timeout=10)
        if response.status_code == 200:
            with open(path, "wb") as f:
                f.write(response.content)
            return str(path)
    except Exception:
        pass
    return "" 

@tool
def save_pokemon_markdown(pokemon: str, content: str) -> str:
    """Guarda el informe en formato Markdown."""
    out_dir = _outputs_dir()
    path = out_dir / f"{pokemon.lower()}_report.md"
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    return str(path)

@tool
def generate_audio_briefing(pokemon: str, text: str) -> str:
    """Genera un archivo de audio MP3 en español."""
    out_dir = _outputs_dir()
    clean_text = (text or "").replace("#", "").replace("*", "").replace(":", ".")
    path = out_dir / f"{pokemon.lower()}.mp3"
    try:
        from gtts import gTTS  # optional dependency

        # gTTS hace llamadas de red; limitamos duración y evitamos bloquear el UI usando timeout.
        payload = clean_text[:300]

        def _do_tts() -> str:
            tts = gTTS(text=payload, lang="es")
            tts.save(str(path))
            return str(path)

        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as ex:
            fut = ex.submit(_do_tts)
            return fut.result(timeout=20)
    except Exception:
        # Si falla (sin internet / sin librería / etc.), no bloqueamos el pipeline.
        return ""