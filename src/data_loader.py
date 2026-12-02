"""Historical UCI Online Retail baseline loader with local fallback and Streamlit caching."""

from __future__ import annotations

import io
from pathlib import Path
import urllib.error
import urllib.request

import pandas as pd
import streamlit as st

from src.config import LOCAL_BASELINE_PATH, UCI_DIRECT_XLSX_URL
from src.transformations import prepare_canonical_transactions


class BaselineLoadError(RuntimeError):
    """Raised when the historical baseline cannot be loaded locally or remotely."""


_EXCEL_DTYPES = {
    "InvoiceNo": str,
    "StockCode": str,
    "Description": str,
    "CustomerID": str,
    "Country": str,
}


def load_baseline_from_source(
    local_path: Path = LOCAL_BASELINE_PATH,
    remote_url: str = UCI_DIRECT_XLSX_URL,
    timeout_seconds: int = 60,
) -> tuple[pd.DataFrame, str]:
    """Load and normalize the UCI Online Retail baseline from local file or remote URL.

    Returns (canonical_df, origin_description).
    Raises BaselineLoadError with actionable fallback instructions on failure.
    """
    if local_path.exists() and local_path.is_file():
        try:
            raw_df = pd.read_excel(
                local_path,
                sheet_name=0,
                dtype=_EXCEL_DTYPES,
                engine="openpyxl",
            )
            canonical_df = prepare_canonical_transactions(
                raw_df, source_label="historical_baseline"
            )
            return canonical_df, f"Local file ({local_path})"
        except Exception as exc:
            raise BaselineLoadError(
                f"Found local workbook at {local_path}, but failed to read it: {exc}"
            ) from exc

    try:
        request = urllib.request.Request(
            remote_url,
            headers={"User-Agent": "OmniPulse-Streamlit/1.0"},
        )
        with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
            workbook_bytes = response.read()
        raw_df = pd.read_excel(
            io.BytesIO(workbook_bytes),
            sheet_name=0,
            dtype=_EXCEL_DTYPES,
            engine="openpyxl",
        )
        canonical_df = prepare_canonical_transactions(
            raw_df, source_label="historical_baseline"
        )
        return canonical_df, f"UCI remote download ({remote_url})"
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        raise BaselineLoadError(
            "Unable to download the UCI Online Retail baseline automatically.\n\n"
            f"Reason: {exc}\n\n"
            "Fallback instructions:\n"
            f"1. Download Online Retail.xlsx from {remote_url}\n"
            f"2. Save it locally as: {local_path}\n"
            "3. Reload the application."
        ) from exc


@st.cache_data(show_spinner=False)
def get_cached_baseline_data() -> tuple[pd.DataFrame, str]:
    """Cached Streamlit wrapper that loads the immutable historical baseline once."""
    return load_baseline_from_source()
