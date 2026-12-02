"""Schema normalization, derived column creation, and dataset combination logic."""

from __future__ import annotations

from datetime import date
import re
from typing import Iterable

import numpy as np
import pandas as pd

from src.config import DEDUP_COMPOSITE_KEY, REQUIRED_COLUMNS

_NULL_LIKE_STRINGS = {"", "nan", "none", "null", "nat", "<na>", "na"}


def _clean_string_series(
    series: pd.Series,
    *,
    strip_trailing_dot_zero: bool = False,
) -> pd.Series:
    """Normalize an identifier or text series into trimmed strings with pd.NA for nulls."""
    if series.empty:
        return pd.Series(pd.array([], dtype="string"), index=series.index)

    # Preserve nulls before string conversion
    is_null = series.isna()
    as_str = series.astype("string").str.strip()

    if strip_trailing_dot_zero:
        # Excel/CSV numeric coercion can turn 17850 into "17850.0"
        as_str = as_str.str.replace(r"^(\d+)\.0$", r"\1", regex=True)

    lowered = as_str.str.lower()
    is_null = is_null | as_str.isna() | lowered.isin(_NULL_LIKE_STRINGS)
    return as_str.where(~is_null, pd.NA)


def normalize_schema(
    df: pd.DataFrame,
    source_label: str = "historical_baseline",
) -> pd.DataFrame:
    """Return a copy of `df` normalized to the canonical OmniPulse transaction schema.

    Raises ValueError if any required column is missing.
    """
    out = df.copy()
    out.columns = [str(col).strip() for col in out.columns]

    missing = [col for col in REQUIRED_COLUMNS if col not in out.columns]
    if missing:
        raise ValueError(f"Missing required columns: {', '.join(missing)}")

    # Keep only canonical columns in canonical order
    out = out[REQUIRED_COLUMNS].copy()

    out["InvoiceNo"] = _clean_string_series(
        out["InvoiceNo"],
        strip_trailing_dot_zero=pd.api.types.is_numeric_dtype(df["InvoiceNo"])
        if "InvoiceNo" in df.columns
        else False,
    )
    out["StockCode"] = _clean_string_series(
        out["StockCode"],
        strip_trailing_dot_zero=pd.api.types.is_numeric_dtype(df["StockCode"])
        if "StockCode" in df.columns
        else False,
    )
    out["Description"] = _clean_string_series(out["Description"])
    out["CustomerID"] = _clean_string_series(
        out["CustomerID"], strip_trailing_dot_zero=True
    )
    out["Country"] = _clean_string_series(out["Country"])

    out["Quantity"] = pd.to_numeric(out["Quantity"], errors="coerce")
    out["UnitPrice"] = pd.to_numeric(out["UnitPrice"], errors="coerce")
    out["InvoiceDate"] = pd.to_datetime(out["InvoiceDate"], errors="coerce")
    out["SourceBatch"] = pd.Series(source_label, index=out.index, dtype="string")

    return out


def add_derived_fields(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of `df` enriched with canonical analytical fields."""
    out = df.copy()

    qty = pd.to_numeric(out["Quantity"], errors="coerce").astype("float64")
    price = pd.to_numeric(out["UnitPrice"], errors="coerce").astype("float64")
    out["LineRevenue"] = qty * price

    invoice_str = out["InvoiceNo"].fillna("").astype(str).str.strip().str.upper()
    out["IsCancellation"] = invoice_str.str.startswith("C")
    out["IsReturnOrNegativeLine"] = (qty < 0) | out["IsCancellation"]

    dates = pd.to_datetime(out["InvoiceDate"], errors="coerce")
    out["InvoiceDateOnly"] = dates.dt.floor("D")
    out["InvoiceMonth"] = dates.dt.strftime("%Y-%m").astype("string")

    return out


def prepare_canonical_transactions(
    df: pd.DataFrame,
    source_label: str = "historical_baseline",
) -> pd.DataFrame:
    """Normalize schema and compute derived analytical fields on a fresh copy."""
    normalized = normalize_schema(df, source_label=source_label)
    return add_derived_fields(normalized)


def compute_duplicate_mask(
    df: pd.DataFrame,
    subset: Iterable[str] = DEDUP_COMPOSITE_KEY,
) -> pd.Series:
    """Return boolean mask marking exact duplicate lines beyond their first occurrence."""
    if df.empty:
        return pd.Series(dtype=bool, index=df.index)
    cols = list(subset)
    return df.duplicated(subset=cols, keep="first")


def combine_datasets(
    baseline_df: pd.DataFrame,
    uploaded_df: pd.DataFrame | None,
) -> pd.DataFrame:
    """Return a new DataFrame combining immutable baseline and optional uploaded batch."""
    if uploaded_df is None or uploaded_df.empty:
        return baseline_df.copy()

    combined = pd.concat([baseline_df, uploaded_df], ignore_index=True)
    return combined


def filter_transactions(
    df: pd.DataFrame,
    start_date: date | None = None,
    end_date: date | None = None,
    countries: list[str] | None = None,
) -> pd.DataFrame:
    """Filter transactions by inclusive date range and optional country list."""
    if df.empty:
        return df.copy()

    mask = pd.Series(True, index=df.index)

    if start_date is not None:
        start_ts = pd.Timestamp(start_date)
        mask &= df["InvoiceDateOnly"] >= start_ts

    if end_date is not None:
        end_ts = pd.Timestamp(end_date)
        mask &= df["InvoiceDateOnly"] <= end_ts

    if countries:
        country_series = df["Country"].fillna("Unspecified").astype(str)
        mask &= country_series.isin(countries)

    return df.loc[mask].copy()


def sanitize_csv_formula_cells(df: pd.DataFrame) -> pd.DataFrame:
    """Prevent CSV formula injection on exported string columns."""
    out = df.copy()
    formula_pattern = re.compile(r"^[=+\-@]")
    for col in out.columns:
        if pd.api.types.is_string_dtype(out[col]) or out[col].dtype == object:
            out[col] = out[col].apply(
                lambda v: f"'{v}"
                if isinstance(v, str) and formula_pattern.match(v)
                else v
            )
    return out
