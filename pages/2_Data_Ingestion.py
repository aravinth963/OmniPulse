"""Page 2: Data Ingestion — CSV Upload, Preview, Validation, Append, and Reset."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.config import (
    MAX_UPLOAD_MB,
    PREVIEW_ROW_LIMIT,
    REQUIRED_COLUMNS,
    SS_UPLOADED_FINGERPRINT,
    SS_UPLOADED_REJECTED_DF,
    SS_UPLOAD_ADDED_AT,
    SS_UPLOAD_NAME,
    SS_UPLOAD_SUMMARY,
)
from src.transformations import sanitize_csv_formula_cells
from src.ui_state import (
    apply_uploaded_batch,
    load_and_render_sidebar,
    render_page_header,
    reset_uploaded_batch,
)
from src.validation import (
    compute_file_fingerprint,
    generate_csv_template_bytes,
    validate_csv_upload,
)

ctx = st.session_state.pop("_omnipulse_ctx", None) or load_and_render_sidebar()
render_page_header(
    "Data Ingestion",
    "Upload a new transaction CSV batch, inspect validation results, and confirm append to the active session.",
    ctx,
)

with st.expander("Schema contract & CSV upload template", expanded=False):
    st.markdown(
        f"""
        Uploaded `.csv` files (up to **{MAX_UPLOAD_MB} MB**) must contain these 8 required columns:
        `{', '.join(REQUIRED_COLUMNS)}`

        - **Preserved business events:** Cancellation invoices (`InvoiceNo` starting with `C`) and negative `Quantity` returns are retained and tracked separately.
        - **Warnings (retained):** Missing `Description`, `CustomerID`, or `Country` are allowed and reported in Data Quality.
        - **Hard rejections (excluded):** Missing `InvoiceNo`/`StockCode`, unparseable `InvoiceDate`, non-numeric or zero `Quantity`, or non-numeric/null/negative `UnitPrice`.
        - **Session scope:** Appended rows apply only to the current browser session; the historical baseline is never mutated.
        """
    )
    st.download_button(
        label="Download sample CSV template",
        data=generate_csv_template_bytes(),
        file_name="omnipulse_upload_template.csv",
        mime="text/csv",
    )

st.subheader("1. Active Session Batch Status")
if ctx["is_combined"]:
    active_summary = st.session_state.get(SS_UPLOAD_SUMMARY) or {}
    st.success(
        f"Active batch: **`{ctx['upload_name']}`** | "
        f"Accepted rows: **{len(ctx['uploaded_valid_df']):,}** | "
        f"Rejected rows: **{active_summary.get('rejected_rows', 0):,}** | "
        f"Fingerprint: `{str(ctx['fingerprint'])[:16]}...` | "
        f"Added: `{st.session_state.get(SS_UPLOAD_ADDED_AT)}`"
    )
    if st.button("Reset to historical baseline", key="ingestion_reset_btn"):
        reset_uploaded_batch()
        st.rerun()
else:
    st.info("No uploaded batch is currently active. All analytics reflect the historical UCI baseline only.")

st.subheader("2. Upload & Validate New CSV Batch")
uploaded_file = st.file_uploader(
    "Select a transaction CSV file",
    type=["csv"],
    accept_multiple_files=False,
    help="New valid uploads replace any prior active uploaded batch for this session after confirmation.",
)

if uploaded_file is not None:
    file_bytes = uploaded_file.getvalue()
    fingerprint = compute_file_fingerprint(file_bytes)

    try:
        result, raw_preview_df = validate_csv_upload(
            file_bytes,
            filename=uploaded_file.name,
            baseline_df=ctx["baseline_df"],
        )
    except ValueError as exc:
        st.error(f"Upload failed: {exc}")
        st.stop()

    st.caption(
        f"File: `{uploaded_file.name}` ({len(file_bytes) / 1024:.1f} KB) | "
        f"SHA-256: `{fingerprint[:16]}...`"
    )

    if not result.schema_valid:
        st.error(result.error_message or "Schema validation failed.")
        st.markdown(
            f"**Required columns:** `{', '.join(REQUIRED_COLUMNS)}`  \n"
            f"**Missing columns:** `{', '.join(result.missing_columns)}`"
        )
        with st.expander("Raw header & preview"):
            st.dataframe(raw_preview_df.head(PREVIEW_ROW_LIMIT), use_container_width=True, hide_index=True)
        st.stop()

    if result.extra_columns:
        st.warning(
            f"Extra columns not in canonical schema will be ignored during integration: "
            f"`{', '.join(result.extra_columns)}`"
        )

    summary = result.summary
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Uploaded Rows", f"{summary['total_rows']:,}")
    m2.metric("Valid Rows", f"{summary['valid_rows']:,}")
    m3.metric("Rejected Rows", f"{summary['rejected_rows']:,}")
    m4.metric(
        "Cancellations / Neg Qty (Retained)",
        f"{summary['cancellation_count']:,} / {summary['negative_quantity_count']:,}",
    )

    w1, w2, w3, w4 = st.columns(4)
    w1.metric("Missing CustomerID (Retained)", f"{summary['missing_customer_id_count']:,}")
    w2.metric("Missing Description (Retained)", f"{summary['missing_description_count']:,}")
    w3.metric("Duplicates Within Upload", f"{summary['duplicate_within_upload_count']:,}")
    w4.metric("Matches Against Baseline", f"{summary['duplicate_against_baseline_count']:,}")

    tab_valid, tab_rejected, tab_raw = st.tabs(
        [
            f"Valid Preview ({summary['valid_rows']:,})",
            f"Rejected Rows ({summary['rejected_rows']:,})",
            f"Raw Upload Preview ({summary['total_rows']:,})",
        ]
    )

    with tab_valid:
        if result.valid_df.empty:
            st.warning("No valid rows passed validation.")
        else:
            st.dataframe(
                result.valid_df.head(PREVIEW_ROW_LIMIT),
                use_container_width=True,
                hide_index=True,
            )

    with tab_rejected:
        if result.rejected_df.empty:
            st.success("Zero rows were rejected.")
        else:
            reason_df = pd.DataFrame(
                [
                    {"RejectionReason": k, "RowCount": v}
                    for k, v in summary["rejection_reason_counts"].items()
                ]
            ).sort_values("RowCount", ascending=False)
            st.markdown("**Rejection Reason Breakdown**")
            st.dataframe(reason_df, use_container_width=True, hide_index=True)

            st.markdown(f"**Sample Rejected Rows (showing up to {PREVIEW_ROW_LIMIT})**")
            st.dataframe(
                result.rejected_df.head(PREVIEW_ROW_LIMIT),
                use_container_width=True,
                hide_index=True,
            )
            st.download_button(
                label=f"Download all rejected rows CSV ({len(result.rejected_df):,} rows)",
                data=sanitize_csv_formula_cells(result.rejected_df).to_csv(index=False).encode("utf-8"),
                file_name="omnipulse_rejected_rows.csv",
                mime="text/csv",
            )

    with tab_raw:
        st.dataframe(
            raw_preview_df.head(PREVIEW_ROW_LIMIT),
            use_container_width=True,
            hide_index=True,
        )

    st.subheader("3. Confirm Session Integration")
    already_active = st.session_state.get(SS_UPLOADED_FINGERPRINT) == fingerprint

    if already_active:
        st.info(
            "This exact upload (matching SHA-256 fingerprint) is already appended to the active session. "
            "Duplicate appends on rerun or re-upload are prevented automatically."
        )
    elif result.valid_df.empty:
        st.warning("There are 0 valid rows to append. Fix the CSV issues or try another file.")
    else:
        if st.button(
            f"Add {len(result.valid_df):,} valid rows to active session",
            type="primary",
            key="confirm_append_btn",
        ):
            applied = apply_uploaded_batch(
                valid_df=result.valid_df,
                rejected_df=result.rejected_df,
                fingerprint=fingerprint,
                filename=uploaded_file.name,
                summary=summary,
            )
            if applied:
                st.rerun()

# Show last session rejected rows if user navigates back after appending
last_rejected = st.session_state.get(SS_UPLOADED_REJECTED_DF)
if uploaded_file is None and last_rejected is not None and not last_rejected.empty:
    with st.expander(f"Last appended batch rejected rows ({len(last_rejected):,})"):
        st.dataframe(last_rejected.head(PREVIEW_ROW_LIMIT), use_container_width=True, hide_index=True)
