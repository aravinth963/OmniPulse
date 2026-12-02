"""Daily revenue anomaly detection using rolling median and MAD."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from src.config import ANOMALY_MIN_DAYS, ANOMALY_WINDOW_DAYS, ANOMALY_Z_THRESHOLD
from src.metrics import compute_revenue_trend


def _rolling_mad(values: np.ndarray) -> float:
    """Compute Median Absolute Deviation for a 1D window ignoring NaNs."""
    clean = values[~np.isnan(values)]
    if len(clean) == 0:
        return np.nan
    med = float(np.median(clean))
    return float(np.median(np.abs(clean - med)))


def detect_daily_anomalies(
    df: pd.DataFrame,
    min_history_days: int = ANOMALY_MIN_DAYS,
    window_days: int = ANOMALY_WINDOW_DAYS,
    z_threshold: float = ANOMALY_Z_THRESHOLD,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Detect statistical daily net-revenue anomalies using trailing rolling median & MAD.

    Returns (daily_series_df, metadata).
    Signals are statistical flags for review, never causal diagnoses or fraud assertions.
    """
    daily = compute_revenue_trend(df, freq="D")
    base_cols = [
        "Period",
        "NetSales",
        "PositiveSales",
        "ReturnsValue",
        "InvoiceCount",
        "BaselineMedian",
        "RollingMAD",
        "DeviationGBP",
        "RobustZScore",
        "IsAnomaly",
        "SignalDirection",
    ]
    if daily.empty:
        return pd.DataFrame(columns=base_cols), {
            "status": "empty",
            "daily_observations": 0,
            "min_history_days": min_history_days,
            "window_days": window_days,
            "z_threshold": z_threshold,
            "anomaly_count": 0,
            "message": "No daily observations match the current filters.",
        }

    num_days = len(daily)
    if num_days < min_history_days:
        out = daily[["Period", "NetSales", "PositiveSales", "ReturnsValue", "InvoiceCount"]].copy()
        out["BaselineMedian"] = np.nan
        out["RollingMAD"] = np.nan
        out["DeviationGBP"] = np.nan
        out["RobustZScore"] = np.nan
        out["IsAnomaly"] = False
        out["SignalDirection"] = "Insufficient History"
        return out[base_cols], {
            "status": "insufficient_history",
            "daily_observations": int(num_days),
            "min_history_days": min_history_days,
            "window_days": window_days,
            "z_threshold": z_threshold,
            "anomaly_count": 0,
            "message": (
                f"Only {num_days} daily observation(s) available; at least "
                f"{min_history_days} daily observations are required before generating "
                "statistical anomaly signals."
            ),
        }

    out = daily[["Period", "NetSales", "PositiveSales", "ReturnsValue", "InvoiceCount"]].copy()
    min_periods = max(5, min(7, window_days // 2))
    trailing = out["NetSales"].shift(1)

    baseline_median = trailing.rolling(window=window_days, min_periods=min_periods).median()
    rolling_mad = trailing.rolling(window=window_days, min_periods=min_periods).apply(
        _rolling_mad, raw=True
    )
    rolling_std = trailing.rolling(window=window_days, min_periods=min_periods).std()

    deviation = out["NetSales"] - baseline_median

    # Robust z-score via MAD (scaled by 0.6745), with rolling std fallback when MAD == 0
    z_scores = pd.Series(np.nan, index=out.index, dtype="float64")
    has_baseline = baseline_median.notna()

    mad_valid = has_baseline & rolling_mad.notna() & (rolling_mad > 0)
    z_scores.loc[mad_valid] = 0.6745 * deviation.loc[mad_valid] / rolling_mad.loc[mad_valid]

    std_fallback = has_baseline & (~mad_valid) & rolling_std.notna() & (rolling_std > 0)
    z_scores.loc[std_fallback] = deviation.loc[std_fallback] / rolling_std.loc[std_fallback]

    flat_zero = has_baseline & (~mad_valid) & (~std_fallback) & (deviation == 0)
    z_scores.loc[flat_zero] = 0.0

    is_anomaly = z_scores.abs() >= z_threshold

    def _direction(idx: int) -> str:
        if pd.isna(baseline_median.iloc[idx]):
            return "Warmup"
        if not bool(is_anomaly.iloc[idx]):
            return "Normal"
        return "High Spike" if deviation.iloc[idx] > 0 else "Low Dip"

    out["BaselineMedian"] = baseline_median
    out["RollingMAD"] = rolling_mad
    out["DeviationGBP"] = deviation
    out["RobustZScore"] = z_scores
    out["IsAnomaly"] = is_anomaly.fillna(False)
    out["SignalDirection"] = [_direction(i) for i in range(len(out))]

    anomaly_count = int(out["IsAnomaly"].sum())
    return out[base_cols], {
        "status": "ok",
        "daily_observations": int(num_days),
        "min_history_days": min_history_days,
        "window_days": window_days,
        "z_threshold": z_threshold,
        "anomaly_count": anomaly_count,
        "message": (
            f"Evaluated {num_days} daily observations against a trailing "
            f"{window_days}-day rolling median/MAD baseline (|z| >= {z_threshold:.1f})."
        ),
    }
