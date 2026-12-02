"""Shared synthetic fixtures for offline OmniPulse unit and integration tests."""

from __future__ import annotations

import pandas as pd
import pytest

from src.transformations import prepare_canonical_transactions


@pytest.fixture
def sample_raw_baseline_df() -> pd.DataFrame:
    """Small synthetic dataset mirroring UCI Online Retail edge cases."""
    return pd.DataFrame(
        [
            {
                "InvoiceNo": "536365",
                "StockCode": "85123A",
                "Description": "WHITE HANGING HEART T-LIGHT HOLDER",
                "Quantity": 6,
                "InvoiceDate": "2010-12-01 08:26:00",
                "UnitPrice": 2.55,
                "CustomerID": "17850",
                "Country": "United Kingdom",
            },
            {
                "InvoiceNo": "536365",
                "StockCode": "00123",
                "Description": "LEADING ZERO ITEM",
                "Quantity": 2,
                "InvoiceDate": "2010-12-01 08:26:00",
                "UnitPrice": 3.00,
                "CustomerID": "17850",
                "Country": "United Kingdom",
            },
            {
                "InvoiceNo": "C536379",
                "StockCode": "D",
                "Description": "Discount",
                "Quantity": -1,
                "InvoiceDate": "2010-12-01 09:41:00",
                "UnitPrice": 5.00,
                "CustomerID": "14527",
                "Country": "United Kingdom",
            },
            {
                "InvoiceNo": "536381",
                "StockCode": "22423",
                "Description": "REGENCY CAKESTAND 3 TIER",
                "Quantity": 4,
                "InvoiceDate": "2010-12-02 10:15:00",
                "UnitPrice": 12.75,
                "CustomerID": None,
                "Country": "France",
            },
            {
                "InvoiceNo": "536381",
                "StockCode": "22423",
                "Description": "REGENCY CAKESTAND 3 TIER",
                "Quantity": 4,
                "InvoiceDate": "2010-12-02 10:15:00",
                "UnitPrice": 12.75,
                "CustomerID": None,
                "Country": "France",
            },
        ]
    )


@pytest.fixture
def sample_baseline_df(sample_raw_baseline_df: pd.DataFrame) -> pd.DataFrame:
    """Canonical transformed synthetic baseline DataFrame."""
    return prepare_canonical_transactions(
        sample_raw_baseline_df, source_label="historical_baseline"
    )
