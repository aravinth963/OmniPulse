"""Page 5: Anomaly Monitor — Daily Net Revenue Statistical Signals."""

from __future__ import annotations

import streamlit as st

from src.anomaly import detect_daily_anomalies
from src.charts import build_anomaly_chart
from src.config import ANOMALY_MIN_DAYS, ANOMALY_WINDOW_DAYS, ANOMALY_Z_THRESHOLD
from src.ui_state import format_gbp, load_and_render_sidebar, render_page_header

ctx = st.session_state.pop("_omnipulse_ctx", None) or load_and_render_sidebar()
render_page_header(
    "Anomaly Monitor",
    "Daily net revenue monitoring against a trailing rolling median and MAD baseline.",
    ctx,
)

st.info(
    "Statistical signal notice: Flagged dates indicate unusual daily net-revenue deviations "
    "relative to the trailing rolling baseline. They are prompts for review, not proof of root cause or fraud."
)

filtered_df = ctx["filtered_df"]
if filtered_df.empty:
    st.info("No transactions match the current date and country filters.")
    st.stop()

ctrl1, ctrl2 = st.columns(2)
with ctrl1:
    window_days = st.slider(
        "Trailing rolling baseline window (days)",
        min_value=7,
        max_value=30,
        value=ANOMALY_WINDOW_DAYS,
        step=1,
    )
with ctrl2:
    z_threshold = st.slider(
        "Robust |z-score| threshold",
        min_value=2.0,
        max_value=4.5,
        value=ANOMALY_Z_THRESHOLD,
        step=0.5,
    )

anomaly_df, meta = detect_daily_anomalies(
    filtered_df,
    min_history_days=ANOMALY_MIN_DAYS,
    window_days=window_days,
    z_threshold=z_threshold,
)

if meta["status"] == "insufficient_history":
    st.warning(meta["message"])
    st.subheader("Available Daily Observations")
    st.dataframe(
        anomaly_df[["Period", "NetSales", "PositiveSales", "ReturnsValue", "InvoiceCount"]],
        use_container_width=True,
        hide_index=True,
    )
    st.stop()

flagged = anomaly_df.loc[anomaly_df["IsAnomaly"]].copy()
max_pos_dev = anomaly_df["DeviationGBP"].max() if anomaly_df["DeviationGBP"].notna().any() else 0.0
max_neg_dev = anomaly_df["DeviationGBP"].min() if anomaly_df["DeviationGBP"].notna().any() else 0.0

m1, m2, m3, m4 = st.columns(4)
m1.metric("Daily Observations", f"{meta['daily_observations']:,}")
m2.metric("Flagged Statistical Signals", f"{meta['anomaly_count']:,}")
m3.metric("Largest Positive Deviation", format_gbp(float(max_pos_dev)))
m4.metric("Largest Negative Deviation", format_gbp(float(max_neg_dev)))

st.plotly_chart(build_anomaly_chart(anomaly_df), use_container_width=True)

st.subheader("Flagged Dates")
if flagged.empty:
    st.success(
        f"No daily net-revenue observations exceeded |robust z-score| >= {z_threshold:.1f} "
        f"with a {window_days}-day trailing baseline."
    )
else:
    display_cols = [
        "Period",
        "NetSales",
        "BaselineMedian",
        "DeviationGBP",
        "RobustZScore",
        "SignalDirection",
        "InvoiceCount",
    ]
    st.dataframe(
        flagged[display_cols].sort_values("Period", ascending=False),
        use_container_width=True,
        hide_index=True,
    )

with st.expander("Full daily anomaly monitor table & CSV export"):
    st.dataframe(anomaly_df, use_container_width=True, hide_index=True)
    st.download_button(
        label=f"Download daily anomaly monitor CSV ({len(anomaly_df):,} days)",
        data=anomaly_df.to_csv(index=False).encode("utf-8"),
        file_name="omnipulse_daily_anomaly_monitor.csv",
        mime="text/csv",
    )
