"""CSV upload ingestion, schema validation, row-level rejection reporting, and fingerprinting."""

from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import io
from typing import Any

import numpy as np
import pandas as pd

from src.config import (
    DEDUP_COMPOSITE_KEY,
    MAX_UPLOAD_BYTES,
    MAX_UPLOAD_MB,
    REQUIRED_COLUMNS,
)
from src.transformations import compute_duplicate_mask, prepare_canonical_transactions

_NA_VALUES = ["", "NA", "N/A", "null", "NULL", "None", "nan", "NaN"]


@dataclass
class ValidationResult:
    """Structured outcome of validating an uploaded CSV transaction batch."""

    schema_valid: bool
    missing_columns: list[str] = field(default_factory=list)
    extra_columns: list[str] = field(default_factory=list)
    valid_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    rejected_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    summary: dict[str, Any] = field(default_factory=dict)
    error_message: str | None = None


def compute_file_fingerprint(file_bytes: bytes) -> str:
    """Compute a deterministic SHA-256 hex digest for uploaded file bytes."""
    return hashlib.sha256(file_bytes).hexdigest()


def read_uploaded_csv_bytes(file_bytes: bytes, filename: str = "upload.csv") -> pd.DataFrame:
    """Validate file size/extension and parse CSV bytes preserving string identifiers."""
    if not filename.lower().endswith(".csv"):
        raise ValueError("Only .csv files are supported for incremental batch uploads.")

    if len(file_bytes) == 0:
        raise ValueError("The uploaded CSV file is empty (0 bytes).")

    if len(file_bytes) > MAX_UPLOAD_BYTES:
        size_mb = len(file_bytes) / (1024 * 1024)
        raise ValueError(
            f"Uploaded file is {size_mb:.1f} MB, exceeding the {MAX_UPLOAD_MB} MB limit."
        )

    last_decode_error: Exception | None = None
    decoded_text: str | None = None
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            decoded_text = file_bytes.decode(encoding)
            break
        except UnicodeDecodeError as exc:
            last_decode_error = exc

    if decoded_text is None:
        raise ValueError(f"Could not decode CSV file text: {last_decode_error}")

    try:
        raw_df = pd.read_csv(
            io.StringIO(decoded_text),
            dtype=str,
            keep_default_na=True,
            na_values=_NA_VALUES,
        )
    except pd.errors.EmptyDataError as exc:
        raise ValueError("The uploaded CSV file contains no columns or data.") from exc
    except pd.errors.ParserError as exc:
        raise ValueError(f"Could not parse CSV format: {exc}") from exc

    raw_df.columns = [str(col).strip() for col in raw_df.columns]
    return raw_df


