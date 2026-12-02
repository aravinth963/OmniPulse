"""Page 4: Business Insights — Products, Countries, Returns, RFM, and Rule-Based Recommendations."""

from __future__ import annotations

import streamlit as st

from src.charts import (
    build_country_chart,
    build_returns_trend_chart,
    build_rfm_segment_chart,
    build_top_products_chart,
)
from src.config import PREVIEW_ROW_LIMIT
from src.insights import generate_recommendations
from src.metrics import (
    compute_country_performance,
    compute_customer_rfm,
    compute_kpis,
    compute_revenue_trend,
    compute_top_products,
)
from src.transformations import sanitize_csv_formula_cells
from src.ui_state import format_gbp, load_and_render_sidebar, render_page_header

ctx = st.session_state.pop("_omnipulse_ctx", None) or load_and_render_sidebar()
render_page_header(
    "Business Insights",
    "Product & country performance, returns analysis, customer RFM summary, and evidence-based recommendations.",
    ctx,
)

filtered_df = ctx["filtered_df"]
if filtered_df.empty:
    st.info("No transactions match the current date and country filters.")
    st.stop()

tab_perf, tab_returns, tab_rfm, tab_recs = st.tabs(
    [
        "Products & Countries",
        "Returns & Cancellations",
        "Customer RFM",
        "Recommendations",
    ]
)

with tab_perf:
    top_n = st.slider("Top N items to display", min_value=5, max_value=25, value=10, step=5)
    products_df = compute_top_products(filtered_df, top_n=top_n)
    countries_df = compute_country_performance(filtered_df)

    c1, c2 = st.columns(2)
    with c1:
        st.plotly_chart(build_top_products_chart(products_df), use_container_width=True)
        st.dataframe(products_df, use_container_width=True, hide_index=True)
    with c2:
        st.plotly_chart(build_country_chart(countries_df.head(top_n)), use_container_width=True)
        st.dataframe(countries_df.head(top_n), use_container_width=True, hide_index=True)

    st.download_button(
        label="Download country performance summary CSV",
        data=sanitize_csv_formula_cells(countries_df).to_csv(index=False).encode("utf-8"),
        file_name="omnipulse_country_performance.csv",
        mime="text/csv",
    )

with tab_returns:
    kpis = compute_kpis(filtered_df)
    r1, r2, r3 = st.columns(3)
    r1.metric("Positive Sales", format_gbp(kpis["positive_sales"]))
    r2.metric("Returns & Cancellations", format_gbp(kpis["returns_value"]))
    r3.metric("Return Ratio", f"{kpis['return_ratio'] * 100:.2f}%")

    monthly_trend = compute_revenue_trend(filtered_df, freq="M")
    if not monthly_trend.empty:
        st.plotly_chart(build_returns_trend_chart(monthly_trend), use_container_width=True)

    all_products = compute_top_products(filtered_df, top_n=200)
    returned_products = (
        all_products.loc[all_products["ReturnsValue"] > 0]
        .sort_values("ReturnsValue", ascending=False)
        .head(15)
    )
    st.subheader("Top Products by Returns & Cancellation Value")
    if returned_products.empty:
        st.info("No negative-revenue return or cancellation lines in the current filtered view.")
    else:
        st.dataframe(returned_products, use_container_width=True, hide_index=True)

with tab_rfm:
    rfm_df, rfm_meta = compute_customer_rfm(filtered_df)
    if rfm_meta["status"] == "empty":
        st.info(
            "No rows with a non-null CustomerID exist in the current filtered view. "
            f"({rfm_meta['excluded_null_customer_rows']:,} anonymous rows excluded.)"
        )
    else:
        method_desc = (
            "Quantile ranks (1–4) across Recency, Frequency, and Monetary"
            if rfm_meta["segmentation_method"] == "quantile"
            else "Small-sample rule fallback (< 12 identified customers)"
        )
        st.caption(
            f"Identified customers: **{rfm_meta['customer_count']:,}** | "
            f"Reference date: **`{rfm_meta['reference_date'].date()}`** | "
            f"Excluded null-CustomerID rows: **{rfm_meta['excluded_null_customer_rows']:,}** | "
            f"Method: **{method_desc}**"
        )
        st.info(
            "RFM segments are descriptive heuristics computed from active net sales, non-cancellation "
            "invoice frequency, and recency relative to the maximum active date—not ground-truth labels."
        )
        st.plotly_chart(build_rfm_segment_chart(rfm_df), use_container_width=True)
        st.dataframe(rfm_df.head(PREVIEW_ROW_LIMIT), use_container_width=True, hide_index=True)
        st.download_button(
            label=f"Download customer RFM summary CSV ({len(rfm_df):,} customers)",
            data=sanitize_csv_formula_cells(rfm_df).to_csv(index=False).encode("utf-8"),
            file_name="omnipulse_customer_rfm.csv",
            mime="text/csv",
        )

with tab_recs:
    st.caption(
        "Deterministic rule-based recommendations generated strictly from current active metrics "
        "and explicit thresholds. No external LLM or causal inference is used."
    )
    recs = generate_recommendations(filtered_df)
    for rec in recs:
        with st.container(border=True):
            st.markdown(f"**[{rec['severity']}] {rec['title']}**")
            st.markdown(
                f"- **Metric:** `{rec['metric_name']}` = **{rec['observed_value']}** "
                f"(Threshold: `{rec['threshold']}`)"
            )
            st.markdown(f"- **Evidence:** {rec['evidence']}")
            st.markdown(f"- **Suggested Action:** {rec['action']}")
