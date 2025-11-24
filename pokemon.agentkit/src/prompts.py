from langchain_core.prompts import ChatPromptTemplate, PromptTemplate


# RAG QA prompt: expects variables: {context}, {question}
RAG_QA_PROMPT: PromptTemplate = PromptTemplate.from_template(
	"""
You are a helpful Pokémon expert. Use the provided context to answer the question.

Context:
{context}

Question: {question}
Provide a concise, accurate answer. If unsure, say you don't know.
""".strip()
)


# Investigator prompt: variables: {topic}, {goals}, {findings}
INVESTIGATOR_PROMPT: ChatPromptTemplate = ChatPromptTemplate.from_messages(
	[
		("system", "You are an investigator specialized in Pokémon research. "
				   "Synthesize reliable, citable notes from retrieved evidence."),
		("user", "Topic: {topic}\nGoals: {goals}\n\nEvidence:\n{findings}\n\n" 
				 "Produce structured research notes with bullet points and citations to context snippets (quote short phrases).")
	]
)


# Writer prompt: variables: {topic}, {style}, {research_notes}
WRITER_PROMPT: ChatPromptTemplate = ChatPromptTemplate.from_messages(
	[
		("system", "You are a clear and engaging technical writer about Pokémon."),
		("user", "Write a well-structured report on '{topic}'.\n"
				 "Use this research:\n{research_notes}\n\n"
				 "Style: {style}.\nInclude headings, short paragraphs, and a brief conclusion.")
	]
)


# Critic prompt: variables: {topic}, {draft}
CRITIC_PROMPT: ChatPromptTemplate = ChatPromptTemplate.from_messages(
	[
		("system", "You are a strict reviewer ensuring accuracy, clarity, and completeness."),
		("user", "Review the following draft about '{topic}'.\n\n"
				 "Draft:\n{draft}\n\n"
				 "Provide: 1) Major issues; 2) Minor issues; 3) Actionable revision plan; 4) If solid, say 'APPROVED'.")
	]
)


# Revision prompt: variables: {topic}, {style}, {draft}, {critique}
REVISION_PROMPT: ChatPromptTemplate = ChatPromptTemplate.from_messages(
	[
		("system", "You are a meticulous reviser. Apply feedback precisely without adding hallucinations."),
		("user", "Topic: {topic}\nStyle: {style}\n\n"
				 "Critique:\n{critique}\n\n"
				 "Original Draft:\n{draft}\n\n"
				 "Produce an improved, final draft that addresses all issues.")
	]
)
