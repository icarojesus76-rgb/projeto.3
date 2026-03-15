"""
Charts Component for Streamlit UI
Plotly production charts
"""

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from typing import Optional


# Chart configuration
CHART_HEIGHT = 420
TEMPLATE = "plotly_dark"


def render_production_chart(df: Optional[pd.DataFrame]):
    """
    Render production chart based on DataFrame content.

    Args:
        df: DataFrame with production data
    """
    if df is None or df.empty:
        st.info("No production data to display")
        return

    # Check what columns are available
    columns = list(df.columns)

    # Determine chart type based on columns
    has_date = "date" in [c.lower() for c in columns]
    has_oil = any("oil" in c.lower() for c in columns)
    has_gor = any("gor" in c.lower() for c in columns)
    has_wct = any("wct" in c.lower() for c in columns)
    has_well = any("well" in c.lower() for c in columns)

    # Get actual column names
    date_col = next((c for c in columns if c.lower() == "date"), None)
    oil_col = next((c for c in columns if "oil" in c.lower()), None)
    gas_col = next((c for c in columns if "gas" in c.lower()), None)
    gor_col = next((c for c in columns if "gor" in c.lower()), None)
    wct_col = next((c for c in columns if "wct" in c.lower()), None)
    well_col = next((c for c in columns if "well" in c.lower()), None)

    if has_date and has_oil:
        # Time series chart
        fig = render_time_series(
            df, date_col, oil_col, gas_col, gor_col, wct_col, well_col)
    elif has_well and oil_col:
        # Bar chart by well
        fig = render_well_comparison(df, well_col, oil_col, gor_col, wct_col)
    else:
        st.info("Unable to determine chart type from data")
        st.dataframe(df)
        return

    st.plotly_chart(fig, use_container_width=True)


def render_time_series(
    df: pd.DataFrame,
    date_col: str,
    oil_col: str,
    gas_col: Optional[str],
    gor_col: Optional[str],
    wct_col: Optional[str],
    well_col: Optional[str]
):
    """Render time series production chart"""

    # Convert date column to datetime
    df = df.copy()
    df[date_col] = pd.to_datetime(df[date_col])
    df = df.sort_values(date_col)

    # Check if multiple wells
    has_multiple_wells = well_col is not None and df[well_col].nunique() > 1

    if has_multiple_wells:
        # Multi-line chart for multiple wells
        fig = go.Figure()

        wells = df[well_col].unique()

        for well in wells:
            well_df = df[df[well_col] == well]

            fig.add_trace(go.Scatter(
                x=well_df[date_col],
                y=well_df[oil_col],
                mode='lines+markers',
                name=f"{well} - Oil",
                fill='tozeroy' if not has_multiple_wells else 'none',
                yaxis='y1'
            ))

        fig.update_layout(
            title="Oil Production by Well",
            xaxis_title="Date",
            yaxis_title="Oil (bbl/day)",
            template=TEMPLATE,
            height=CHART_HEIGHT,
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=1.02,
                xanchor="center",
                x=0.5
            )
        )

    else:
        # Dual axis chart
        fig = make_subplots(specs=[[{"secondary_y": True}]])

        # Oil production (primary y-axis)
        fig.add_trace(
            go.Scatter(
                x=df[date_col],
                y=df[oil_col],
                mode='lines+markers',
                name="Oil (bbl/day)",
                fill='tozeroy',
                line=dict(color='#F0A500', width=2)
            ),
            secondary_y=False
        )

        # Add GOR to secondary y-axis if available
        if gor_col:
            fig.add_trace(
                go.Scatter(
                    x=df[date_col],
                    y=df[gor_col],
                    mode='lines',
                    name="GOR (scf/bbl)",
                    line=dict(color='#3B82F6', width=2, dash='dot')
                ),
                secondary_y=True
            )

        # Add reference lines
        # Economic limit: 100 bbl/day
        fig.add_hline(
            y=100,
            line_dash="dash",
            line_color="yellow",
            annotation_text="Economic Limit",
            annotation_position="bottom right"
        )

        # WCT alert: 0.90 (only if we have WCT data)
        if wct_col:
            # Calculate oil equivalent for WCT reference if needed
            pass

        # Update layout
        y2_title = "GOR (scf/bbl)" if gor_col else "Secondary"

        fig.update_layout(
            title="Production History",
            xaxis_title="Date",
            template=TEMPLATE,
            height=CHART_HEIGHT,
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=1.02,
                xanchor="center",
                x=0.5
            )
        )

        fig.update_yaxes(title_text="Oil (bbl/day)", secondary_y=False)
        fig.update_yaxes(title_text=y2_title, secondary_y=True)

    return fig


def render_well_comparison(
    df: pd.DataFrame,
    well_col: str,
    oil_col: str,
    gor_col: Optional[str],
    wct_col: Optional[str]
):
    """Render horizontal bar chart comparing wells"""

    # Aggregate by well if needed
    if "date" in [c.lower() for c in df.columns]:
        # Sum or average production
        agg_df = df.groupby(well_col).agg({
            oil_col: 'sum'  # Total production
        }).reset_index()
    else:
        agg_df = df

    # Sort by oil production
    agg_df = agg_df.sort_values(oil_col, ascending=True)

    fig = go.Figure()

    fig.add_trace(go.Bar(
        x=agg_df[oil_col],
        y=agg_df[well_col],
        orientation='h',
        marker_color='#F0A500',
        text=agg_df[oil_col].apply(lambda x: f"{x:,.0f}"),
        textposition='outside'
    ))

    fig.update_layout(
        title="Oil Production by Well",
        xaxis_title="Total Oil (bbl)",
        yaxis_title="Well",
        template=TEMPLATE,
        height=CHART_HEIGHT
    )

    return fig


def render_summary_stats(df: pd.DataFrame):
    """Render summary statistics"""
    if df is None or df.empty:
        return

    columns = list(df.columns)

    # Get numeric columns
    numeric_cols = df.select_dtypes(include=['float64', 'int64']).columns

    if len(numeric_cols) > 0:
        st.subheader("📊 Summary Statistics")
        st.dataframe(df.describe(), use_container_width=True)
