"""OmniPulse Streamlit application entrypoint."""

from __future__ import annotations

import streamlit as st

from src.config import APP_TITLE
from src.ui_state import load_and_render_sidebar

st.set_page_config(
    page_title=f"{APP_TITLE} — Retail Data Integration & Analytics",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

pages = [
    st.Page("pages/1_Executive_Overview.py", title="Executive Overview", icon="📊", default=True),
    st.Page("pages/2_Data_Ingestion.py", title="Data Ingestion", icon="📥"),
    st.Page("pages/3_Data_Quality.py", title="Data Quality", icon="🛡️"),
    st.Page("pages/4_Business_Insights.py", title="Business Insights", icon="💡"),
    st.Page("pages/5_Anomaly_Monitor.py", title="Anomaly Monitor", icon="📈"),
]

navigation = st.navigation(pages)
st.session_state["_omnipulse_ctx"] = load_and_render_sidebar()
navigation.run()
