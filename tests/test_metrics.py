"""Unit tests for KPIs, trends, RFM, anomaly detection, and recommendations."""

from __future__ import annotations

import pandas as pd

from src.anomaly import detect_daily_anomalies
from src.insights import generate_recommendations
from src.metrics import (
    compute_country_performance,
    compute_customer_rfm,
    compute_data_quality_summary,
    compute_kpis,
    compute_revenue_trend,
    compute_top_products,
)
from src.transformations import combine_datasets, prepare_canonical_transactions


def test_kpis_and_metrics_change_after_append(sample_baseline_df: pd.DataFrame) -> None:
    base_kpis = compute_kpis(sample_baseline_df)
    # Positive: 6*2.55 (15.3) + 2*3.0 (6.0) + 4*12.75*2 (102.0) = 123.30
    # Returns: abs(-1 * 5.00) = 5.00
    # Net: 118.30
    assert round(base_kpis["positive_sales"], 2) == 123.30
    assert round(base_kpis["returns_value"], 2) == 5.00
    assert round(base_kpis["net_sales"], 2) == 118.30
    assert base_kpis["invoice_count"] == 2
    assert base_kpis["cancellation_invoice_count"] == 1
    assert base_kpis["identified_customers"] == 2
    assert base_kpis["units_sold"] == 16.0
    assert base_kpis["net_units"] == 15.0

    extra_batch = prepare_canonical_transactions(
        pd.DataFrame(
            [
                {
                    "InvoiceNo": "581700",
                    "StockCode": "NEW01",
                    "Description": "ADDED ITEM",
                    "Quantity": 5,
                    "InvoiceDate": "2011-12-12 10:00:00",
                    "UnitPrice": 20.0,
                    "CustomerID": "99901",
                    "Country": "Japan",
                }
            ]
        ),
        source_label="uploaded_batch",
    )
    combined = combine_datasets(sample_baseline_df, extra_batch)
    combined_kpis = compute_kpis(combined)

    assert round(combined_kpis["net_sales"], 2) == 218.30
    assert combined_kpis["invoice_count"] == 3
    assert combined_kpis["identified_customers"] == 3
    assert "Japan" in compute_country_performance(combined)["Country"].tolist()
    assert "NEW01" in compute_top_products(combined)["StockCode"].tolist()


def test_empty_and_tiny_dataset_handling() -> None:
    empty_df = prepare_canonical_transactions(
        pd.DataFrame(
            columns=[
                "InvoiceNo",
                "StockCode",
                "Description",
                "Quantity",
                "InvoiceDate",
                "UnitPrice",
                "CustomerID",
                "Country",
            ]
        )
    )
    empty_kpis = compute_kpis(empty_df)
    assert empty_kpis["net_sales"] == 0.0
    assert compute_revenue_trend(empty_df, freq="D").empty
    rfm_empty, meta_empty = compute_customer_rfm(empty_df)
    assert rfm_empty.empty
    assert meta_empty["status"] == "empty"
    assert generate_recommendations(empty_df) == []

    # Tiny single-date, single-customer dataset
    tiny_df = prepare_canonical_transactions(
        pd.DataFrame(
            [
                {
                    "InvoiceNo": "500001",
                    "StockCode": "A1",
                    "Description": "ONLY ITEM",
                    "Quantity": 3,
                    "InvoiceDate": "2011-05-01 12:00:00",
                    "UnitPrice": 10.0,
                    "CustomerID": "10001",
                    "Country": "United Kingdom",
                }
            ]
        )
    )
    rfm_tiny, meta_tiny = compute_customer_rfm(tiny_df)
    assert len(rfm_tiny) == 1
    assert meta_tiny["segmentation_method"] == "small_sample_fallback"
    assert rfm_tiny.iloc[0]["RecencyDays"] == 0
    assert rfm_tiny.iloc[0]["Frequency"] == 1
    assert rfm_tiny.iloc[0]["Monetary"] == 30.0


def test_rfm_quantile_scoring_and_anomaly_detection() -> None:
    # Build 20-day series with 15 customers and an explicit Day 20 spike
    rows = []
    for day in range(1, 21):
        revenue_qty = 10 if day < 20 else 200
        rows.append(
            {
                "InvoiceNo": f"600{day:03d}",
                "StockCode": "SKU1",
                "Description": "ITEM 1",
                "Quantity": revenue_qty,
                "InvoiceDate": f"2011-06-{day:02d} 10:00:00",
                "UnitPrice": 10.0 + (day % 3),
                "CustomerID": str(10000 + (day % 15)),
                "Country": "United Kingdom",
            }
        )
    df = prepare_canonical_transactions(pd.DataFrame(rows))

    rfm_df, rfm_meta = compute_customer_rfm(df)
    assert rfm_meta["segmentation_method"] == "quantile"
    assert len(rfm_df) == 15
    # Verify higher frequency / monetary gets higher score (not inverted)
    top_cust = rfm_df.sort_values("Monetary", ascending=False).iloc[0]
    assert top_cust["M_Score"] == 4

    # Insufficient history test (< 14 days)
    short_df = df[df["InvoiceDateOnly"] <= pd.Timestamp("2011-06-10")]
    _, short_meta = detect_daily_anomalies(short_df, min_history_days=14)
    assert short_meta["status"] == "insufficient_history"

    # Full 20-day anomaly test flags Day 20 spike
    anom_df, anom_meta = detect_daily_anomalies(df, min_history_days=14, window_days=14, z_threshold=3.0)
    assert anom_meta["status"] == "ok"
    assert anom_meta["anomaly_count"] >= 1
    day20 = anom_df.loc[anom_df["Period"] == pd.Timestamp("2011-06-20")].iloc[0]
    assert bool(day20["IsAnomaly"]) is True
    assert day20["SignalDirection"] == "High Spike"


def test_data_quality_and_recommendations_evidence(sample_baseline_df: pd.DataFrame) -> None:
    quality, completeness = compute_data_quality_summary(sample_baseline_df)
    assert quality["total_rows"] == 5
    assert quality["missing_customer_id_count"] == 2
    assert quality["duplicate_line_count"] == 1
    assert quality["cancellation_line_count"] == 1
    assert len(completeness) == 8

    recs = generate_recommendations(sample_baseline_df)
    assert len(recs) >= 1
    for rec in recs:
        assert rec["observed_value"]
        assert rec["threshold"]
        assert rec["evidence"]
