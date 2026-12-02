"""Pure business metric calculations, RFM customer summaries, and data-quality metrics."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from src.config import REQUIRED_COLUMNS
from src.transformations import compute_duplicate_mask


def compute_kpis(df: pd.DataFrame) -> dict[str, Any]:
    """Compute canonical retail KPIs from an active transaction DataFrame."""
    if df.empty:
        return {
            "net_sales": 0.0,
            "positive_sales": 0.0,
            "returns_value": 0.0,
            "invoice_count": 0,
            "cancellation_invoice_count": 0,
            "identified_customers": 0,
            "units_sold": 0.0,
            "net_units": 0.0,
            "total_rows": 0,
            "return_ratio": 0.0,
            "min_date": None,
            "max_date": None,
        }

    rev = df["LineRevenue"]
    qty = df["Quantity"]
    is_cancel = df["IsCancellation"].fillna(False)

    positive_sales = float(rev[rev > 0].sum())
    returns_value = float(abs(rev[rev < 0].sum()))
    net_sales = float(rev.sum())

    invoice_count = int(df.loc[~is_cancel, "InvoiceNo"].dropna().nunique())
    cancellation_invoice_count = int(df.loc[is_cancel, "InvoiceNo"].dropna().nunique())
    identified_customers = int(df["CustomerID"].dropna().nunique())

    units_sold = float(qty[qty > 0].sum())
    net_units = float(qty.sum())
    return_ratio = returns_value / positive_sales if positive_sales > 0 else 0.0

    valid_dates = df["InvoiceDateOnly"].dropna()
    min_date = valid_dates.min() if not valid_dates.empty else None
    max_date = valid_dates.max() if not valid_dates.empty else None

    return {
        "net_sales": net_sales,
        "positive_sales": positive_sales,
        "returns_value": returns_value,
        "invoice_count": invoice_count,
        "cancellation_invoice_count": cancellation_invoice_count,
        "identified_customers": identified_customers,
        "units_sold": units_sold,
        "net_units": net_units,
        "total_rows": int(len(df)),
        "return_ratio": return_ratio,
        "min_date": min_date,
        "max_date": max_date,
    }


def compute_revenue_trend(df: pd.DataFrame, freq: str = "D") -> pd.DataFrame:
    """Aggregate sales, returns, invoices, and units at daily ('D') or monthly ('M') grain."""
    cols = [
        "Period",
        "NetSales",
        "PositiveSales",
        "ReturnsValue",
        "InvoiceCount",
        "CancellationCount",
        "UnitsSold",
        "LineCount",
    ]
    if df.empty:
        return pd.DataFrame(columns=cols)

    if freq not in ("D", "M"):
        raise ValueError("freq must be 'D' or 'M'")

    work = df.copy()
    period_col = "InvoiceDateOnly" if freq == "D" else "InvoiceMonth"
    work = work.loc[work[period_col].notna()].copy()
    if work.empty:
        return pd.DataFrame(columns=cols)

    work["_pos_rev"] = work["LineRevenue"].where(work["LineRevenue"] > 0, 0.0)
    work["_neg_rev_abs"] = (-work["LineRevenue"]).where(work["LineRevenue"] < 0, 0.0)
    work["_pos_units"] = work["Quantity"].where(work["Quantity"] > 0, 0.0)
    work["_order_inv"] = work["InvoiceNo"].where(~work["IsCancellation"], pd.NA)
    work["_cancel_inv"] = work["InvoiceNo"].where(work["IsCancellation"], pd.NA)

    grouped = (
        work.groupby(period_col, as_index=False)
        .agg(
            NetSales=("LineRevenue", "sum"),
            PositiveSales=("_pos_rev", "sum"),
            ReturnsValue=("_neg_rev_abs", "sum"),
            InvoiceCount=("_order_inv", "nunique"),
            CancellationCount=("_cancel_inv", "nunique"),
            UnitsSold=("_pos_units", "sum"),
            LineCount=("InvoiceNo", "size"),
        )
        .rename(columns={period_col: "Period"})
        .sort_values("Period")
        .reset_index(drop=True)
    )
    return grouped


def compute_top_products(df: pd.DataFrame, top_n: int = 10) -> pd.DataFrame:
    """Rank products by positive sales, while showing returns and net sales."""
    cols = [
        "StockCode",
        "Description",
        "PositiveSales",
        "ReturnsValue",
        "NetSales",
        "UnitsSold",
        "InvoiceCount",
    ]
    if df.empty:
        return pd.DataFrame(columns=cols)

    work = df.copy()
    work["Description"] = work["Description"].fillna("No description")
    work["_pos_rev"] = work["LineRevenue"].where(work["LineRevenue"] > 0, 0.0)
    work["_neg_rev_abs"] = (-work["LineRevenue"]).where(work["LineRevenue"] < 0, 0.0)
    work["_pos_units"] = work["Quantity"].where(work["Quantity"] > 0, 0.0)
    work["_order_inv"] = work["InvoiceNo"].where(~work["IsCancellation"], pd.NA)

    def _first_non_empty(series: pd.Series) -> str:
        modes = series.mode()
        if not modes.empty:
            return str(modes.iloc[0])
        return str(series.iloc[0])

    agg = (
        work.groupby("StockCode", as_index=False)
        .agg(
            Description=("Description", _first_non_empty),
            PositiveSales=("_pos_rev", "sum"),
            ReturnsValue=("_neg_rev_abs", "sum"),
            NetSales=("LineRevenue", "sum"),
            UnitsSold=("_pos_units", "sum"),
            InvoiceCount=("_order_inv", "nunique"),
        )
        .sort_values(["PositiveSales", "NetSales"], ascending=[False, False])
        .head(top_n)
        .reset_index(drop=True)
    )
    return agg


def compute_country_performance(
    df: pd.DataFrame, top_n: int | None = None
) -> pd.DataFrame:
    """Aggregate net sales, positive sales, returns, orders, and customers by country."""
    cols = [
        "Country",
        "NetSales",
        "PositiveSales",
        "ReturnsValue",
        "InvoiceCount",
        "IdentifiedCustomers",
        "LineCount",
        "NetUnits",
        "NetSalesShare",
    ]
    if df.empty:
        return pd.DataFrame(columns=cols)

    work = df.copy()
    work["Country"] = work["Country"].fillna("Unspecified")
    work["_pos_rev"] = work["LineRevenue"].where(work["LineRevenue"] > 0, 0.0)
    work["_neg_rev_abs"] = (-work["LineRevenue"]).where(work["LineRevenue"] < 0, 0.0)
    work["_order_inv"] = work["InvoiceNo"].where(~work["IsCancellation"], pd.NA)

    agg = (
        work.groupby("Country", as_index=False)
        .agg(
            NetSales=("LineRevenue", "sum"),
            PositiveSales=("_pos_rev", "sum"),
            ReturnsValue=("_neg_rev_abs", "sum"),
            InvoiceCount=("_order_inv", "nunique"),
            IdentifiedCustomers=("CustomerID", "nunique"),
            LineCount=("InvoiceNo", "size"),
            NetUnits=("Quantity", "sum"),
        )
        .sort_values("NetSales", ascending=False)
        .reset_index(drop=True)
    )
    total_net = float(agg["NetSales"].sum())
    agg["NetSalesShare"] = agg["NetSales"] / total_net if total_net > 0 else 0.0

    if top_n is not None:
        return agg.head(top_n).reset_index(drop=True)
    return agg


def _assign_quantile_scores(series: pd.Series, lower_is_better: bool) -> pd.Series:
    """Compute 1..4 quantile scores safely via rank ordering."""
    ranks = series.rank(method="first")
    labels = [4, 3, 2, 1] if lower_is_better else [1, 2, 3, 4]
    return pd.qcut(ranks, q=4, labels=labels).astype(int)


def compute_customer_rfm(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Compute customer-level RFM metrics for identified customers only.

    Recency is measured relative to the maximum active dataset date.
    Frequency is distinct non-cancellation invoices.
    Monetary is net line revenue.
    """
    cols = [
        "CustomerID",
        "LastPurchaseDate",
        "RecencyDays",
        "Frequency",
        "Monetary",
        "PositiveSales",
        "CancellationLines",
        "R_Score",
        "F_Score",
        "M_Score",
        "Segment",
    ]
    identified = df.loc[df["CustomerID"].notna()].copy()
    if identified.empty or df["InvoiceDateOnly"].dropna().empty:
        return pd.DataFrame(columns=cols), {
            "status": "empty",
            "customer_count": 0,
            "excluded_null_customer_rows": int(df["CustomerID"].isna().sum()),
            "reference_date": None,
            "segmentation_method": "none",
        }

    reference_date = df["InvoiceDateOnly"].dropna().max()
    identified["_order_inv"] = identified["InvoiceNo"].where(
        ~identified["IsCancellation"], pd.NA
    )
    identified["_pos_rev"] = identified["LineRevenue"].where(
        identified["LineRevenue"] > 0, 0.0
    )

    rfm = (
        identified.groupby("CustomerID", as_index=False)
        .agg(
            LastPurchaseDate=("InvoiceDateOnly", "max"),
            Frequency=("_order_inv", "nunique"),
            Monetary=("LineRevenue", "sum"),
            PositiveSales=("_pos_rev", "sum"),
            CancellationLines=("IsCancellation", "sum"),
        )
    )
    rfm["RecencyDays"] = (reference_date - rfm["LastPurchaseDate"]).dt.days.astype(int)

    customer_count = len(rfm)
    if customer_count >= 12:
        rfm["R_Score"] = _assign_quantile_scores(rfm["RecencyDays"], lower_is_better=True)
        rfm["F_Score"] = _assign_quantile_scores(rfm["Frequency"], lower_is_better=False)
        rfm["M_Score"] = _assign_quantile_scores(rfm["Monetary"], lower_is_better=False)

        def _quantile_segment(row: pd.Series) -> str:
            if row["Monetary"] < 0:
                return "Net-Negative / Return-Heavy"
            if row["R_Score"] >= 3 and row["F_Score"] >= 3 and row["M_Score"] >= 3:
                return "Top Value & Active"
            if row["F_Score"] >= 3 and row["R_Score"] >= 2:
                return "Loyal / Regular"
            if row["R_Score"] <= 2 and (row["F_Score"] >= 3 or row["M_Score"] >= 3):
                return "At-Risk High Value"
            if row["R_Score"] >= 3 and row["F_Score"] <= 2:
                return "Recent / Emerging"
            return "Low Activity / Dormant"

        rfm["Segment"] = rfm.apply(_quantile_segment, axis=1)
        method = "quantile"
    else:
        rfm["R_Score"] = pd.NA
        rfm["F_Score"] = pd.NA
        rfm["M_Score"] = pd.NA

        def _fallback_segment(row: pd.Series) -> str:
            if row["Monetary"] < 0:
                return "Net-Negative / Return-Heavy"
            if row["Frequency"] >= 2 and row["RecencyDays"] <= 30:
                return "Repeat & Recent"
            if row["Frequency"] >= 2:
                return "Repeat Customer"
            if row["Frequency"] == 1:
                return "Single-Order Customer"
            return "Cancellation-Only"

        rfm["Segment"] = rfm.apply(_fallback_segment, axis=1)
        method = "small_sample_fallback"

    rfm = rfm[cols].sort_values("Monetary", ascending=False).reset_index(drop=True)
    meta = {
        "status": "ok",
        "customer_count": int(customer_count),
        "excluded_null_customer_rows": int(df["CustomerID"].isna().sum()),
        "reference_date": reference_date,
        "segmentation_method": method,
    }
    return rfm, meta


