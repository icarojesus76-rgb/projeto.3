"""
LangGraph StateGraph Assembly
Builds the research agent workflow with conditional routing
"""

import os
from pathlib import Path
from typing import Dict, Any, Optional

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.sqlite import SqliteSaver
from langchain_core.runnables import RunnableConfig

from agent.state import ResearchState
from agent.router import router_node
from agent.nodes import (
    rag_retriever_node,
    sql_querier_node,
    web_searcher_node,
    synthesizer_node
)


# Configuration - use absolute path for checkpoints
PROJECT_ROOT = Path(__file__).resolve().parents[1]
CHECKPOINT_DIR = PROJECT_ROOT / "checkpoints"
CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)
DB_FILE = CHECKPOINT_DIR / "checkpoints.db"

# Ensure file is creatable (permission test)
DB_FILE.touch(exist_ok=True)

# Use proper SQLite URI format for langgraph_checkpoint_sqlite
SQLITE_URI = f"sqlite:///{DB_FILE.resolve().as_posix()}"


def get_sqlite_uri() -> str:
    """Return the SQLite URI for checkpointing."""
    return SQLITE_URI


# Debug: print paths
print(f"[DEBUG] PROJECT_ROOT: {PROJECT_ROOT}")
print(f"[DEBUG] CHECKPOINT_DIR: {CHECKPOINT_DIR}")
print(f"[DEBUG] DB_FILE: {DB_FILE}")
print(f"[DEBUG] SQLITE_URI: {SQLITE_URI}")
print(f"[DEBUG] DB exists: {DB_FILE.exists()}")


def build_graph() -> StateGraph:
    """
    Build the LangGraph StateGraph (uncompiled).

    The graph has the following structure:

        router
          |
          +-- rag --> rag_retriever --> synthesizer --> END
          |
          +-- sql --> sql_querier --> synthesizer --> END
          |
          +-- hybrid --> rag_retriever --> sql_querier --> synthesizer --> END
          |
          +-- web --> web_searcher --> synthesizer --> END

    Returns:
        Uncompiled StateGraph (ready to be compiled with checkpointer)
    """
    # Create graph
    graph = StateGraph(ResearchState)

    # Add nodes
    graph.add_node("router", router_node)
    graph.add_node("rag_retriever", rag_retriever_node)
    graph.add_node("sql_querier", sql_querier_node)
    graph.add_node("web_searcher", web_searcher_node)
    graph.add_node("synthesizer", synthesizer_node)

    # Set entry point
    graph.set_entry_point("router")

    # Add conditional edges from router
    def route_decision(state: Dict[str, Any]) -> str:
        """Determine next node based on router decision"""
        next_step = state.get("next_step", "rag")

        # Map route names to node names
        route_map = {
            "rag": "rag_retriever",
            "sql": "sql_querier",
            "hybrid": "rag_retriever",
            "web": "web_searcher"
        }

        return route_map.get(next_step, "rag_retriever")

    graph.add_conditional_edges(
        "router",
        route_decision,
        {
            "rag_retriever": "rag_retriever",
            "sql_querier": "sql_querier",
            "web_searcher": "web_searcher"
        }
    )

    # Add edges for each route

    # RAG route: rag_retriever -> synthesizer -> END
    graph.add_edge("rag_retriever", "synthesizer")
    graph.add_edge("synthesizer", END)

    # SQL route: sql_querier -> synthesizer -> END
    # (Add direct edge, synthesizer already connected)
    # Note: sql_querier needs to connect to synthesizer
    graph.add_edge("sql_querier", "synthesizer")

    # Web route: web_searcher -> synthesizer -> END
    graph.add_edge("web_searcher", "synthesizer")

    # For hybrid route, we need to add edge from rag_retriever to sql_querier
    # This is handled by having both connect to synthesizer
    # Actually, we need to add the hybrid-specific edge
    graph.add_edge("rag_retriever", "sql_querier")  # Hybrid: run both

    # Return the UNCOMPILED graph
    # Compilation with checkpointer happens in run_agent_sync()
    return graph


