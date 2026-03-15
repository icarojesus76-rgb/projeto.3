"""
Graph Nodes for LangGraph Agent
All nodes that update ResearchState
"""

import os
from typing import Dict, Any, Optional

from langchain_google_genai import ChatGoogleGenerativeAI
from dotenv import load_dotenv

from tools.rag_tool import technical_rag_tool
from tools.sql_tool import production_sql_tool
from tools.web_tool import web_search_tool


load_dotenv()

LLM_MODEL = os.getenv("LLM_MODEL", "gemini-1.0-pro")


# Synthesizer prompt
SYNTHESIZER_PROMPT = """You are an expert petroleum engineering research assistant.
Synthesize a comprehensive answer from the provided context.

Requirements:
1. Write a comprehensive technical answer
2. Cite all sources used with inline citations [Source: name]
3. Always use correct units (bbl, Mcf, psi, API°, scf/bbl)
4. Include a confidence assessment based on the available information
5. Generate 3 followup questions relevant to O&G research
6. Format answer in markdown with sections when answer is long

Context from tools:
{context}

User question: {question}

Provide your comprehensive answer:"""


def rag_retriever_node(
    state: Dict[str, Any],
    filters: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Retrieve documents from the RAG knowledge base.

    Args:
        state: Current research state
        filters: Optional filters for RAG search

    Returns:
        Updated state with context and sources from RAG
    """
    query = state.get("query", "")

    # Apply session filters if available
    if filters is None:
        filters = {}

    # Call RAG tool
    result = technical_rag_tool(query, filters)

    return {
        "context": [result.get("text", "")],
        "sources": result.get("sources", []),
        "confidence": result.get("confidence", 0.0)
    }


def sql_querier_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Query production data from PostgreSQL database.

    Args:
        state: Current research state

    Returns:
        Updated state with context, sources, sql_query, and dataframe
    """
    query = state.get("query", "")

    # Call SQL tool
    result = production_sql_tool.invoke(query)

    return {
        "context": [result.get("text", "")],
        "sources": [f"SQL Query: {result.get('sql', '')}"],
        "sql_query": result.get("sql", ""),
        "dataframe": result.get("dataframe")
    }


def web_searcher_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Search the web for recent information.

    Args:
        state: Current research state

    Returns:
        Updated state with context and sources from web search
    """
    query = state.get("query", "")

    # Call web search tool
    result = web_search_tool.invoke(query)

    return {
        "context": [result.get("text", "")],
        "sources": result.get("sources", []),
        "confidence": result.get("confidence", 0.0)
    }


def synthesizer_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Synthesize final answer from all context.

    Args:
        state: Current research state with all context

    Returns:
        Updated state with final_answer, confidence, and followup_questions
    """
    query = state.get("query", "")
    context = state.get("context", [])

    # Combine all context
    combined_context = "\n\n---\n\n".join(context)

    # Call LLM to synthesize (Google Gemini - free tier)
    llm = ChatGoogleGenerativeAI(
        model=LLM_MODEL,
        temperature=0,
        max_output_tokens=512,
        google_api_key=os.getenv("GOOGLE_API_KEY")
    )

    prompt = SYNTHESIZER_PROMPT.format(
        context=combined_context,
        question=query
    )

    response = llm.invoke(prompt)

    # Parse response to extract followup questions
    content = response.content

    # Extract followup questions (look for numbered list at end)
    followup_questions = []
    lines = content.split("\n")
    in_followup_section = False

    for line in lines:
        if "follow-up" in line.lower() or "followup" in line.lower():
            in_followup_section = True
            continue

        if in_followup_section:
            # Check for numbered items
            if line.strip().startswith(("1.", "2.", "3.")):
                question = line.strip().lstrip("123. ").strip()
                if question:
                    followup_questions.append(question)
            elif line.strip().startswith("-"):
                question = line.strip().lstrip("- ").strip()
                if question and len(followup_questions) < 3:
                    followup_questions.append(question)

    # Calculate overall confidence
    # Average of all confidence scores in state
    confidences = [state.get("confidence", 0.0)]

    # If we have SQL data, that's high confidence
    if state.get("dataframe") is not None:
        confidences.append(0.9)

    overall_confidence = sum(confidences) / \
        len(confidences) if confidences else 0.5

    return {
        "final_answer": content,
        "confidence": overall_confidence,
        "followup_questions": followup_questions[:3]  # Limit to 3
    }