def compute_data_quality_summary(df: pd.DataFrame) -> tuple[dict[str, Any], pd.DataFrame]:
    """Compute field-level completeness and transaction quality counts."""
    total_rows = int(len(df))
    if total_rows == 0:
        empty_completeness = pd.DataFrame(
            {
                "Field": REQUIRED_COLUMNS,
                "NonNullRows": [0] * len(REQUIRED_COLUMNS),
                "MissingRows": [0] * len(REQUIRED_COLUMNS),
                "CompletenessPct": [0.0] * len(REQUIRED_COLUMNS),
            }
        )
        return {
            "total_rows": 0,
            "baseline_rows": 0,
            "uploaded_rows": 0,
            "duplicate_line_count": 0,
            "missing_customer_id_count": 0,
            "missing_description_count": 0,
            "missing_country_count": 0,
            "cancellation_line_count": 0,
            "negative_quantity_count": 0,
            "zero_price_count": 0,
            "negative_price_count": 0,
            "invalid_date_count": 0,
        }, empty_completeness

    completeness_rows = []
    for col in REQUIRED_COLUMNS:
        missing = int(df[col].isna().sum())
        non_null = total_rows - missing
        pct = round((non_null / total_rows) * 100.0, 2)
        completeness_rows.append(
            {
                "Field": col,
                "NonNullRows": non_null,
                "MissingRows": missing,
                "CompletenessPct": pct,
            }
        )

    completeness_df = pd.DataFrame(completeness_rows)
    source_batch = df.get("SourceBatch", pd.Series("historical_baseline", index=df.index))
    duplicate_mask = compute_duplicate_mask(df)

    summary = {
        "total_rows": total_rows,
        "baseline_rows": int((source_batch == "historical_baseline").sum()),
        "uploaded_rows": int((source_batch == "uploaded_batch").sum()),
        "duplicate_line_count": int(duplicate_mask.sum()),
        "missing_customer_id_count": int(df["CustomerID"].isna().sum()),
        "missing_description_count": int(df["Description"].isna().sum()),
        "missing_country_count": int(df["Country"].isna().sum()),
        "cancellation_line_count": int(df["IsCancellation"].fillna(False).sum()),
        "negative_quantity_count": int((df["Quantity"] < 0).sum()),
        "zero_price_count": int((df["UnitPrice"] == 0).sum()),
        "negative_price_count": int((df["UnitPrice"] < 0).sum()),
        "invalid_date_count": int(df["InvoiceDate"].isna().sum()),
    }
    return summary, completeness_df
