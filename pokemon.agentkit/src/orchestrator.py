import os
import google.generativeai as genai
import asyncio
from typing import Literal

from dotenv import load_dotenv
from langgraph.graph import StateGraph, END

from shared_state import AgentState
from rag_agent import RAGAgent
from tools import save_text_to_file, calculate_stats_average

class Orchestrator:
    def __init__(
        self,
        model: str = "gemini-2.5-flash",
        embedding_model: str = "text-embedding-004",
        persist_directory: str = os.path.join("data", "chroma"),
        api_key: str | None = None,
    ):
        load_dotenv()
        key = api_key or os.getenv("GOOGLE_API_KEY")
        if not key:
            raise RuntimeError("GOOGLE_API_KEY not set.")

        genai.configure(api_key=key)
        self.model_name = model
        self.gemini = genai.GenerativeModel(model)

        self.rag = RAGAgent(
            persist_directory=persist_directory,
            embedding_model=embedding_model,
            api_key=key,
        )
        
        # --- Build Graph ---
        self.app = self._build_graph()

    def _build_graph(self):
        workflow = StateGraph(AgentState)

        # Add Nodes
        workflow.add_node("researcher", self.researcher_node)
        workflow.add_node("analyst", self.analyst_node)
        workflow.add_node("reviewer", self.reviewer_node)
        workflow.add_node("publisher", self.publisher_node)

        # Set Entry Point
        workflow.set_entry_point("researcher")

        # Add Edges
        workflow.add_edge("researcher", "analyst")
        workflow.add_edge("analyst", "reviewer")

        # Conditional Edge
        workflow.add_conditional_edges(
            "reviewer",
            self.decide_next_step,
            {
                "approved": "publisher",
                "rejected": "analyst"
            }
        )
        
        workflow.add_edge("publisher", END)

        return workflow.compile()

    # --- NODES ---

    async def researcher_node(self, state: AgentState):
        """Node 1: The Researcher. Uses RAG to find data."""
        print(f"--- [Researcher] Searching for {state['pokemon_name']} ---")
        
        # Tool 1: Search/Input (RAG)
        result = await self.rag.ask(f"Tell me everything about {state['pokemon_name']}")
        
        raw_text = result.get("answer", "")
        sources = result.get("sources", [])
        
        # Tool 2: Processing (Stats Analysis)
        # We run this automatically on the retrieved text to enrich the data for the analyst
        stats_analysis = calculate_stats_average(raw_text)
        
        enriched_data = (
            f"RAW DATA:\n{raw_text}\n\n"
            f"STATS ANALYSIS:\n{stats_analysis}\n\n"
            f"SOURCES:\n{str(sources)}"
        )
        
        return {"raw_data": enriched_data}

    async def analyst_node(self, state: AgentState):
        """Node 2: The Analyst/Writer. Writes the report."""
        print("--- [Analyst] Writing Draft ---")
        
        prompt = f"""
        You are a Pokemon Analyst. Write a structured profile for {state['pokemon_name']}.
        
        Use this data:
        {state['raw_data']}
        
        Previous Critique (if any):
        {state.get('critique', 'None')}
        
        Requirements:
        - Include Type, Abilities, and Stats analysis.
        - Be professional but engaging.
        - If there was a critique, address it specifically.
        """
        
        response = self.gemini.generate_content(prompt)
        return {"draft_report": response.text}

    async def reviewer_node(self, state: AgentState):
        """Node 3: The Reviewer. Evaluates the draft."""
        print("--- [Reviewer] Reviewing Draft ---")
        
        current_count = state.get("critique_count", 0)
        
        # Safety valve: If we have critiqued too many times, just approve it to avoid infinite loops.
        if current_count >= 3:
            return {"final_status": "APPROVED", "critique": "Auto-approved after max retries."}

        prompt = f"""
        You are a Senior Pokemon Editor. Review this draft about {state['pokemon_name']}.
        
        Draft:
        {state['draft_report']}
        
        Criteria:
        1. Is it accurate based on Pokemon knowledge?
        2. Does it mention stats?
        3. Is it well formatted?
        
        Output ONLY one of these two formats:
        "APPROVED" 
        OR 
        "REJECTED: <reason for rejection>"
        """
        
        response = self.gemini.generate_content(prompt)
        review = response.text.strip()
        
        if "APPROVED" in review.upper():
            return {"final_status": "APPROVED", "critique": "None"}
        else:
            return {
                "final_status": "REJECTED", 
                "critique": review, 
                "critique_count": current_count + 1
            }

    async def publisher_node(self, state: AgentState):
        """Final Step: Save the report."""
        print("--- [Publisher] Saving to Disk ---")
        filename = f"report_{state['pokemon_name']}.md"
        # Tool 3: Real Output
        save_text_to_file(filename, state['draft_report'])
        return {}

    def decide_next_step(self, state: AgentState) -> Literal["approved", "rejected"]:
        if state["final_status"] == "APPROVED":
            return "approved"
        return "rejected"

    def run(
        self,
        topic: str,
        style: str = "informative and concise",
        goals: str = "Summarize key facts",
    ) -> AgentState:
        """
        Entry point for the Gradio app.
        """
        initial_state = AgentState(
            pokemon_name=topic,
            raw_data=None,
            draft_report=None,
            critique=None,
            critique_count=0,
            final_status="PENDING"
        )
        
        # Run the graph
        final_state = asyncio.run(self.app.ainvoke(initial_state))
        return final_state