"""Plotly Express chart builders for OmniPulse."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

PRIMARY_BLUE = "#2563EB"
TEAL = "#0F766E"
AMBER = "#D97706"
CRIMSON = "#DC2626"
SLATE = "#475569"


def _apply_standard_layout(fig: go.Figure, height: int = 360) -> go.Figure:
    """Apply consistent, accessible styling to Plotly figures."""
    fig.update_layout(
        height=height,
        margin=dict(l=16, r=16, t=48, b=16),
        hovermode="x unified",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(248,250,252,0.7)",
        font=dict(color="#172033", size=12),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1.0),
    )
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor="rgba(148,163,184,0.25)")
    return fig


def build_revenue_trend_chart(trend_df: pd.DataFrame, freq: str = "D") -> go.Figure:
    """Build daily or monthly net & positive sales trend chart."""
    grain_label = "Date" if freq == "D" else "Month"
    melted = trend_df.melt(
        id_vars=["Period", "InvoiceCount", "ReturnsValue"],
        value_vars=["NetSales", "PositiveSales"],
        var_name="Metric",
        value_name="AmountGBP",
    )
    melted["Metric"] = melted["Metric"].replace(
        {"NetSales": "Net Sales (£)", "PositiveSales": "Positive Sales (£)"}
    )

    fig = px.line(
        melted,
        x="Period",
        y="AmountGBP",
        color="Metric",
        markers=len(trend_df) <= 45,
        title=f"{'Daily' if freq == 'D' else 'Monthly'} Sales Trend (GBP)",
        labels={"Period": grain_label, "AmountGBP": "Revenue (£)", "Metric": ""},
        color_discrete_map={
            "Net Sales (£)": PRIMARY_BLUE,
            "Positive Sales (£)": TEAL,
        },
        hover_data={"InvoiceCount": True, "ReturnsValue": ":,.2f"},
    )
    fig.update_yaxes(tickprefix="£", separatethousands=True)
    if freq == "M":
        fig.update_xaxes(type="category")
    return _apply_standard_layout(fig, height=370)


def build_top_products_chart(products_df: pd.DataFrame) -> go.Figure:
    """Build horizontal bar chart of top products ranked by positive sales."""
    plot_df = products_df.copy()
    plot_df["Label"] = (
        plot_df["StockCode"].astype(str)
        + " — "
        + plot_df["Description"].astype(str).str.slice(0, 32)
    )
    plot_df = plot_df.sort_values("PositiveSales", ascending=True)

    fig = px.bar(
        plot_df,
        x="PositiveSales",
        y="Label",
        orientation="h",
        title="Top Products by Positive Sales (GBP)",
        labels={"PositiveSales": "Positive Sales (£)", "Label": "Product"},
        color_discrete_sequence=[PRIMARY_BLUE],
        hover_data={
            "NetSales": ":,.2f",
            "ReturnsValue": ":,.2f",
            "UnitsSold": ":,.0f",
            "InvoiceCount": ":,",
        },
    )
    fig.update_xaxes(tickprefix="£", separatethousands=True)
    fig.update_layout(hovermode="y unified")
    return _apply_standard_layout(fig, height=380)


def build_country_chart(country_df: pd.DataFrame) -> go.Figure:
    """Build horizontal bar chart of countries by net sales."""
    plot_df = country_df.sort_values("NetSales", ascending=True)
    fig = px.bar(
        plot_df,
        x="NetSales",
        y="Country",
        orientation="h",
        title="Top Countries by Net Sales (GBP)",
        labels={"NetSales": "Net Sales (£)", "Country": "Country"},
        color_discrete_sequence=[TEAL],
        hover_data={
            "PositiveSales": ":,.2f",
            "ReturnsValue": ":,.2f",
            "InvoiceCount": ":,",
            "IdentifiedCustomers": ":,",
        },
    )
    fig.update_xaxes(tickprefix="£", separatethousands=True)
    fig.update_layout(hovermode="y unified")
    return _apply_standard_layout(fig, height=380)


def build_completeness_chart(completeness_df: pd.DataFrame) -> go.Figure:
    """Build field completeness bar chart for Data Quality page."""
    plot_df = completeness_df.sort_values("CompletenessPct", ascending=True)
    fig = px.bar(
        plot_df,
        x="CompletenessPct",
        y="Field",
        orientation="h",
        title="Field Completeness (% Non-Null Records)",
        labels={"CompletenessPct": "Completeness (%)", "Field": "Column"},
        color_discrete_sequence=[PRIMARY_BLUE],
        hover_data={"NonNullRows": ":,", "MissingRows": ":,"},
    )
    fig.update_xaxes(range=[0, 105], ticksuffix="%")
    fig.update_layout(hovermode="y unified")
    return _apply_standard_layout(fig, height=340)


def build_rfm_segment_chart(rfm_df: pd.DataFrame) -> go.Figure:
    """Build customer RFM segment distribution chart."""
    seg = (
        rfm_df.groupby("Segment", as_index=False)
        .agg(Customers=("CustomerID", "count"), TotalNetSales=("Monetary", "sum"))
        .sort_values("Customers", ascending=True)
    )
    fig = px.bar(
        seg,
        x="Customers",
        y="Segment",
        orientation="h",
        title="Identified Customers by RFM Segment",
        labels={"Customers": "Customers", "Segment": "Segment"},
        color_discrete_sequence=[TEAL],
        hover_data={"TotalNetSales": ":,.2f"},
    )
    fig.update_layout(hovermode="y unified")
    return _apply_standard_layout(fig, height=340)


def build_returns_trend_chart(trend_df: pd.DataFrame) -> go.Figure:
    """Build monthly or daily returns/cancellations bar chart."""
    fig = px.bar(
        trend_df,
        x="Period",
        y="ReturnsValue",
        title="Returns & Cancellations Value Over Time (GBP)",
        labels={"Period": "Period", "ReturnsValue": "Returns Value (£)"},
        color_discrete_sequence=[CRIMSON],
        hover_data={"NetSales": ":,.2f", "CancellationCount": ":,"},
    )
    fig.update_yaxes(tickprefix="£", separatethousands=True)
    return _apply_standard_layout(fig, height=340)


def build_anomaly_chart(anomaly_df: pd.DataFrame) -> go.Figure:
    """Build daily net revenue chart overlaid with rolling median baseline and statistical flags."""
    fig = go.Figure()

    fig.add_trace(
        go.Scatter(
            x=anomaly_df["Period"],
            y=anomaly_df["NetSales"],
            mode="lines",
            name="Observed Daily Net Sales (£)",
            line=dict(color=PRIMARY_BLUE, width=2),
        )
    )

    if anomaly_df["BaselineMedian"].notna().any():
        fig.add_trace(
            go.Scatter(
                x=anomaly_df["Period"],
                y=anomaly_df["BaselineMedian"],
                mode="lines",
                name="Trailing Rolling Median (£)",
                line=dict(color=SLATE, width=2, dash="dash"),
            )
        )

    flagged = anomaly_df.loc[anomaly_df["IsAnomaly"]]
    if not flagged.empty:
        fig.add_trace(
            go.Scatter(
                x=flagged["Period"],
                y=flagged["NetSales"],
                mode="markers",
                name="Statistical Signal (|z| >= threshold)",
                marker=dict(color=CRIMSON, size=10, symbol="diamond"),
                customdata=flagged[["BaselineMedian", "DeviationGBP", "RobustZScore"]],
                hovertemplate=(
                    "Date: %{x|%Y-%m-%d}<br>"
                    "Observed: £%{y:,.2f}<br>"
                    "Baseline Median: £%{customdata[0]:,.2f}<br>"
                    "Deviation: £%{customdata[1]:+,.2f}<br>"
                    "Robust z-score: %{customdata[2]:.2f}<extra></extra>"
                ),
            )
        )

    fig.update_layout(
        title="Daily Net Sales vs Trailing Rolling Baseline (Statistical Monitor)",
        xaxis_title="Date",
        yaxis_title="Net Sales (£)",
    )
    fig.update_yaxes(tickprefix="£", separatethousands=True)
    return _apply_standard_layout(fig, height=400)
