"""Shared Streamlit session state, sidebar filters, and active dataset context."""

from __future__ import annotations

from datetime import date
from typing import Any

import pandas as pd
import streamlit as st

from src.config import (
    APP_SUBTITLE,
    APP_TITLE,
    CURRENCY_SYMBOL,
    SS_COUNTRIES,
    SS_DATE_RANGE,
    SS_UPLOADED_FINGERPRINT,
    SS_UPLOADED_REJECTED_DF,
    SS_UPLOADED_VALID_DF,
    SS_UPLOAD_ADDED_AT,
    SS_UPLOAD_NAME,
    SS_UPLOAD_SUMMARY,
    UCI_CITATION,
    UCI_DATASET_PAGE,
    UCI_DOI,
    UCI_LICENSE,
)
from src.data_loader import BaselineLoadError, get_cached_baseline_data
from src.transformations import combine_datasets, filter_transactions


def init_session_state() -> None:
    """Initialize required session state keys once per user session."""
    defaults: dict[str, Any] = {
        SS_UPLOADED_VALID_DF: None,
        SS_UPLOADED_REJECTED_DF: None,
        SS_UPLOADED_FINGERPRINT: None,
        SS_UPLOAD_NAME: None,
        SS_UPLOAD_SUMMARY: None,
        SS_UPLOAD_ADDED_AT: None,
        "_active_data_version": None,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def apply_uploaded_batch(
    valid_df: pd.DataFrame,
    rejected_df: pd.DataFrame,
    fingerprint: str,
    filename: str,
    summary: dict[str, Any],
) -> bool:
    """Store validated upload batch in session state if fingerprint is not already active.

    Returns True if applied, False if skipped due to duplicate fingerprint.
    """
    if st.session_state.get(SS_UPLOADED_FINGERPRINT) == fingerprint:
        return False

    st.session_state[SS_UPLOADED_VALID_DF] = valid_df.copy()
    st.session_state[SS_UPLOADED_REJECTED_DF] = rejected_df.copy()
    st.session_state[SS_UPLOADED_FINGERPRINT] = fingerprint
    st.session_state[SS_UPLOAD_NAME] = filename
    st.session_state[SS_UPLOAD_SUMMARY] = dict(summary)
    st.session_state[SS_UPLOAD_ADDED_AT] = pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S")
    # Force filter date bounds to refresh on next run
    st.session_state["_active_data_version"] = None
    return True


def reset_uploaded_batch() -> None:
    """Clear active uploaded batch and return session to historical baseline only."""
    st.session_state[SS_UPLOADED_VALID_DF] = None
    st.session_state[SS_UPLOADED_REJECTED_DF] = None
    st.session_state[SS_UPLOADED_FINGERPRINT] = None
    st.session_state[SS_UPLOAD_NAME] = None
    st.session_state[SS_UPLOAD_SUMMARY] = None
    st.session_state[SS_UPLOAD_ADDED_AT] = None
    st.session_state["_active_data_version"] = None


def format_gbp(value: float) -> str:
    """Format numeric value as GBP currency string."""
    if value < 0:
        return f"-{CURRENCY_SYMBOL}{abs(value):,.2f}"
    return f"{CURRENCY_SYMBOL}{value:,.2f}"


def _sync_filter_defaults(active_df: pd.DataFrame, data_version: str) -> tuple[date, date, list[str]]:
    """Compute active bounds and reset widget-backed filter state when dataset version changes."""
    valid_dates = active_df["InvoiceDateOnly"].dropna()
    min_d = valid_dates.min().date() if not valid_dates.empty else date(2010, 12, 1)
    max_d = valid_dates.max().date() if not valid_dates.empty else date(2011, 12, 9)

    countries = sorted(active_df["Country"].fillna("Unspecified").astype(str).unique().tolist())

    if st.session_state.get("_active_data_version") != data_version:
        st.session_state[SS_DATE_RANGE] = (min_d, max_d)
        existing_countries = st.session_state.get(SS_COUNTRIES, [])
        st.session_state[SS_COUNTRIES] = [c for c in existing_countries if c in countries]
        st.session_state["_active_data_version"] = data_version
    else:
        if SS_DATE_RANGE not in st.session_state:
            st.session_state[SS_DATE_RANGE] = (min_d, max_d)
        else:
            current_range = st.session_state[SS_DATE_RANGE]
            if isinstance(current_range, (tuple, list)) and len(current_range) == 2:
                c_start = max(min_d, min(max_d, current_range[0]))
                c_end = max(c_start, min(max_d, current_range[1]))
                if (c_start, c_end) != tuple(current_range):
                    st.session_state[SS_DATE_RANGE] = (c_start, c_end)
            elif isinstance(current_range, (tuple, list)) and len(current_range) == 1:
                c_only = max(min_d, min(max_d, current_range[0]))
                if c_only != current_range[0]:
                    st.session_state[SS_DATE_RANGE] = (c_only,)
            else:
                st.session_state[SS_DATE_RANGE] = (min_d, max_d)

        if SS_COUNTRIES not in st.session_state:
            st.session_state[SS_COUNTRIES] = []
        else:
            pruned = [c for c in st.session_state[SS_COUNTRIES] if c in countries]
            if pruned != st.session_state[SS_COUNTRIES]:
                st.session_state[SS_COUNTRIES] = pruned

    return min_d, max_d, countries


def load_and_render_sidebar() -> dict[str, Any]:
    """Load baseline, combine active batch, render shared sidebar controls, and return context."""
    init_session_state()

    try:
        with st.spinner("Loading UCI Online Retail historical baseline..."):
            baseline_df, baseline_origin = get_cached_baseline_data()
    except BaselineLoadError as exc:
        st.error("Historical baseline dataset could not be loaded.")
        st.code(str(exc), language="text")
        st.stop()

    uploaded_valid_df = st.session_state.get(SS_UPLOADED_VALID_DF)
    fingerprint = st.session_state.get(SS_UPLOADED_FINGERPRINT)
    upload_name = st.session_state.get(SS_UPLOAD_NAME)
    is_combined = uploaded_valid_df is not None and not uploaded_valid_df.empty

    active_df = combine_datasets(baseline_df, uploaded_valid_df)
    data_version = f"combined:{fingerprint}" if is_combined else "baseline"
    min_d, max_d, available_countries = _sync_filter_defaults(active_df, data_version)

    with st.sidebar:
        st.markdown(f"### {APP_TITLE}")
        st.caption(APP_SUBTITLE)

        st.divider()
        st.markdown("#### Active Data Mode")
        if is_combined:
            st.success(
                f"**Baseline + Uploaded Batch**\n\n"
                f"File: `{upload_name}`\n\n"
                f"+{len(uploaded_valid_df):,} accepted rows\n\n"
                f"SHA-256: `{str(fingerprint)[:12]}...`"
            )
            if st.button(
                "Reset to historical baseline",
                key="sidebar_reset_batch",
                use_container_width=True,
            ):
                reset_uploaded_batch()
                st.rerun()
        else:
            st.info(
                f"**Historical Baseline Only**\n\n"
                f"{len(baseline_df):,} UCI Online Retail rows"
            )

        st.divider()
        st.markdown("#### Global Filters")
        if min_d == max_d:
            st.caption(f"Single active date available: `{min_d}`")
            start_date, end_date = min_d, max_d
        else:
            selected_dates = st.date_input(
                "Invoice date range",
                min_value=min_d,
                max_value=max_d,
                key=SS_DATE_RANGE,
            )
            if isinstance(selected_dates, (tuple, list)):
                if len(selected_dates) == 2:
                    start_date, end_date = selected_dates[0], selected_dates[1]
                elif len(selected_dates) == 1:
                    start_date = end_date = selected_dates[0]
                else:
                    start_date, end_date = min_d, max_d
            else:
                start_date = end_date = selected_dates

        selected_countries = st.multiselect(
            "Countries (leave empty for all)",
            options=available_countries,
            key=SS_COUNTRIES,
        )

        st.divider()
        st.markdown("#### Dataset Attribution")
        st.caption(
            f"{UCI_CITATION}\n\n"
            f"License: **{UCI_LICENSE}** | [UCI Page]({UCI_DATASET_PAGE}) | [DOI]({UCI_DOI})\n\n"
            f"Loaded from: `{baseline_origin}`\n\n"
            "Note: Historical dataset (2010–2011) with session-only simulated CSV batch uploads."
        )

    filtered_df = filter_transactions(
        active_df,
        start_date=start_date,
        end_date=end_date,
        countries=selected_countries if selected_countries else None,
    )

    return {
        "baseline_df": baseline_df,
        "baseline_origin": baseline_origin,
        "uploaded_valid_df": uploaded_valid_df,
        "active_df": active_df,
        "filtered_df": filtered_df,
        "is_combined": is_combined,
        "upload_name": upload_name,
        "fingerprint": fingerprint,
        "start_date": start_date,
        "end_date": end_date,
        "selected_countries": selected_countries,
        "active_min_date": min_d,
        "active_max_date": max_d,
    }


def render_page_header(title: str, description: str, ctx: dict[str, Any]) -> None:
    """Render standardized page title and active dataset status bar."""
    st.title(title)
    st.caption(description)

    mode_label = (
        f"Baseline + Uploaded (`{ctx['upload_name']}`, +{len(ctx['uploaded_valid_df']):,} rows)"
        if ctx["is_combined"]
        else "Historical Baseline Only"
    )
    countries_label = (
        ", ".join(ctx["selected_countries"][:3])
        + (f" +{len(ctx['selected_countries']) - 3} more" if len(ctx["selected_countries"]) > 3 else "")
        if ctx["selected_countries"]
        else "All Countries"
    )
    st.markdown(
        f"**Mode:** {mode_label} &nbsp;|&nbsp; "
        f"**Filter Window:** `{ctx['start_date']}` to `{ctx['end_date']}` &nbsp;|&nbsp; "
        f"**Countries:** {countries_label} &nbsp;|&nbsp; "
        f"**Active Filtered Rows:** `{len(ctx['filtered_df']):,}` / `{len(ctx['active_df']):,}`"
    )
    st.divider()
