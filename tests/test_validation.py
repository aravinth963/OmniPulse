"""Unit tests for CSV ingestion, schema validation, row rejections, and fingerprinting."""

from __future__ import annotations

import pandas as pd
import pytest

from src.config import MAX_UPLOAD_BYTES, REQUIRED_COLUMNS
from src.validation import (
    compute_file_fingerprint,
    generate_csv_template_bytes,
    read_uploaded_csv_bytes,
    validate_csv_upload,
    validate_uploaded_dataframe,
)


def test_template_csv_validates_cleanly() -> None:
    template_bytes = generate_csv_template_bytes()
    result, raw_df = validate_csv_upload(template_bytes, "template.csv")

    assert result.schema_valid is True
    assert result.missing_columns == []
    assert len(raw_df) == 2
    assert result.summary["valid_rows"] == 2
    assert result.summary["rejected_rows"] == 0
    assert result.summary["cancellation_count"] == 1
    assert result.summary["negative_quantity_count"] == 1


def test_missing_required_column_rejected() -> None:
    df = pd.DataFrame(
        [
            {
                "InvoiceNo": "581588",
                "StockCode": "85123A",
                "Description": "ITEM",
                "Quantity": "2",
                "InvoiceDate": "2011-12-10 10:00:00",
                "UnitPrice": "5.00",
                # Missing CustomerID and Country
            }
        ]
    )
    result = validate_uploaded_dataframe(df)
    assert result.schema_valid is False
    assert result.missing_columns == ["CustomerID", "Country"]
    assert result.valid_df.empty


def test_row_level_rejections_and_warnings(sample_baseline_df: pd.DataFrame) -> None:
    raw_df = pd.DataFrame(
        [
            # Valid positive row with missing CustomerID and Description (warning, retained)
            {
                "InvoiceNo": "581590",
                "StockCode": "00999",
                "Description": "",
                "Quantity": "3",
                "InvoiceDate": "2011-12-10 11:00:00",
                "UnitPrice": "4.50",
                "CustomerID": "",
                "Country": "Germany",
            },
            # Valid cancellation with negative quantity (retained)
            {
                "InvoiceNo": "C581591",
                "StockCode": "85123A",
                "Description": "HEART HOLDER",
                "Quantity": "-2",
                "InvoiceDate": "2011-12-10 11:30:00",
                "UnitPrice": "2.55",
                "CustomerID": "17850",
                "Country": "United Kingdom",
            },
            # Invalid date -> rejected
            {
                "InvoiceNo": "581592",
                "StockCode": "85123A",
                "Description": "BAD DATE",
                "Quantity": "1",
                "InvoiceDate": "not-a-date",
                "UnitPrice": "2.55",
                "CustomerID": "17850",
                "Country": "United Kingdom",
            },
            # Invalid non-numeric quantity -> rejected
            {
                "InvoiceNo": "581593",
                "StockCode": "85123A",
                "Description": "BAD QTY",
                "Quantity": "abc",
                "InvoiceDate": "2011-12-10 12:00:00",
                "UnitPrice": "2.55",
                "CustomerID": "17850",
                "Country": "United Kingdom",
            },
            # Zero quantity -> rejected
            {
                "InvoiceNo": "581594",
                "StockCode": "85123A",
                "Description": "ZERO QTY",
                "Quantity": "0",
                "InvoiceDate": "2011-12-10 12:05:00",
                "UnitPrice": "2.55",
                "CustomerID": "17850",
                "Country": "United Kingdom",
            },
            # Negative UnitPrice -> rejected
            {
                "InvoiceNo": "581595",
                "StockCode": "85123A",
                "Description": "NEG PRICE",
                "Quantity": "2",
                "InvoiceDate": "2011-12-10 12:10:00",
                "UnitPrice": "-1.50",
                "CustomerID": "17850",
                "Country": "United Kingdom",
            },
            # Missing InvoiceNo & StockCode -> rejected
            {
                "InvoiceNo": "",
                "StockCode": "",
                "Description": "MISSING KEYS",
                "Quantity": "1",
                "InvoiceDate": "2011-12-10 12:15:00",
                "UnitPrice": "1.00",
                "CustomerID": "17850",
                "Country": "United Kingdom",
            },
        ],
        columns=REQUIRED_COLUMNS,
    )

    result = validate_uploaded_dataframe(raw_df, baseline_df=sample_baseline_df)
    assert result.schema_valid is True
    assert result.summary["valid_rows"] == 2
    assert result.summary["rejected_rows"] == 5
    assert result.summary["missing_customer_id_count"] == 1
    assert result.summary["missing_description_count"] == 1
    assert result.summary["cancellation_count"] == 1
    assert result.summary["negative_quantity_count"] == 1

    # Preserves leading zero StockCode
    assert "00999" in result.valid_df["StockCode"].tolist()

    reasons = " | ".join(result.rejected_df["RejectionReason"].tolist())
    assert "Unparseable InvoiceDate" in reasons
    assert "Invalid non-numeric Quantity" in reasons
    assert "Quantity cannot be zero" in reasons
    assert "UnitPrice cannot be negative" in reasons
    assert "Missing InvoiceNo" in reasons
    assert "Missing StockCode" in reasons


def test_file_fingerprint_and_upload_limits() -> None:
    payload_a = b"InvoiceNo,StockCode\n1,A\n"
    payload_b = b"InvoiceNo,StockCode\n1,B\n"
    assert compute_file_fingerprint(payload_a) == compute_file_fingerprint(payload_a)
    assert compute_file_fingerprint(payload_a) != compute_file_fingerprint(payload_b)

    with pytest.raises(ValueError, match="Only .csv files"):
        read_uploaded_csv_bytes(payload_a, filename="data.xlsx")

    with pytest.raises(ValueError, match="empty"):
        read_uploaded_csv_bytes(b"", filename="empty.csv")

    oversized = b"a" * (MAX_UPLOAD_BYTES + 1)
    with pytest.raises(ValueError, match="limit"):
        read_uploaded_csv_bytes(oversized, filename="huge.csv")
