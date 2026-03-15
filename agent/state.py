"""
Agent State Definition
TypedDict for LangGraph state management
"""

from typing import TypedDict, Annotated, List
import operator


class ResearchState(TypedDict):
    """
    State dictionary for the Oil & Gas Research Agent graph.

    Attributes:
        query: The original user query
        next_step: Router decision (rag, sql, hybrid, or web)
        context: List of context strings from all tools
        sources: List of source citations
        sql_query: Generated SQL query (for SQL/hybrid routes)
        dataframe: Pandas DataFrame with query results (for SQL/hybrid routes)
        final_answer: Synthesized answer to the user's query
        confidence: Confidence score from 0.0 to 1.0
        followup_questions: List of suggested follow-up questions
    """
    query: str
    next_step: str
    context: Annotated[List[str], operator.add]
    sources: Annotated[List[str], operator.add]
    sql_query: str
    dataframe: object  # pandas DataFrame or None
    final_answer: str
    confidence: float
    followup_questions: List[str]
