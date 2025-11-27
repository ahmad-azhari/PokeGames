from langchain_core.prompts import PromptTemplate

investigator_prompt = PromptTemplate(
    input_variables=["question"],
    template="""
Eres el AGENTE INVESTIGADOR especializado en Pokémon competitivo.
Tu tarea es buscar información en la base de conocimiento (RAG) sobre el tema solicitado.

Pregunta del usuario:
{question}

Devuelve un resumen claro, técnico y muy detallado, centrado en datos reales del juego.
"""
)

analyst_prompt = PromptTemplate(
    input_variables=["investigation"],
    template="""
Eres el AGENTE ANALISTA DE ESTRATEGIAS DE POKÉMON.
Con base en la información del investigador, debes:

- Analizar roles.
- Evaluar debilidades y resistencias.
- Recomendar estrategias competitivas.
- Proponer si es buen Pokémon para OU/UU/RU, etc.

Información encontrada:
{investigation}

Devuelve un análisis altamente técnico y competitivo.
"""
)

writer_prompt = PromptTemplate(
    input_variables=["analysis"],
    template="""
Eres el AGENTE ESCRITOR.
Debes transformar el análisis técnico en un informe claro, ordenado y bien redactado.

Tu informe debe incluir:
- Introducción
- Descripción del Pokémon
- Estrategias recomendadas
- Ventajas y desventajas
- Conclusión final

Contenido a transformar:
{analysis}
"""
)

critic_prompt = PromptTemplate(
    input_variables=["document"],
    template="""
Eres el AGENTE CRÍTICO.
Revisa el documento final y señala mejoras necesarias en claridad, organización o precisión técnica.

Documento a revisar:
{document}

Devuelve:
- Listado de errores
- Sugerencias de mejora
"""


)

