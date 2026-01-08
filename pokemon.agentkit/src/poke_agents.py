from __future__ import annotations

from typing import Callable, Tuple

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.agents import create_agent
from pydantic import BaseModel, Field

from state import PokeState
from tools import (
    download_pokemon_image,
    extract_pokemon_brief,
    generate_audio_briefing,
    process_and_translate_stats,
    retrieve_pokemon_context,
    save_pokemon_markdown,
)


def _format_react_transcript(msgs) -> str:
    if not msgs:
        return ""
    out: list[str] = []
    for m in msgs:
        role = getattr(m, "type", m.__class__.__name__)
        name = getattr(m, "name", "")
        content = getattr(m, "content", "")
        header = role
        if name:
            header += f"({name})"
        if str(content).strip():
            out.append(f"[{header}]\n{content}")
    return "\n\n".join(out).strip()


def _extract_fact_lines(text: str) -> list[str]:
    if not text:
        return []

    wanted = {
        "national dex",
        "pokemon name",
        "generation",
        "type i",
        "type ii",
        "ability i",
        "hidden ability",
        "hp",
        "attack",
        "defense",
        "special attack",
        "special defense",
        "speed",
        "total",
        "height (m)",
        "weight (kg)",
        "experience value",
        "catch rate",
        "pokedex color",
        "egg group i",
        "egg group ii",
    }

    facts: list[str] = []
    for line in text.splitlines():
        if ":" not in line:
            continue
        key, val = line.split(":", 1)
        key_norm = key.strip().lower()
        if key_norm in wanted and val.strip():
            facts.append(f"{key.strip()}: {val.strip()}")

    out: list[str] = []
    seen: set[str] = set()
    for f in facts:
        if f not in seen:
            seen.add(f)
            out.append(f)
    return out


def _facts_to_dict(facts: list[str]) -> dict[str, str]:
    out: dict[str, str] = {}
    for f in facts or []:
        if ":" not in f:
            continue
        k, v = f.split(":", 1)
        k = k.strip()
        v = v.strip()
        if k and v and k not in out:
            out[k] = v
    return out


def _make_summary_from_facts(pokemon: str, facts: list[str]) -> str:
    d = _facts_to_dict(facts)
    gen = d.get("Generation")
    t1 = d.get("Type I")
    t2 = d.get("Type Ii") or d.get("Type II")
    ab1 = d.get("Ability I")
    hab = d.get("Hidden Ability")
    dex = d.get("National Dex")

    parts: list[str] = []
    if dex:
        parts.append(f"National Dex {dex}")
    if gen:
        parts.append(f"Gen {gen}")
    if t1 and t2:
        parts.append(f"Tipo {t1}/{t2}")
    elif t1:
        parts.append(f"Tipo {t1}")
    if ab1:
        parts.append(f"Habilidad {ab1}")
    if hab:
        parts.append(f"Oculta {hab}")

    if parts:
        return f"{pokemon}: " + "; ".join(parts) + "."
    return f"{pokemon}: resumen no disponible en el contexto."


class ReviewDecision(BaseModel):
    approved: bool = Field(description="Si el reporte cumple los criterios")
    feedback: str = Field(description="Qué mejorar si se rechaza")


class ResearchDigest(BaseModel):
    summary: str = Field(description="Resumen corto en español")
    key_facts: list[str] = Field(description="Hechos clave en viñetas")