# Singleton uncompiled graph instance
_graph = None


def get_graph() -> StateGraph:
    """Get or create the uncompiled graph"""
    global _graph
    if _graph is None:
        _graph = build_graph()
    return _graph


async def run_agent(
    query: str,
    thread_id: str = "default",
    filters: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Run the research agent with a query (async version).

    IMPORTANT: Uses SqliteSaver inside a 'with' block to ensure the
    checkpointer remains valid during the entire operation.
    """
    from langgraph.checkpoint.sqlite import SqliteSaver
    from langgraph.checkpoint.memory import MemorySaver
    from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

    # Initial state
    initial_state = {
        "query": query,
        "next_step": "",
        "context": [],
        "sources": [],
        "sql_query": "",
        "dataframe": None,
        "final_answer": "",
        "confidence": 0.0,
        "followup_questions": []
    }

    # Configuration with stable thread_id
    config = RunnableConfig(
        configurable={"thread_id": thread_id},
        recursion_limit=50
    )

    # Get base graph (without checkpointer)
    base_graph = get_graph()

    # Try AsyncSQLite checkpointer with proper 'async with' block pattern
    try:
        async with AsyncSqliteSaver.from_conn_string(SQLITE_URI) as saver:
            # Compile graph WITH checkpointer INSIDE the async with block
            app = base_graph.compile(checkpointer=saver)
            # Run graph INSIDE the async with block - checkpointer stays valid
            result = await app.ainvoke(initial_state, config)
            return result
    except Exception as e:
        print(f"[DEBUG] AsyncSqliteSaver checkpointer failed: {e}")
        print(f"[DEBUG] Falling back to MemorySaver")
        # Fallback to MemorySaver if SQLite fails
        app = base_graph.compile(checkpointer=MemorySaver())
        result = await app.ainvoke(initial_state, config)
        return result


def run_agent_sync(
    query: str,
    thread_id: str = "default",
    filters: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Synchronous version of run_agent.

    IMPORTANT: Uses SqliteSaver inside a 'with' block to ensure the
    checkpointer remains valid during the entire operation.
    """
    from langgraph.checkpoint.sqlite import SqliteSaver
    from langgraph.checkpoint.memory import MemorySaver

    # Initial state
    initial_state = {
        "query": query,
        "next_step": "",
        "context": [],
        "sources": [],
        "sql_query": "",
        "dataframe": None,
        "final_answer": "",
        "confidence": 0.0,
        "followup_questions": []
    }

    # Configuration with stable thread_id
    config = RunnableConfig(
        configurable={"thread_id": thread_id},
        recursion_limit=50
    )

    # Get base graph (without checkpointer)
    base_graph = get_graph()

    # Try SQLite checkpointer with proper 'with' block pattern
    try:
        with SqliteSaver.from_conn_string(SQLITE_URI) as saver:
            # Compile graph WITH checkpointer INSIDE the with block
            app = base_graph.compile(checkpointer=saver)
            # Run graph INSIDE the with block - checkpointer stays valid
            result = app.invoke(initial_state, config)
            return result
    except Exception as e:
        print(f"[DEBUG] SQLite checkpointer failed: {e}")
        print(f"[DEBUG] Falling back to MemorySaver")
        # Fallback to MemorySaver if SQLite fails
        app = base_graph.compile(checkpointer=MemorySaver())
        result = app.invoke(initial_state, config)
        return result


# For testing
if __name__ == "__main__":
    test_queries = [
        "What is the average daily oil production of Marlim field?",  # sql
        "What are the main causes of GOR increase in mature fields?",  # rag
    ]

    print("Building graph...")
    graph = get_graph()
    print("Graph built successfully!")

    # Test with a simple query
    print("\n" + "="*60)
    print("Testing with SQL query...")
    print("="*60)

    result = run_agent_sync(test_queries[0])
    print(f"\nNext step: {result.get('next_step')}")
    print(f"Final answer: {result.get('final_answer', '')[:500]}...")
    print(f"Confidence: {result.get('confidence')}")
