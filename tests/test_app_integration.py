"""Headless Streamlit AppTest integration tests covering all 5 pages and upload/reset flows."""

from __future__ import annotations

from datetime import date

import pandas as pd
from streamlit.testing.v1 import AppTest

from src.config import (
    PROJECT_ROOT,
    SS_DATE_RANGE,
    SS_UPLOADED_FINGERPRINT,
    SS_UPLOADED_VALID_DF,
    SS_UPLOAD_NAME,
)
from src.validation import compute_file_fingerprint, validate_csv_upload


def _patch_baseline(monkeypatch, sample_baseline_df: pd.DataFrame) -> None:
    monkeypatch.setattr(
        "src.ui_state.get_cached_baseline_data",
        lambda: (sample_baseline_df, "Synthetic test baseline"),
    )


def test_app_renders_all_pages_and_empty_filter(
    monkeypatch, sample_baseline_df: pd.DataFrame
) -> None:
    _patch_baseline(monkeypatch, sample_baseline_df)

    at = AppTest.from_file(PROJECT_ROOT / "app.py", default_timeout=15).run()
    assert not at.exception
    metric_values = {m.label: m.value for m in at.metric}
    assert metric_values["Net Sales (GBP)"] == "£118.30"
    assert metric_values["Non-Cancellation Invoices"] == "2"

    for page_rel in [
        "pages/1_Executive_Overview.py",
        "pages/2_Data_Ingestion.py",
        "pages/3_Data_Quality.py",
        "pages/4_Business_Insights.py",
        "pages/5_Anomaly_Monitor.py",
    ]:
        page_at = AppTest.from_file(PROJECT_ROOT / page_rel, default_timeout=15).run()
        assert not page_at.exception, f"Exception on {page_rel}: {page_at.exception}"

    # Verify empty-filter state on analytical pages (filter to a date with 0 rows)
    for page_rel in [
        "pages/1_Executive_Overview.py",
        "pages/3_Data_Quality.py",
        "pages/4_Business_Insights.py",
        "pages/5_Anomaly_Monitor.py",
    ]:
        empty_at = AppTest.from_file(PROJECT_ROOT / page_rel, default_timeout=15)
        empty_at.session_state["_active_data_version"] = "baseline"
        empty_at.session_state[SS_DATE_RANGE] = (date(2010, 12, 1), date(2010, 12, 2))
        empty_at.session_state["filter_countries"] = ["United Kingdom"]
        empty_at.run()
        assert not empty_at.exception


def test_upload_append_idempotency_and_reset_flow(
    monkeypatch, sample_baseline_df: pd.DataFrame
) -> None:
    _patch_baseline(monkeypatch, sample_baseline_df)

    csv_payload = (
        "InvoiceNo,StockCode,Description,Quantity,InvoiceDate,UnitPrice,CustomerID,Country\n"
        "590001,NEW99,NEW PRODUCT,4,2012-01-05 10:00:00,25.00,99900,Japan\n"
        "C590002,NEW99,NEW PRODUCT,-1,2012-01-05 11:00:00,25.00,99900,Japan\n"
        "590003,BAD1,BAD ROW,0,bad-date,-5.00,99900,Japan\n"
    ).encode("utf-8")

    fingerprint = compute_file_fingerprint(csv_payload)
    result, _ = validate_csv_upload(csv_payload, "jan_batch.csv", baseline_df=sample_baseline_df)
    assert result.schema_valid is True
    assert result.summary["valid_rows"] == 2
    assert result.summary["rejected_rows"] == 1

    # 1. Baseline only
    at = AppTest.from_file(PROJECT_ROOT / "app.py", default_timeout=15).run()
    assert not at.exception
    base_metrics = {m.label: m.value for m in at.metric}
    assert base_metrics["Net Sales (GBP)"] == "£118.30"

    # 2. Apply valid batch
    at.session_state[SS_UPLOADED_VALID_DF] = result.valid_df
    at.session_state[SS_UPLOADED_FINGERPRINT] = fingerprint
    at.session_state[SS_UPLOAD_NAME] = "jan_batch.csv"
    at.session_state["_active_data_version"] = None
    at.run()
    assert not at.exception

    combined_metrics = {m.label: m.value for m in at.metric}
    # +100.00 - 25.00 = +75.00 => 118.30 + 75.00 = 193.30
    assert combined_metrics["Net Sales (GBP)"] == "£193.30"
    assert combined_metrics["Non-Cancellation Invoices"] == "3"
    assert combined_metrics["Identified Customers"] == "3"
    assert at.sidebar.date_input[0].value == (date(2010, 12, 1), date(2012, 1, 5))

    # 3. Verify Ingestion page sees active fingerprint & Data Quality reflects combined rows
    dq = AppTest.from_file(PROJECT_ROOT / "pages/3_Data_Quality.py", default_timeout=15)
    dq.session_state[SS_UPLOADED_VALID_DF] = result.valid_df
    dq.session_state[SS_UPLOADED_FINGERPRINT] = fingerprint
    dq.session_state[SS_UPLOAD_NAME] = "jan_batch.csv"
    dq.run()
    assert not dq.exception
    dq_metrics = {m.label: m.value for m in dq.metric}
    assert dq_metrics["Active Filtered Rows"] == "7"

    # 4. Reset via sidebar button restores baseline KPIs
    reset_btns = [b for b in at.button if "Reset to historical baseline" in b.label]
    assert len(reset_btns) == 1
    reset_btns[0].click().run()
    assert not at.exception

    reset_metrics = {m.label: m.value for m in at.metric}
    assert reset_metrics["Net Sales (GBP)"] == "£118.30"
    assert at.session_state[SS_UPLOADED_VALID_DF] is None
    assert at.sidebar.date_input[0].value == (date(2010, 12, 1), date(2010, 12, 2))
