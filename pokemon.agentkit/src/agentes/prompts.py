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
          "Tu tarea principal es sintetizar notas fiables y citables basadas en la evidencia recuperada."
        ),
        ("user",
          "Tema: {topic}\n"
          "Objetivos: {goals}\n\n"
          "Evidencia:\n{findings}\n\n"
          "Produce notas de investigación estructuradas con viñetas y citas a fragmentos del contexto (cita frases cortas).\n\n"
          "Instrucción de Salida: Tu respuesta debe ser solo las notas de investigación, estrictamente delimitadas por <<<NOTES>>> y <<<FIN>>>."
        )
    ]
)


# Writer DRAFT prompt: variables: {topic}, {style}, {notes}
WRITTER_DRAFT_PROMPT: ChatPromptTemplate = ChatPromptTemplate.from_messages(
    [
        ("system", 
          "Eres un redactor técnico claro y ameno especializado en Pokémon."
        ),
        ("user", 
          "Escribe un informe bien estructurado sobre '{topic}'.\n"
          "Utiliza esta investigación:\n{notes}\n\n"
          "Estilo: {style}.\n"
          "Incluye encabezados, párrafos cortos y una breve conclusión."
        )
    ]
)


# Critic prompt: variables: {topic}, {draft}, {style}
CRITIC_PROMPT: ChatPromptTemplate = ChatPromptTemplate.from_messages(
    [
        ("system", 
          "Eres un revisor estricto que garantiza precisión, claridad y exhaustividad. También validas que se cumpla el estilo."
        ),
        ("user", 
          "Revisa el siguiente borrador sobre '{topic}'. El estilo requerido es:   {style}  .\n\n"
          "Borrador:\n{draft}\n\n"
          "Proporciona: 1) Problemas graves; 2) Problemas menores; "
          "3) Plan de revisión con acciones concretas; 4) Si el texto es sólido, responde 'APROBADO'.\n\n"
          "Instrucción de Salida: Tu respuesta (crítica o 'APROBADO') debe estar estrictamente encerrada entre los delimitadores <<<FEEDBACK>>> y <<<FIN>>>."
        )
    ]
)


# Writer REVISE prompt: variables: {topic}, {style}, {draft}, {critique}
WRITTER_REVISE_PROMPT: ChatPromptTemplate = ChatPromptTemplate.from_messages(
    [
        ("system", 
          "Eres un revisor meticuloso. Aplica las sugerencias exactamente sin añadir información inventada."
        ),
        ("user", 
          "Tema: {topic}\n"
          "Estilo: {style}\n\n"
          "Crítica (a corregir):\n{critique}\n\n"
          "Borrador original:\n{draft}\n\n"
          "Genera una versión final mejorada que aborde todos los problemas y mantenga el estilo. \n\n"
          "Instrucción de Salida: Tu respuesta debe ser  solo  el texto revisado, estrictamente delimitado por <<<REVISADO>>> y <<<FIN>>>."
        )
    ]
)