def validate_uploaded_dataframe(
    raw_df: pd.DataFrame,
    baseline_df: pd.DataFrame | None = None,
) -> ValidationResult:
    """Validate schema and row-level rules without silently discarding rows.

    Hard rejections:
    - Missing required columns (fails entire batch)
    - Empty InvoiceNo or StockCode
    - Non-numeric or zero Quantity
    - Non-numeric, null, or negative UnitPrice
    - Unparseable InvoiceDate

    Soft warnings (retained and reported):
    - Missing Description, CustomerID, or Country
    - Negative Quantity and cancellation invoices (InvoiceNo starting with 'C')
    - Exact duplicate lines within upload or matching baseline composite key
    """
    df = raw_df.copy()
    df.columns = [str(col).strip() for col in df.columns]

    missing_cols = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    extra_cols = [col for col in df.columns if col not in REQUIRED_COLUMNS]

    if missing_cols:
        msg = f"Missing required column(s): {', '.join(missing_cols)}"
        return ValidationResult(
            schema_valid=False,
            missing_columns=missing_cols,
            extra_columns=extra_cols,
            valid_df=pd.DataFrame(columns=REQUIRED_COLUMNS),
            rejected_df=pd.DataFrame(),
            summary={
                "total_rows": len(df),
                "valid_rows": 0,
                "rejected_rows": len(df),
                "missing_columns": missing_cols,
                "extra_columns": extra_cols,
                "rejection_reason_counts": {},
            },
            error_message=msg,
        )

    if df.empty:
        return ValidationResult(
            schema_valid=True,
            missing_columns=[],
            extra_columns=extra_cols,
            valid_df=prepare_canonical_transactions(
                df[REQUIRED_COLUMNS], source_label="uploaded_batch"
            ),
            rejected_df=pd.DataFrame(columns=["SourceRow", *REQUIRED_COLUMNS, "RejectionReason"]),
            summary={
                "total_rows": 0,
                "valid_rows": 0,
                "rejected_rows": 0,
                "missing_description_count": 0,
                "missing_customer_id_count": 0,
                "missing_country_count": 0,
                "negative_quantity_count": 0,
                "cancellation_count": 0,
                "duplicate_within_upload_count": 0,
                "duplicate_against_baseline_count": 0,
                "extra_columns": extra_cols,
                "rejection_reason_counts": {},
            },
            error_message="The CSV header is valid, but the file contains 0 transaction rows.",
        )

    work = df[REQUIRED_COLUMNS].copy()
    work.insert(0, "SourceRow", np.arange(1, len(work) + 1))

    def _clean_text(series: pd.Series) -> pd.Series:
        s = series.astype("string").str.strip()
        return s.where(~(s.isna() | (s == "") | s.str.lower().isin({"nan", "none", "null", "nat", "<na>"})), pd.NA)

    invoice_clean = _clean_text(work["InvoiceNo"])
    stock_clean = _clean_text(work["StockCode"])
    qty_num = pd.to_numeric(work["Quantity"], errors="coerce")
    price_num = pd.to_numeric(work["UnitPrice"], errors="coerce")
    date_parsed = pd.to_datetime(work["InvoiceDate"], errors="coerce")

    reasons_per_row: list[list[str]] = [[] for _ in range(len(work))]

    def _flag_reason(mask: pd.Series, message: str) -> None:
        for idx in np.flatnonzero(mask.fillna(False).to_numpy()):
            reasons_per_row[idx].append(message)

    _flag_reason(invoice_clean.isna(), "Missing InvoiceNo")
    _flag_reason(stock_clean.isna(), "Missing StockCode")
    _flag_reason(qty_num.isna() | ~np.isfinite(qty_num.fillna(0)), "Invalid non-numeric Quantity")
    _flag_reason(qty_num.notna() & (qty_num == 0), "Quantity cannot be zero")
    _flag_reason(price_num.isna() | ~np.isfinite(price_num.fillna(0)), "Invalid or missing UnitPrice")
    _flag_reason(price_num.notna() & (price_num < 0), "UnitPrice cannot be negative")
    _flag_reason(date_parsed.isna(), "Unparseable InvoiceDate")

    reason_strings = ["; ".join(r) for r in reasons_per_row]
    is_rejected = pd.Series([bool(r) for r in reasons_per_row], index=work.index)

    rejected_df = work.loc[is_rejected].copy()
    rejected_df["RejectionReason"] = [r for r, rej in zip(reason_strings, is_rejected) if rej]

    valid_raw = work.loc[~is_rejected, REQUIRED_COLUMNS].copy()
    valid_df = prepare_canonical_transactions(valid_raw, source_label="uploaded_batch")

    # Compute soft warnings and duplicates on accepted rows
    missing_desc = int(valid_df["Description"].isna().sum()) if not valid_df.empty else 0
    missing_cust = int(valid_df["CustomerID"].isna().sum()) if not valid_df.empty else 0
    missing_country = int(valid_df["Country"].isna().sum()) if not valid_df.empty else 0
    neg_qty = int((valid_df["Quantity"] < 0).sum()) if not valid_df.empty else 0
    cancel_count = int(valid_df["IsCancellation"].sum()) if not valid_df.empty else 0
    dup_within = int(compute_duplicate_mask(valid_df).sum()) if not valid_df.empty else 0

    dup_against_baseline = 0
    if baseline_df is not None and not baseline_df.empty and not valid_df.empty:
        base_keys = pd.MultiIndex.from_frame(baseline_df[DEDUP_COMPOSITE_KEY])
        upload_keys = pd.MultiIndex.from_frame(valid_df[DEDUP_COMPOSITE_KEY])
        dup_against_baseline = int(upload_keys.isin(base_keys).sum())

    reason_counts: dict[str, int] = {}
    for row_reasons in reasons_per_row:
        for reason in row_reasons:
            reason_counts[reason] = reason_counts.get(reason, 0) + 1

    summary = {
        "total_rows": int(len(work)),
        "valid_rows": int(len(valid_df)),
        "rejected_rows": int(len(rejected_df)),
        "missing_description_count": missing_desc,
        "missing_customer_id_count": missing_cust,
        "missing_country_count": missing_country,
        "negative_quantity_count": neg_qty,
        "cancellation_count": cancel_count,
        "duplicate_within_upload_count": dup_within,
        "duplicate_against_baseline_count": dup_against_baseline,
        "extra_columns": extra_cols,
        "rejection_reason_counts": reason_counts,
    }

    return ValidationResult(
        schema_valid=True,
        missing_columns=[],
        extra_columns=extra_cols,
        valid_df=valid_df,
        rejected_df=rejected_df,
        summary=summary,
        error_message=None,
    )


def validate_csv_upload(
    file_bytes: bytes,
    filename: str,
    baseline_df: pd.DataFrame | None = None,
) -> tuple[ValidationResult, pd.DataFrame]:
    """Read raw CSV bytes and return (ValidationResult, raw_preview_df)."""
    raw_df = read_uploaded_csv_bytes(file_bytes, filename=filename)
    result = validate_uploaded_dataframe(raw_df, baseline_df=baseline_df)
    return result, raw_df


def generate_csv_template_bytes() -> bytes:
    """Return UTF-8 CSV bytes containing the required schema and illustrative example rows."""
    sample = pd.DataFrame(
        [
            {
                "InvoiceNo": "581588",
                "StockCode": "85123A",
                "Description": "WHITE HANGING HEART T-LIGHT HOLDER",
                "Quantity": 6,
                "InvoiceDate": "2011-12-10 09:15:00",
                "UnitPrice": 2.55,
                "CustomerID": "17850",
                "Country": "United Kingdom",
            },
            {
                "InvoiceNo": "C581589",
                "StockCode": "85123A",
                "Description": "WHITE HANGING HEART T-LIGHT HOLDER",
                "Quantity": -2,
                "InvoiceDate": "2011-12-10 10:30:00",
                "UnitPrice": 2.55,
                "CustomerID": "17850",
                "Country": "United Kingdom",
            },
        ]
    )
    return sample.to_csv(index=False).encode("utf-8")
