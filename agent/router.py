"""
Router Node for Query Classification
Classifies queries into rag, sql, hybrid, or web routes
"""

import os
from typing import Dict, Any

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.outputs import ChatGeneration
from pydantic import BaseModel, Field
from dotenv import load_dotenv


load_dotenv()

ROUTER_MODEL = os.getenv("ROUTER_MODEL", "gemini-1.0-pro")


# Pydantic model for structured output
class QueryRoute(BaseModel):
    """Structured output for query routing"""
    route: str = Field(
        description="One of: rag, sql, hybrid, web"
    )
    reasoning: str = Field(
        description="Brief explanation for the routing decision"
    )


# Router system prompt
ROUTER_SYSTEM_PROMPT = """You are a routing classifier for an oil and gas research system.
Classify the query into exactly one category based on what data source would best answer it.

Categories:
- "rag": Technical documents, SPE papers, reservoir reports, norms, geology, petrophysics, 
  completions, LAS log interpretation, well design, methodology, fluid properties, 
  rock properties, EOR methods
  
- "sql": Production numbers, bbl/day flow rates, GOR values, water cut history, 
  well status, pressure history, specific dates, field comparisons, 
  cumulative production, decline curves from real data
  
- "hybrid": Questions that need both technical context AND production numbers.
  Example: "Why is the GOR increasing in Marlim wells?"
  
- "web": Recent news, current oil prices, new ANP regulations, recent discoveries, 
  market data, events after knowledge cutoff

Return JSON with 'route' and 'reasoning' fields."""


def classify_query(query: str) -> Dict[str, Any]:
    """
    Classify the user query into a route.

    Args:
        query: User's question

    Returns:
        Dictionary with 'route' and 'reasoning'
    """
    # Use Google Gemini instead of OpenAI
    llm = ChatGoogleGenerativeAI(
        model=ROUTER_MODEL,
        temperature=0,
        max_output_tokens=512,
        google_api_key=os.getenv("GOOGLE_API_KEY")
    )

    # Bind with structured output
    llm_with_struct = llm.with_structured_output(QueryRoute)

    # Get response
    response = llm_with_struct.invoke(
        f"{ROUTER_SYSTEM_PROMPT}\n\nUser query: {query}"
    )

    return {
        "route": response.route,
        "reasoning": response.reasoning
    }


def router_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Router node that classifies the query and sets next_step.

    Args:
        state: Current research state

    Returns:
        Updated state with next_step and reasoning
    """
    query = state.get("query", "")

    # Classify query
    classification = classify_query(query)

    route = classification.get("route", "rag")  # Default to rag
    reasoning = classification.get("reasoning", "")

    return {
        "next_step": route,
        "sources": [f"Router decision: {reasoning}"]
    }


# For direct testing
if __name__ == "__main__":
    test_queries = [
        "What is the recommended perforation strategy for pre-salt reservoirs?",  # rag
        "What is the average daily oil production of Marlim field?",  # sql
        "Why is the GOR increasing in Marlim wells?",  # hybrid
        "What are the latest ANP regulations for pre-salt production?",  # web
        "Show me the production history of well 1-MLS-001",  # sql
        "Explain the difference between PBU and DST pressure tests",  # rag
    ]

    for q in test_queries:
        print(f"\n{'='*60}")
        print(f"Query: {q}")
        print('='*60)
        result = classify_query(q)
        print(f"Route: {result['route']}")
        print(f"Reasoning: {result['reasoning']}")