def make_nodes(
    llm: ChatGoogleGenerativeAI | None,
) -> Tuple[
    Callable[[PokeState], dict],
    Callable[[PokeState], dict],
    Callable[[PokeState], dict],
    Callable[[PokeState], dict],
    Callable[[PokeState], dict],
]:
    # El proyecto debe funcionar siempre con LLM (Gemini). Si falta API key, es un error.
    if llm is None:
        raise RuntimeError(
            "Falta configurar GOOGLE_API_KEY. Este proyecto requiere LLM siempre (Gemini)."
        )

    researcher_agent = None
    writer_agent = None
    researcher_agent = create_agent(
        llm, tools=[retrieve_pokemon_context, process_and_translate_stats], debug=False
    )
    writer_agent = create_agent(llm, tools=None, debug=False)

    def researcher_node(state: PokeState):
        pokemon = state["pokemon_name"].strip()
        query = (state.get("query") or pokemon).strip()

        logs: list[str] = []
        data_raw = ""
        data_processed = ""

        if researcher_agent is not None:
            try:
                prompt = (
                    "Eres un agente Investigador de Pokémon.\n"
                    "Instrucciones estrictas:\n"
                    "1) Llama a la tool retrieve_pokemon_context con la consulta.\n"
                    "2) Llama a la tool process_and_translate_stats con el texto devuelto.\n"
                    "3) Devuelve COMO SALIDA FINAL únicamente el texto procesado (sin comentarios extra).\n\n"
                    f"Pokémon: {pokemon}\nConsulta: {query}"
                )
                res = researcher_agent.invoke({"messages": [HumanMessage(content=prompt)]})
                msgs = res.get("messages") or []
                if msgs:
                    data_processed = (getattr(msgs[-1], "content", "") or "").strip()
                transcript = _format_react_transcript(msgs)
                if transcript:
                    logs.append(transcript)
            except (KeyboardInterrupt, Exception):
                data_processed = ""

        if not data_processed:
            data_raw = (retrieve_pokemon_context.invoke(query) or "").strip() or "Sin datos."
            data_processed = process_and_translate_stats.invoke(data_raw)

        # 3) Extraer Resumen + Ficha rápida con una tool (para mostrarlo claramente en logs)
        brief = extract_pokemon_brief.invoke(
            {"pokemon_name": pokemon, "raw_text": data_processed}
        )

        summary = ""
        key_facts: list[str] = []
        if brief:
            for line in brief.splitlines():
                s = line.strip()
                if not s:
                    continue
                if s.upper().startswith("RESUMEN:"):
                    summary = s.split(":", 1)[1].strip()
                elif s.startswith("-"):
                    key_facts.append(s.lstrip("- ").strip())

        # Si por algún motivo el parseo no dio nada, pedimos a Gemini que lo estructure.
        if not summary or not key_facts:
            try:
                digest_llm = llm.with_structured_output(ResearchDigest)
                system = (
                    "Eres un agente Investigador de Pokémon. Lee el contexto y devuelve:\n"
                    "- summary: 1-2 frases en español\n"
                    "- key_facts: lista de hechos cortos verificables (sin inventar)"
                )
                user = (
                    f"Pokémon: {pokemon}\n"
                    f"Consulta: {query}\n\n"
                    f"Contexto procesado:\n{data_processed}\n\n"
                    f"Brief (si existe):\n{brief}"
                )
                digest = digest_llm.invoke(
                    [SystemMessage(content=system), HumanMessage(content=user)]
                )
                summary = (digest.summary or summary).strip()
                key_facts = [
                    x.strip() for x in (digest.key_facts or key_facts) if str(x).strip()
                ]
            except (KeyboardInterrupt, Exception):
                pass

        log = f"🔍 [INVESTIGADOR]: Contexto obtenido para '{query}' y preparado para redacción."
        return {
            "raw_data": data_processed,
            "stats_analysis": data_processed,
            "summary": summary,
            "key_facts": key_facts,
            "messages": [*logs, log],
        }

    def writer_node(state: PokeState):
        pokemon = state["pokemon_name"]
        logs: list[str] = []
        reporte = ""

        facts_dict = _facts_to_dict(state.get("key_facts", []) or [])
        typed_ability_lines: list[str] = []
        label_map = {
            "Type I": "Tipo elemental I (Type I)",
            "Type II": "Tipo elemental II (Type II)",
            "Ability I": "Habilidad I (Ability I)",
            "Ability II": "Habilidad II (Ability II)",
            "Hidden Ability": "Habilidad oculta (Hidden Ability)",
        }
        for k in ("Type I", "Type II", "Ability I", "Ability II", "Hidden Ability"):
            v = facts_dict.get(k)
            if v:
                typed_ability_lines.append(f"- {label_map.get(k, k)}: {v}")
        typed_ability_block = (
            "\n".join(typed_ability_lines)
            if typed_ability_lines
            else "No disponible en el contexto."
        )

        if writer_agent is not None:
            try:
                extracted = state.get("key_facts", []) or []
                extracted_block = "\n".join(f"- {x}" for x in extracted) if extracted else "- (Sin hechos extraídos)"
                prompt = (
                    "Eres el agente Redactor de Pokémon.\n"
                    "Debes redactar un informe en español (formato Markdown) usando SOLO la información proporcionada.\n"
                    "NO inventes datos. Si falta información, indica 'No disponible en el contexto'.\n"
                    "Requisitos de calidad (OBLIGATORIOS):\n"
                    "- Longitud mínima: ~450 palabras.\n"
                    "- Incluye secciones: Título, Resumen, Tipos y habilidades, Estadísticas, Interpretación de stats, Fortalezas/Debilidades, Notas, Fuente.\n"
                    "- NO incluyas una sección llamada 'Ficha rápida'.\n"
                    "- En 'Tipos y habilidades' muestra SOLO: Type I, Type II, Ability I, Ability II, Hidden Ability (los opcionales solo si existen).\n"
                    "Devuelve COMO SALIDA FINAL el informe en Markdown (solo el informe).\n\n"
                    f"Pokémon: {pokemon}\n\n"
                    f"Resumen del Investigador: {state.get('summary','')}\n\n"
                    "Tipos y habilidades (para incluir tal cual, sin inventar):\n"
                    f"{typed_ability_block}\n\n"
                    "Campos extraídos del contexto (usa esto para NO inventar):\n"
                    f"{extracted_block}\n\n"
                    f"Contexto procesado:\n{state.get('raw_data','')}"
                )
                res = writer_agent.invoke({"messages": [HumanMessage(content=prompt)]})
                msgs = res.get("messages") or []
                if msgs:
                    reporte = (getattr(msgs[-1], "content", "") or "").strip()
                transcript = _format_react_transcript(msgs)
                if transcript:
                    logs.append(transcript)
            except (KeyboardInterrupt, Exception):
                reporte = ""

        if not reporte:
            facts = _extract_fact_lines(state.get("raw_data", ""))
            facts_md = "\n".join(f"- {x}" for x in facts) if facts else "- (Sin campos estructurados)"
            reporte = (
                f"# Informe: {pokemon}\n\n"
                "## Resumen\n"
                f"{state.get('summary','No disponible en el contexto')}\n\n"
                "## Tipos y habilidades\n"
                f"{typed_ability_block}\n\n"
                "## Datos (contexto)\n"
                f"{state.get('raw_data','')}\n\n"
                "## Notas\n"
                "Este informe se limita a la información del contexto proporcionado.\n"
            )

        log = "✍️ [REDACTOR]: Borrador generado (pendiente de revisión)."
        return {"report": reporte, "messages": [*logs, log]}

    def reviewer_node(state: PokeState):
        content = state.get("report", "")

        approved = False
        feedback = ""

        content_l = (content or "").lower()
        pokemon_l = (state.get("pokemon_name", "") or "").lower().strip()
        wc = len((content or "").split())
        has_pokemon_name = bool(pokemon_l) and (pokemon_l in content_l)
        contains_no_info = "no se encontró información específica" in content_l
        looks_like_no_info_only = contains_no_info and wc < 120

        heuristic_ok = (wc >= 30) and has_pokemon_name and (not looks_like_no_info_only)

        if llm is not None:
            try:
                evaluator_llm = llm.with_structured_output(ReviewDecision)
                system = (
                    "Eres un agente Revisor. Decide si el informe cumple los criterios mínimos:\n"
                    "- Está en español\n"
                    "- Menciona el Pokémon correctamente\n"
                    "- Tiene estructura básica (título + al menos 2 secciones)\n"
                    "- No inventa datos fuera del contexto\n"
                    "- No dice 'No se encontró información específica' como contenido principal\n\n"
                    "Se MÁS permisivo: si el informe es coherente con el contexto y tiene contenido útil, aprueba.\n"
                    "Solo rechaza si: (1) no menciona el Pokémon, o (2) inventa datos claros.\n"
                    "Si rechazas, da feedback concreto y breve."
                )
                user = (
                    f"Pokémon: {state.get('pokemon_name','')}\n"
                    f"Contexto (resumen): {state.get('summary','')}\n"
                    f"Informe:\n{content}\n"
                )
                decision = evaluator_llm.invoke(
                    [SystemMessage(content=system), HumanMessage(content=user)]
                )
                approved = bool(decision.approved)
                feedback = (decision.feedback or "").strip()
            except (KeyboardInterrupt, Exception):
                approved = False
                feedback = ""
        else:
            approved = heuristic_ok or (wc >= 120 and has_pokemon_name)
            if not approved:
                feedback = (
                    "El informe es demasiado corto o no menciona claramente el Pokémon. "
                    "Añade 2-3 secciones con stats/tipo/habilidades del contexto."
                )

        if heuristic_ok:
            approved = True
            feedback = ""

        if (not content) or wc < 10:
            approved = False
            feedback = "Informe vacío o demasiado corto."
        elif not has_pokemon_name:
            approved = False
            feedback = (
                "El informe no menciona el Pokémon; probablemente no está alineado con la consulta."
            )
        elif looks_like_no_info_only:
            approved = False
            feedback = (
                "El informe se basa en 'No se encontró información específica'. "
                "Reintenta con otra consulta o revisa Chroma (data/chroma)."
            )

        log = f"⚖️ [REVISOR]: {'Aprobado' if approved else 'Rechazado'} (calidad/consistencia)."
        return {"is_approved": approved, "revision_feedback": feedback, "messages": [log]}

    def bump_retry_and_refine_query(state: PokeState):
        retry_count = int(state.get("retry_count") or 0) + 1
        pokemon = state.get("pokemon_name", "").strip()
        refined_query = f"{pokemon} stats tipo generación"
        log = f"🔁 [SISTEMA]: Reintento {retry_count}. Query refinada: '{refined_query}'."
        return {"retry_count": retry_count, "query": refined_query, "messages": [log]}

    def publish_node(state: PokeState):
        pokemon = state.get("pokemon_name", "").strip()
        report = state.get("report", "")
        image_path = download_pokemon_image.invoke(pokemon)
        report_path = save_pokemon_markdown.invoke({"pokemon": pokemon, "content": report})
        audio_path = generate_audio_briefing.invoke({"pokemon": pokemon, "text": report})
        log = "✅ [PUBLICAR]: Artefactos generados (MD/JPG/MP3 si fue posible)."
        return {
            "image_path": image_path,
            "report_path": report_path,
            "audio_path": audio_path,
            "messages": [log],
        }

    return (
        researcher_node,
        writer_node,
        reviewer_node,
        bump_retry_and_refine_query,
        publish_node,
    )
