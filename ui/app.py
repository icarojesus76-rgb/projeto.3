"""
Main Streamlit Application
Oil & Gas Research Agent UI
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dotenv import load_dotenv
load_dotenv(PROJECT_ROOT / ".env")

import streamlit as st
from typing import Optional
import time
import uuid

from agent.graph import get_graph, run_agent_sync
from ui.components.sources import render_sources
from ui.components.charts import render_production_chart
from ui.components.trace_panel import render_trace_panel, create_trace_entry
from ui.components.chat import (
    render_chat_history,
    get_chat_input,
    render_followup_questions,
    render_error
)
from ui.components.sidebar import render_sidebar
from ui.i18n import get_text


def initialize_session_state():
    """Initialize Streamlit session state variables"""

    # Language selection (default: Portuguese)
    if "language" not in st.session_state:
        st.session_state.language = "pt"

    # Chat history
    if "messages" not in st.session_state:
        st.session_state.messages = []

    # Execution trace
    if "trace_log" not in st.session_state:
        st.session_state.trace_log = []

    # Last results
    if "last_sources" not in st.session_state:
        st.session_state.last_sources = []

    if "last_sql" not in st.session_state:
        st.session_state.last_sql = ""

    if "last_df" not in st.session_state:
        st.session_state.last_df = None

    if "last_confidence" not in st.session_state:
        st.session_state.last_confidence = 0.0

    if "followup_questions" not in st.session_state:
        st.session_state.followup_questions = []

    # Thread ID for conversation
    if "thread_id" not in st.session_state:
        st.session_state.thread_id = str(uuid.uuid4())

    # Filters
    if "filters" not in st.session_state:
        st.session_state.filters = {
            "field_name": "",
            "doc_type": [],
            "year_min": 1990
        }


def process_query(query: str, filters: dict):
    """
    Process a user query through the agent.

    Args:
        query: User question
        filters: RAG filters
    """
    # Add user message to history
    st.session_state.messages.append({
        "role": "user",
        "content": query
    })

    # Clear previous results
    st.session_state.trace_log = []
    st.session_state.last_sources = []
    st.session_state.last_sql = ""
    st.session_state.last_df = None
    st.session_state.last_confidence = 0.0
    st.session_state.followup_questions = []

    try:
        # Run the agent using the compiled graph from agent/graph.py
        from agent.graph import run_agent_sync

        # Use thread_id from session state for stable checkpointing
        thread_id = st.session_state.thread_id if 'thread_id' in st.session_state else "default"

        # Run the agent synchronously with the compiled graph
        result = run_agent_sync(query, thread_id=thread_id, filters=filters)

        # Add trace entries for the nodes that were executed
        st.session_state.trace_log.append(
            create_trace_entry(
                "router", {"next_step": result.get("next_step", "")})
        )

        next_step = result.get("next_step", "rag")

        # Add trace for the appropriate node
        if next_step == "rag":
            st.session_state.trace_log.append(
                create_trace_entry("rag_retriever", {
                                   "sources": result.get("sources", [])})
            )
        elif next_step == "sql":
            st.session_state.trace_log.append(
                create_trace_entry(
                    "sql_querier", {"sql_query": result.get("sql_query", "")})
            )
        elif next_step == "web":
            st.session_state.trace_log.append(
                create_trace_entry("web_searcher", {})
            )

        # Add synthesizer trace
        st.session_state.trace_log.append(
            create_trace_entry("synthesizer", {
                "final_answer": result.get("final_answer", ""),
                "confidence": result.get("confidence", 0.0),
                "followup_questions": result.get("followup_questions", [])
            })
        )

        # Extract results
        if result:
            final_answer = result.get("final_answer", "No answer generated")
            sources = result.get("sources", [])
            sql_query = result.get("sql_query", "")
            dataframe = result.get("dataframe")
            confidence = result.get("confidence", 0.0)
            followup = result.get("followup_questions", [])

            # Store in session state
            st.session_state.last_sources = sources
            st.session_state.last_sql = sql_query
            st.session_state.last_df = dataframe
            st.session_state.last_confidence = confidence
            st.session_state.followup_questions = followup

            # Add assistant response
            st.session_state.messages.append({
                "role": "assistant",
                "content": final_answer
            })

    except Exception as e:
        error_msg = f"Error processing query: {str(e)}"
        render_error(error_msg)

        st.session_state.messages.append({
            "role": "assistant",
            "content": f"I encountered an error while processing your request: {str(e)}"
        })


def main():
    """Main application function"""

    # Page configuration
    st.set_page_config(
        page_title="OG Research Agent",
        page_icon="🛢️",
        layout="wide",
        initial_sidebar_state="expanded"
    )

    # Initialize session state
    initialize_session_state()

    # Get current language
    lang = st.session_state.language

    # Custom CSS
    st.markdown("""
    <style>
    .main {
        background-color: #0E1117;
    }
    .stApp {
        background-color: #0E1117;
    }
    </style>
    """, unsafe_allow_html=True)

    # Title
    st.title("🛢️ " + get_text("page_title", lang))
    st.caption(get_text("page_subtitle", lang))

    # Language selector in sidebar
    with st.sidebar:
        st.header(get_text("language", lang))
        selected_lang = st.selectbox(
            get_text("language", lang),
            options=["pt", "en", "es"],
            format_func=lambda x: {"pt": "Português",
                                   "en": "English", "es": "Español"}[x],
            index=["pt", "en", "es"].index(lang)
        )
        if selected_lang != lang:
            st.session_state.language = selected_lang
            st.rerun()

    # Render sidebar and get filters
    filters = render_sidebar()

    # Create columns for main content
    col_chat, col_trace = st.columns([7, 3], gap="large")

    with col_chat:
        # Chat section
        st.subheader("💬 " + get_text("chat_title", lang))

        # Render chat history
        render_chat_history(st.session_state.messages)

        # Get user input
        user_input = get_chat_input(get_text("chat_placeholder", lang))

        if user_input:
            process_query(user_input, filters)
            st.rerun()

        # Render follow-up questions
        if st.session_state.followup_questions:
            def on_followup_click(question):
                process_query(question, filters)
                st.rerun()

            render_followup_questions(
                st.session_state.followup_questions,
                on_followup_click
            )

        # Tabs for additional information
        if st.session_state.last_sources or st.session_state.last_sql or st.session_state.last_df is not None:
            st.markdown("---")

            tab_sources, tab_chart, tab_data, tab_sql = st.tabs([
                "📚 " + get_text("tab_sources", lang),
                "📈 " + get_text("tab_chart", lang),
                "🗃️ " + get_text("tab_data", lang),
                "🔍 " + get_text("tab_sql", lang)
            ])

            with tab_sources:
                render_sources(st.session_state.last_sources)

            with tab_chart:
                render_production_chart(st.session_state.last_df)

            with tab_data:
                if st.session_state.last_df is not None:
                    st.dataframe(st.session_state.last_df,
                                 use_container_width=True)
                else:
                    st.info(get_text("no_data", lang))

            with tab_sql:
                if st.session_state.last_sql:
                    st.code(st.session_state.last_sql, language="sql")
                else:
                    st.info(get_text("no_sql", lang))

    with col_trace:
        # Execution trace panel
        render_trace_panel(st.session_state.trace_log)


if __name__ == "__main__":
    main()
