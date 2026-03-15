"""
Sources Component for Streamlit UI
Displays source citations
"""

import streamlit as st
from typing import List, Dict, Any, Optional


# Doc type colors
DOC_TYPE_COLORS = {
    "spe_paper": "#3B82F6",      # blue
    "anp_report": "#10B981",      # green
    "reservoir_report": "#F59E0B",  # amber
    "completion_report": "#EF4444",  # red
    "norm": "#8B5CF6",            # purple
    "las_log": "#EC4899",         # pink
    "other": "#6B7280"            # gray
}

# Doc type labels
DOC_TYPE_LABELS = {
    "spe_paper": "SPE Paper",
    "anp_report": "ANP Report",
    "reservoir_report": "Reservoir",
    "completion_report": "Completion",
    "norm": "Norm",
    "las_log": "LAS Log",
    "other": "Other"
}


def render_sources(sources: List[Any], source_metadata: Optional[List[Dict]] = None):
    """
    Render source citations.

    Args:
        sources: List of source identifiers
        source_metadata: Optional list of source metadata dictionaries
    """
    if not sources:
        st.info("No sources available")
        return

    st.subheader("📚 Sources")

    # If we have metadata, use it
    if source_metadata:
        for i, meta in enumerate(source_metadata):
            doc_type = meta.get("doc_type", "other")
            field = meta.get("field_name", "N/A")
            source = meta.get(
                "source", sources[i] if i < len(sources) else "Unknown")
            page = meta.get("page", 0)
            year = meta.get("year", 0)

            color = DOC_TYPE_COLORS.get(doc_type, "#6B7280")
            label = DOC_TYPE_LABELS.get(doc_type, doc_type)

            with st.expander(f"📄 {source}"):
                # Badge
                st.markdown(
                    f'<span style="background-color: {color}; padding: 4px 8px; '
                    f'border-radius: 4px; font-size: 12px;">{label}</span>',
                    unsafe_allow_html=True
                )

                # Details
                col1, col2 = st.columns(2)
                with col1:
                    st.caption(f"**Field:** {field}")
                    st.caption(f"**Year:** {year}")
                with col2:
                    st.caption(f"**Page:** {page}")

                # Open button placeholder
                if st.button("Open document", key=f"open_{i}"):
                    st.info("Document viewer would open here")

    else:
        # Simple source list
        for i, source in enumerate(sources):
            # Try to extract doc type from source string
            source_str = str(source)

            # Determine color based on keywords
            color = "#6B7280"  # default gray
            label = "Source"

            for dt, col in DOC_TYPE_COLORS.items():
                if dt.replace("_", " ") in source_str.lower():
                    color = col
                    label = DOC_TYPE_LABELS.get(dt, dt)
                    break

            with st.expander(f"📄 {source_str[:60]}{'...' if len(source_str) > 60 else ''}"):
                st.markdown(
                    f'<span style="background-color: {color}; padding: 4px 8px; '
                    f'border-radius: 4px; font-size: 12px;">{label}</span>',
                    unsafe_allow_html=True
                )

                # View details button
                if st.button("View details", key=f"view_{i}"):
                    pass


def format_source_citation(source: str, page: Optional[int] = None) -> str:
    """
    Format a source citation.

    Args:
        source: Source identifier
        page: Optional page number

    Returns:
        Formatted citation string
    """
    citation = f"[Source: {source}"

    if page:
        citation += f", p.{page}"

    citation += "]"

    return citation
