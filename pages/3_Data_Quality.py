"""Page 3: Data Quality — Completeness, Duplicates, Cancellations, and Rejected Rows."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.charts import build_completeness_chart
from src.config import PREVIEW_ROW_LIMIT, SS_UPLOADED_REJECTED_DF, SS_UPLOAD_SUMMARY
from src.metrics import compute_data_quality_summary
from src.transformations import compute_duplicate_mask, sanitize_csv_formula_cells
from src.ui_state import load_and_render_sidebar, render_page_header

ctx = st.session_state.pop("_omnipulse_ctx", None) or load_and_render_sidebar()
render_page_header(
    "Data Quality",
    "Field completeness, duplicate line detection, cancellation/return counts, and validation issue records.",
    ctx,
)

filtered_df = ctx["filtered_df"]
quality, completeness_df = compute_data_quality_summary(filtered_df)

c1, c2, c3, c4 = st.columns(4)
c1.metric(
    "Active Filtered Rows",
    f"{quality['total_rows']:,}",
    delta=f"{quality['uploaded_rows']:,} uploaded / {quality['baseline_rows']:,} baseline",
    delta_color="off",
)
c2.metric(
    "Exact Duplicate Lines",
    f"{quality['duplicate_line_count']:,}",
    help="Matched on InvoiceNo + StockCode + InvoiceDate + Quantity + UnitPrice (beyond first occurrence).",
)
c3.metric(
    "Missing CustomerID Rows",
    f"{quality['missing_customer_id_count']:,}",
    help="Retained in sales totals; excluded from customer RFM segmentation.",
)
c4.metric(
    "Cancellation / Negative Qty Lines",
    f"{quality['cancellation_line_count']:,} / {quality['negative_quantity_count']:,}",
    help="Retained as valid return/cancellation business events.",
)

if filtered_df.empty:
    st.info("No rows match the active filters.")
else:
    left, right = st.columns([1.2, 1])
    with left:
        st.plotly_chart(build_completeness_chart(completeness_df), use_container_width=True)
    with right:
        st.subheader("Completeness by Column")
        st.dataframe(completeness_df, use_container_width=True, hide_index=True)

    st.subheader("Integrity & Classification Summary")
    checks_df = pd.DataFrame(
        [
            {"Check": "Missing CustomerID (warning, retained)", "AffectedRows": quality["missing_customer_id_count"]},
            {"Check": "Missing Description (warning, retained)", "AffectedRows": quality["missing_description_count"]},
            {"Check": "Missing Country (warning, retained)", "AffectedRows": quality["missing_country_count"]},
            {"Check": "Exact Duplicate Transaction Lines", "AffectedRows": quality["duplicate_line_count"]},
            {"Check": "Cancellation Invoices (InvoiceNo starts with 'C')", "AffectedRows": quality["cancellation_line_count"]},
            {"Check": "Negative Quantity Lines", "AffectedRows": quality["negative_quantity_count"]},
            {"Check": "Zero UnitPrice Lines", "AffectedRows": quality["zero_price_count"]},
            {"Check": "Negative UnitPrice Lines", "AffectedRows": quality["negative_price_count"]},
            {"Check": "Unparseable InvoiceDate Lines", "AffectedRows": quality["invalid_date_count"]},
        ]
    )
    st.dataframe(checks_df, use_container_width=True, hide_index=True)

    st.subheader("Export Data Quality Report")
    report_export = completeness_df.copy()
    report_export["ReportSection"] = "FieldCompleteness"
    checks_export = checks_df.rename(columns={"Check": "Field", "AffectedRows": "MissingRows"}).copy()
    checks_export["NonNullRows"] = quality["total_rows"] - checks_export["MissingRows"]
    checks_export["CompletenessPct"] = (
        (checks_export["NonNullRows"] / quality["total_rows"]) * 100.0 if quality["total_rows"] > 0 else 0.0
    ).round(2)
    checks_export["ReportSection"] = "QualityCheck"
    combined_report = pd.concat([report_export, checks_export], ignore_index=True)

    st.download_button(
        label="Download data quality report CSV",
        data=combined_report.to_csv(index=False).encode("utf-8"),
        file_name="omnipulse_data_quality_report.csv",
        mime="text/csv",
    )

    st.subheader("Sample Issue & Special-Event Records")
    dup_mask = compute_duplicate_mask(filtered_df)
    tab_dup, tab_cancel, tab_missing_cust, tab_rejected = st.tabs(
        [
            f"Duplicate Lines ({int(dup_mask.sum()):,})",
            f"Cancellations / Neg Qty ({int(filtered_df['IsReturnOrNegativeLine'].sum()):,})",
            f"Missing CustomerID ({quality['missing_customer_id_count']:,})",
            "Active Upload Rejections",
        ]
    )

    with tab_dup:
        dup_rows = filtered_df.loc[dup_mask]
        if dup_rows.empty:
            st.success("No exact duplicate lines in the current filtered view.")
        else:
            st.dataframe(dup_rows.head(PREVIEW_ROW_LIMIT), use_container_width=True, hide_index=True)

    with tab_cancel:
        ret_rows = filtered_df.loc[filtered_df["IsReturnOrNegativeLine"]]
        if ret_rows.empty:
            st.info("No cancellations or negative-quantity lines in the current filtered view.")
        else:
            st.dataframe(ret_rows.head(PREVIEW_ROW_LIMIT), use_container_width=True, hide_index=True)

    with tab_missing_cust:
        mc_rows = filtered_df.loc[filtered_df["CustomerID"].isna()]
        if mc_rows.empty:
            st.success("All rows in the current filtered view have a CustomerID.")
        else:
            st.dataframe(mc_rows.head(PREVIEW_ROW_LIMIT), use_container_width=True, hide_index=True)

    with tab_rejected:
        rejected_df = st.session_state.get(SS_UPLOADED_REJECTED_DF)
        upload_summary = st.session_state.get(SS_UPLOAD_SUMMARY)
        if rejected_df is None or rejected_df.empty:
            if upload_summary:
                st.success("The active uploaded batch had 0 rejected rows.")
            else:
                st.info("No uploaded batch is currently active in this session.")
        else:
            st.dataframe(rejected_df.head(PREVIEW_ROW_LIMIT), use_container_width=True, hide_index=True)
            st.download_button(
                label="Download rejected rows CSV",
                data=sanitize_csv_formula_cells(rejected_df).to_csv(index=False).encode("utf-8"),
                file_name="omnipulse_rejected_rows.csv",
                mime="text/csv",
            )
