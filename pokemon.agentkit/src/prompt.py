from langchain_core.prompts import ChatPromptTemplate, PromptTemplate

RAG_QA_PROMPT: PromptTemplate = PromptTemplate.from_template(
    """
Eres un experto útil en Pokémon. Usa el contexto proporcionado para responder la pregunta.

Contexto:
{context}

Pregunta: {question}

Proporciona una respuesta concisa y precisa. Si no estás seguro, indica que no lo sabes.
""".strip()
)
