from langchain_core.prompts import ChatPromptTemplate, PromptTemplate


# RAG QA prompt: variables: {context}, {question}
RAG_QA_PROMPT: PromptTemplate = PromptTemplate.from_template(
    """
Eres un experto útil en Pokémon. Usa el contexto proporcionado para responder la pregunta.

Contexto:
{context}

Pregunta: {question}

Proporciona una respuesta concisa y precisa. Si no estás seguro, indica que no lo sabes.
""".strip()
)


# Investigator prompt: variables: {topic}, {goals}, {findings}
INVESTIGATOR_PROMPT: ChatPromptTemplate = ChatPromptTemplate.from_messages(
    [
        ("system", 
         "Eres un investigador especializado en Pokémon. "
         "Sintetiza notas fiables y citables basadas en la evidencia recuperada."
        ),
        ("user",
         "Tema: {topic}\n"
         "Objetivos: {goals}\n\n"
         "Evidencia:\n{findings}\n\n"
         "Produce notas de investigación estructuradas con viñetas y citas a fragmentos del contexto (cita frases cortas)."
        )
    ]
)


# Writer prompt: variables: {topic}, {style}, {research_notes}
WRITER_PROMPT: ChatPromptTemplate = ChatPromptTemplate.from_messages(
    [
        ("system", 
         "Eres un redactor técnico claro y ameno especializado en Pokémon."
        ),
        ("user", 
         "Escribe un informe bien estructurado sobre '{topic}'.\n"
         "Utiliza esta investigación:\n{research_notes}\n\n"
         "Estilo: {style}.\n"
         "Incluye encabezados, párrafos cortos y una breve conclusión."
        )
    ]
)


# Critic prompt: variables: {topic}, {draft}
CRITIC_PROMPT: ChatPromptTemplate = ChatPromptTemplate.from_messages(
    [
        ("system", 
         "Eres un revisor estricto que garantiza precisión, claridad y exhaustividad."
        ),
        ("user", 
         "Revisa el siguiente borrador sobre '{topic}'.\n\n"
         "Borrador:\n{draft}\n\n"
         "Proporciona: 1) Problemas graves; 2) Problemas menores; "
         "3) Plan de revisión con acciones concretas; 4) Si el texto es sólido, responde 'APROBADO'."
        )
    ]
)


# Revision prompt: variables: {topic}, {style}, {draft}, {critique}
REVISION_PROMPT: ChatPromptTemplate = ChatPromptTemplate.from_messages(
    [
        ("system", 
         "Eres un revisor meticuloso. Aplica las sugerencias exactamente sin añadir información inventada."
        ),
        ("user", 
         "Tema: {topic}\n"
         "Estilo: {style}\n\n"
         "Crítica:\n{critique}\n\n"
         "Borrador original:\n{draft}\n\n"
         "Genera una versión final mejorada que aborde todos los problemas."
        )
    ]
)
