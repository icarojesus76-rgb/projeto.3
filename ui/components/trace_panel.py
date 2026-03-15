"""
Trace Panel Component for Streamlit UI
Shows LangGraph node execution trace
"""

import streamlit as st
from typing import List, Dict, Any


# Node colors
NODE_COLORS = {
    "router": "#3B82F6",      # blue
    "rag_retriever": "#10B981",  # green
    "sql_querier": "#F59E0B",   # amber
    "web_searcher": "#8B5CF6",  # purple
    "synthesizer": "#F0A500"    # orange
}

# Node icons
NODE_ICONS = {
    "router": "🔀",
    "rag_retriever": "📚",
    "sql_querier": "🗄️",
    "web_searcher": "🌐",
    "synthesizer": "✨"
}


def render_trace_panel(trace_log: List[Dict[str, Any]]):
    """
    Render the LangGraph execution trace.

    Args:
        trace_log: List of node execution events
    """
    if not trace_log:
        st.info("No execution trace available")
        return

    st.subheader("🔍 Execution Trace")

    # Show execution path
    nodes_executed = [t.get("node", "?") for t in trace_log]
    path_str = " → ".join(nodes_executed)

    st.caption(f"**Path:** {path_str}")

    # Show each node execution
    for i, trace in enumerate(trace_log):
        node = trace.get("node", "?")
        color = NODE_COLORS.get(node, "#666666")
        icon = NODE_ICONS.get(node, "●")

        # Create styled container for each node
        with st.container():
            # Left border colored by node
            st.markdown(
                f"""
                <div style="
                    border-left: 4px solid {color};
                    padding-left: 12px;
                    margin: 8px 0;
                    background: rgba(255,255,255,0.03);
                    border-radius: 0 8px 8px 0;
                ">
                    <span style="font-size: 1.2em;">{icon}</span>
                    <strong style="color: {color};">{node.replace('_', ' ').title()}</strong>
                </div>
                """,
                unsafe_allow_html=True
            )

        # Show node outputs
        outputs = trace.get("outputs", {})

        if outputs:
            # Show key outputs
            if "next_step" in outputs:
                st.caption(f"  → Route: **{outputs['next_step']}**")

            if "sources" in outputs and outputs["sources"]:
                sources = outputs["sources"]
                if isinstance(sources, list):
                    st.caption(f"  → Sources: {len(sources)}")
                else:
                    st.caption(f"  → Sources: {str(sources)[:50]}...")

            if "sql_query" in outputs and outputs["sql_query"]:
                sql = outputs["sql_query"]
                if sql:
                    with st.expander("SQL Query", expanded=False):
                        st.code(sql[:500], language="sql")

            if "dataframe" in outputs and outputs["dataframe"] is not None:
                df = outputs["dataframe"]
                if df is not None:
                    st.caption(f"  → Data: {len(df)} rows")

        # Show confidence if available
        if "confidence" in outputs:
            conf = outputs["confidence"]
            if conf and conf > 0:
                st.progress(conf, text=f"Confidence: {conf:.0%}")

        st.markdown("---")

    # Final confidence
    if trace_log:
        final_trace = trace_log[-1]
        final_outputs = final_trace.get("outputs", {})

        if "confidence" in final_outputs:
            conf = final_outputs["confidence"]
            if conf and conf > 0:
                st.metric("Overall Confidence", f"{conf:.0%}")


def create_trace_entry(node: str, outputs: Dict[str, Any]) -> Dict[str, Any]:
    """
    Create a trace entry for a node execution.

    Args:
        node: Node name
        outputs: Node outputs

    Returns:
        Trace entry dictionary
    """
    return {
        "node": node,
        "outputs": outputs
    }
