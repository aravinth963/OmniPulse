"""Page 1: Executive Overview."""

from __future__ import annotations

import streamlit as st

from src.charts import (
    build_country_chart,
    build_revenue_trend_chart,
    build_top_products_chart,
)
from src.config import TABLE_ROW_LIMIT
from src.metrics import (
    compute_country_performance,
    compute_kpis,
    compute_revenue_trend,
    compute_top_products,
)
from src.transformations import sanitize_csv_formula_cells
from src.ui_state import format_gbp, load_and_render_sidebar, render_page_header

ctx = st.session_state.pop("_omnipulse_ctx", None) or load_and_render_sidebar()
render_page_header(
    "Executive Overview",
    "Core sales, order, customer, and unit KPIs computed dynamically from the active dataset.",
    ctx,
)

filtered_df = ctx["filtered_df"]
if filtered_df.empty:
    st.info(
        "No transaction records match the active date range and country filters. "
        "Adjust the sidebar filters or reset to the full date range."
    )
    st.stop()

kpis = compute_kpis(filtered_df)

col1, col2, col3 = st.columns(3)
col1.metric(
    "Net Sales (GBP)",
    format_gbp(kpis["net_sales"]),
    help="Sum of all LineRevenue (Quantity * UnitPrice), including returns and cancellations.",
)
col2.metric(
    "Positive Sales (GBP)",
    format_gbp(kpis["positive_sales"]),
    help="Sum of LineRevenue on positive revenue lines only.",
)
col3.metric(
    "Returns & Cancellations (GBP)",
    format_gbp(kpis["returns_value"]),
    delta=f"{kpis['return_ratio'] * 100:.1f}% of positive sales",
    delta_color="off",
    help="Absolute value of negative LineRevenue from returns and cancellation invoices.",
)

col4, col5, col6 = st.columns(3)
col4.metric(
    "Non-Cancellation Invoices",
    f"{kpis['invoice_count']:,}",
    delta=f"{kpis['cancellation_invoice_count']:,} cancellation invoices",
    delta_color="off",
    help="Distinct InvoiceNo values not starting with 'C'.",
)
col5.metric(
    "Identified Customers",
    f"{kpis['identified_customers']:,}",
    help="Distinct non-null CustomerID values in the active filtered view.",
)
col6.metric(
    "Positive Units Sold",
    f"{kpis['units_sold']:,.0f}",
    delta=f"{kpis['net_units']:,.0f} net units",
    delta_color="off",
    help="Sum of positive Quantity values; net units also subtracts return quantities.",
)

with st.expander("Metric definitions & accounting notes"):
    st.markdown(
        """
        - **Net Sales (£):** `sum(Quantity * UnitPrice)` across all active filtered lines, including cancellations and negative-quantity returns. It is **not** gross revenue.
        - **Positive Sales (£):** `sum(LineRevenue)` where `LineRevenue > 0`.
        - **Returns & Cancellations (£):** `abs(sum(LineRevenue))` where `LineRevenue < 0`.
        - **Non-Cancellation Invoices:** Count of distinct `InvoiceNo` values not beginning with `C`.
        - **Identified Customers:** Count of distinct non-null `CustomerID` values.
        """
    )

st.subheader("Revenue Trend")
grain = st.radio(
    "Aggregation grain",
    options=["Daily", "Monthly"],
    horizontal=True,
    key="overview_trend_grain",
)
freq = "D" if grain == "Daily" else "M"
trend_df = compute_revenue_trend(filtered_df, freq=freq)

if trend_df.empty:
    st.info("No valid dates available to plot revenue trend.")
else:
    st.plotly_chart(build_revenue_trend_chart(trend_df, freq=freq), use_container_width=True)

left_col, right_col = st.columns(2)
with left_col:
    st.subheader("Top Products")
    top_products = compute_top_products(filtered_df, top_n=10)
    if top_products.empty:
        st.info("No product records in filtered selection.")
    else:
        st.plotly_chart(build_top_products_chart(top_products), use_container_width=True)

with right_col:
    st.subheader("Top Countries")
    top_countries = compute_country_performance(filtered_df, top_n=10)
    if top_countries.empty:
        st.info("No country records in filtered selection.")
    else:
        st.plotly_chart(build_country_chart(top_countries), use_container_width=True)

st.subheader("Export Filtered Data & Trend Summary")
exp1, exp2 = st.columns(2)
with exp1:
    st.download_button(
        label=f"Download filtered transactions CSV ({len(filtered_df):,} rows)",
        data=sanitize_csv_formula_cells(filtered_df).to_csv(index=False).encode("utf-8"),
        file_name="omnipulse_filtered_transactions.csv",
        mime="text/csv",
        use_container_width=True,
    )
with exp2:
    st.download_button(
        label=f"Download {grain.lower()} revenue summary CSV ({len(trend_df):,} rows)",
        data=trend_df.to_csv(index=False).encode("utf-8"),
        file_name=f"omnipulse_{grain.lower()}_trend.csv",
        mime="text/csv",
        use_container_width=True,
    )

with st.expander(f"Sample filtered transactions (first {min(TABLE_ROW_LIMIT, len(filtered_df))} rows)"):
    st.dataframe(filtered_df.head(TABLE_ROW_LIMIT), use_container_width=True, hide_index=True)
