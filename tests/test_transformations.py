"""Unit tests for schema normalization, immutability, deduplication, and filtering."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from src.data_loader import BaselineLoadError, load_baseline_from_source
from src.transformations import (
    combine_datasets,
    compute_duplicate_mask,
    filter_transactions,
    prepare_canonical_transactions,
)


def test_baseline_immutability_and_derived_fields(
    sample_raw_baseline_df: pd.DataFrame,
    sample_baseline_df: pd.DataFrame,
) -> None:
    raw_copy = sample_raw_baseline_df.copy(deep=True)
    baseline_snapshot = sample_baseline_df.copy(deep=True)

    upload = prepare_canonical_transactions(
        pd.DataFrame(
            [
                {
                    "InvoiceNo": "581600",
                    "StockCode": "99999",
                    "Description": "NEW PRODUCT",
                    "Quantity": 10,
                    "InvoiceDate": "2011-12-15 14:00:00",
                    "UnitPrice": 5.0,
                    "CustomerID": 19999.0,  # numeric float representation
                    "Country": "Spain",
                }
            ]
        ),
        source_label="uploaded_batch",
    )

    combined = combine_datasets(sample_baseline_df, upload)

    # Original raw and baseline DataFrames were never mutated
    pd.testing.assert_frame_equal(sample_raw_baseline_df, raw_copy)
    pd.testing.assert_frame_equal(sample_baseline_df, baseline_snapshot)

    assert len(combined) == len(sample_baseline_df) + 1
    assert upload.loc[0, "CustomerID"] == "19999"
    assert upload.loc[0, "LineRevenue"] == 50.0
    assert bool(upload.loc[0, "IsCancellation"]) is False

    # Leading zeros preserved on StockCode
    assert "00123" in sample_baseline_df["StockCode"].tolist()

    # Cancellation preserved and classified
    cancel_rows = sample_baseline_df.loc[sample_baseline_df["IsCancellation"]]
    assert len(cancel_rows) == 1
    assert cancel_rows.iloc[0]["LineRevenue"] == -5.0
    assert bool(cancel_rows.iloc[0]["IsReturnOrNegativeLine"]) is True


def test_duplicate_detection_and_filters(sample_baseline_df: pd.DataFrame) -> None:
    dup_mask = compute_duplicate_mask(sample_baseline_df)
    assert int(dup_mask.sum()) == 1

    filtered_uk = filter_transactions(sample_baseline_df, countries=["United Kingdom"])
    assert len(filtered_uk) == 3

    filtered_date = filter_transactions(
        sample_baseline_df,
        start_date=date(2010, 12, 2),
        end_date=date(2010, 12, 2),
    )
    assert len(filtered_date) == 2

    empty_filter = filter_transactions(
        sample_baseline_df,
        start_date=date(2020, 1, 1),
        end_date=date(2020, 1, 2),
    )
    assert empty_filter.empty


def test_local_xlsx_loader_without_network(
    tmp_path: Path, sample_raw_baseline_df: pd.DataFrame
) -> None:
    xlsx_path = tmp_path / "Online_Retail.xlsx"
    sample_raw_baseline_df.to_excel(xlsx_path, index=False)

    loaded_df, origin = load_baseline_from_source(local_path=xlsx_path)
    assert "Local file" in origin
    assert len(loaded_df) == len(sample_raw_baseline_df)
    assert "00123" in loaded_df["StockCode"].tolist()

    missing_path = tmp_path / "does_not_exist.xlsx"
    with pytest.raises(BaselineLoadError, match="Fallback instructions"):
        load_baseline_from_source(
            local_path=missing_path,
            remote_url="http://127.0.0.1:9/unreachable.xlsx",
            timeout_seconds=1,
        )
