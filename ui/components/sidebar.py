"""
Sidebar Component for Streamlit UI
Upload documents and filter controls
"""

import streamlit as st
import pandas as pd
from datetime import datetime

from ingestion.pipeline import ingest_document, get_collection_stats


def render_sidebar():
    """
    Render the sidebar with KB stats, file upload, and filters.

    Returns:
        Dictionary with filter values
    """
    st.sidebar.title("🛢️ OG Research Agent")
    st.sidebar.markdown("---")

    # KB Statistics
    st.sidebar.subheader("📚 Knowledge Base Stats")

    try:
        stats = get_collection_stats()

        if "error" in stats:
            st.sidebar.warning("KB not initialized")
        else:
            total_chunks = stats.get("total_chunks", 0)
            st.sidebar.metric("Total Chunks", total_chunks)

            # Breakdown by doc_type
            by_type = stats.get("by_doc_type", {})
            if by_type:
                st.sidebar.caption("By Document Type:")
                for doc_type, count in sorted(by_type.items(), key=lambda x: x[1], reverse=True):
                    st.sidebar.caption(f"  • {doc_type}: {count}")

    except Exception as e:
        st.sidebar.error(f"Error loading stats: {str(e)}")

    st.sidebar.markdown("---")

    # Document Upload
    st.sidebar.subheader("📤 Upload Documents")

    uploaded_files = st.sidebar.file_uploader(
        "Select files (PDF, LAS, DOCX)",
        type=["pdf", "las", "docx"],
        accept_multiple_files=True
    )

    # Metadata form
    with st.sidebar.expander("📋 Document Metadata", expanded=False):
        doc_type = st.selectbox(
            "Document Type",
            [
                "spe_paper",
                "anp_report",
                "reservoir_report",
                "completion_report",
                "norm",
                "las_log",
                "other"
            ]
        )

        field_name = st.text_input("Field Name", "")
        well_name = st.text_input("Well Name (optional)", "")
        year = st.number_input("Year", min_value=1990,
                               max_value=2030, value=2024)
        source_reference = st.text_input("Source Reference", "")

    # Ingest button
    if uploaded_files:
        if st.sidebar.button("📥 Ingest Documents", type="primary"):
            progress_bar = st.sidebar.progress(0)
            status_text = st.sidebar.empty()

            total_files = len(uploaded_files)
            total_ingested = 0
            total_skipped = 0

            for i, uploaded_file in enumerate(uploaded_files):
                # Save uploaded file temporarily
                with open(uploaded_file.name, "wb") as f:
                    f.write(uploaded_file.getbuffer())

                # Prepare metadata
                metadata = {
                    "doc_type": doc_type,
                    "field_name": field_name,
                    "well_name": well_name,
                    "year": year,
                    "source": source_reference or uploaded_file.name,
                    "filename": uploaded_file.name
                }

                status_text.text(f"Ingesting {uploaded_file.name}...")

                try:
                    result = ingest_document(uploaded_file.name, metadata)
                    total_ingested += result.get("ingested", 0)
                    total_skipped += result.get("skipped_duplicates", 0)
                except Exception as e:
                    st.sidebar.error(f"Error: {str(e)}")

                progress_bar.progress((i + 1) / total_files)

            progress_bar.empty()
            status_text.empty()

            st.sidebar.success(
                f"✓ Ingested {total_ingested} chunks "
                f"({total_skipped} duplicates skipped)"
            )
            st.rerun()

    st.sidebar.markdown("---")

    # Active Filters
    st.sidebar.subheader("🔍 Active Filters")

    # Initialize filters in session state if not present
    if "filters" not in st.session_state:
        st.session_state.filters = {
            "field_name": "",
            "doc_type": [],
            "year_min": 1990
        }

    # Filter controls
    filter_field = st.sidebar.text_input(
        "Field Name",
        value=st.session_state.filters.get("field_name", ""),
        placeholder="Filter by field..."
    )

    filter_doc_type = st.sidebar.multiselect(
        "Document Type",
        [
            "spe_paper",
            "anp_report",
            "reservoir_report",
            "completion_report",
            "norm",
            "las_log",
            "other"
        ],
        default=st.session_state.filters.get("doc_type", [])
    )

    filter_year = st.sidebar.slider(
        "Year (minimum)",
        min_value=1990,
        max_value=2030,
        value=st.session_state.filters.get("year_min", 1990)
    )

    # Update session state with filters
    st.session_state.filters = {
        "field_name": filter_field,
        "doc_type": filter_doc_type,
        "year_min": filter_year
    }

    # Clear filters button
    if st.sidebar.button("🗑️ Clear Filters"):
        st.session_state.filters = {
            "field_name": "",
            "doc_type": [],
            "year_min": 1990
        }
        st.rerun()

    st.sidebar.markdown("---")

    # Help section
    with st.sidebar.expander("❓ Help"):
        st.markdown("""
        **Example Queries:**
        
        **SQL (Production Data):**
        - "What is the average daily oil production of Marlim field?"
        - "Which wells have water cut above 80%?"
        - "Show me the production history of well 1-MLS-001"
        
        **RAG (Technical Docs):**
        - "What is the recommended perforation strategy for pre-salt?"
        - "Explain the difference between PBU and DST tests"
        
        **Hybrid:**
        - "Why is the GOR increasing in Marlim wells?"
        
        **Web:**
        - "Current Brent crude oil price"
        - "Latest ANP regulations"
        """)

    return st.session_state.filters
