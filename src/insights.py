"""Deterministic, evidence-backed business recommendations."""

from __future__ import annotations

from typing import Any

import pandas as pd

from src.config import (
    MISSING_CUSTOMER_HIGH_THRESHOLD,
    MOM_DECLINE_THRESHOLD,
    RETURN_RATIO_HIGH_THRESHOLD,
    TOP_COUNTRY_CONCENTRATION_THRESHOLD,
    TOP_PRODUCT_CONCENTRATION_THRESHOLD,
)
from src.metrics import (
    compute_country_performance,
    compute_data_quality_summary,
    compute_kpis,
    compute_revenue_trend,
    compute_top_products,
)


def generate_recommendations(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Generate deterministic rule-based recommendations with supporting metrics and thresholds."""
    if df.empty:
        return []

    kpis = compute_kpis(df)
    quality, _ = compute_data_quality_summary(df)
    top_products = compute_top_products(df, top_n=5)
    countries = compute_country_performance(df)
    monthly = compute_revenue_trend(df, freq="M")

    recommendations: list[dict[str, Any]] = []

    # 1. Return / cancellation ratio rule
    return_ratio = kpis["return_ratio"]
    if kpis["positive_sales"] > 0 and return_ratio >= RETURN_RATIO_HIGH_THRESHOLD:
        recommendations.append(
            {
                "rule_id": "RETURN_RATIO_HIGH",
                "title": "High return and cancellation ratio",
                "severity": "High" if return_ratio >= 0.15 else "Medium",
                "metric_name": "Returns / Positive Sales",
                "observed_value": f"{return_ratio * 100:.1f}%",
                "threshold": f">= {RETURN_RATIO_HIGH_THRESHOLD * 100:.0f}%",
                "evidence": (
                    f"Returns and cancellations total £{kpis['returns_value']:,.2f} "
                    f"against £{kpis['positive_sales']:,.2f} in positive sales "
                    f"({kpis['cancellation_invoice_count']:,} cancellation invoices)."
                ),
                "action": (
                    "Review top returned SKUs and cancellation invoices to identify "
                    "quality, fulfillment, or order-entry patterns."
                ),
            }
        )

    # 2. Missing CustomerID share rule
    total_rows = quality["total_rows"]
    missing_cust = quality["missing_customer_id_count"]
    missing_share = missing_cust / total_rows if total_rows > 0 else 0.0
    if total_rows > 0 and missing_share >= MISSING_CUSTOMER_HIGH_THRESHOLD:
        recommendations.append(
            {
                "rule_id": "MISSING_CUSTOMER_ID_HIGH",
                "title": "Substantial share of anonymous transaction lines",
                "severity": "Medium",
                "metric_name": "Missing CustomerID Share",
                "observed_value": f"{missing_share * 100:.1f}%",
                "threshold": f">= {MISSING_CUSTOMER_HIGH_THRESHOLD * 100:.0f}%",
                "evidence": (
                    f"{missing_cust:,} of {total_rows:,} transaction lines lack a CustomerID "
                    "and are excluded from customer RFM segmentation."
                ),
                "action": (
                    "Investigate customer identifier capture in checkout or POS exports "
                    "to improve repeat-buyer visibility."
                ),
            }
        )

    # 3. Top product concentration rule
    unique_products = int(df["StockCode"].dropna().nunique())
    if unique_products >= 5 and kpis["positive_sales"] > 0 and not top_products.empty:
        top5_sales = float(top_products["PositiveSales"].sum())
        top5_share = top5_sales / kpis["positive_sales"]
        if top5_share >= TOP_PRODUCT_CONCENTRATION_THRESHOLD:
            recommendations.append(
                {
                    "rule_id": "PRODUCT_CONCENTRATION_HIGH",
                    "title": "Revenue concentrated in top 5 products",
                    "severity": "Medium",
                    "metric_name": "Top-5 SKU Share of Positive Sales",
                    "observed_value": f"{top5_share * 100:.1f}%",
                    "threshold": f">= {TOP_PRODUCT_CONCENTRATION_THRESHOLD * 100:.0f}%",
                    "evidence": (
                        f"The top 5 SKUs generate £{top5_sales:,.2f} out of "
                        f"£{kpis['positive_sales']:,.2f} positive sales across "
                        f"{unique_products:,} active SKUs."
                    ),
                    "action": (
                        "Review inventory buffers, supplier lead times, and cross-sell "
                        "opportunities to manage SKU concentration risk."
                    ),
                }
            )

    # 4. Geographic concentration rule
    if len(countries) >= 2 and kpis["net_sales"] > 0:
        top_country = countries.iloc[0]
        top_country_share = float(top_country["NetSalesShare"])
        if top_country_share >= TOP_COUNTRY_CONCENTRATION_THRESHOLD:
            recommendations.append(
                {
                    "rule_id": "COUNTRY_CONCENTRATION_HIGH",
                    "title": "High geographic concentration in primary market",
                    "severity": "Info",
                    "metric_name": f"{top_country['Country']} Share of Net Sales",
                    "observed_value": f"{top_country_share * 100:.1f}%",
                    "threshold": f">= {TOP_COUNTRY_CONCENTRATION_THRESHOLD * 100:.0f}%",
                    "evidence": (
                        f"{top_country['Country']} accounts for £{top_country['NetSales']:,.2f} "
                        f"of £{kpis['net_sales']:,.2f} net sales across {len(countries)} countries."
                    ),
                    "action": (
                        "Consider evaluating international demand and shipping conversion "
                        "in secondary markets while protecting core market reliability."
                    ),
                }
            )

    # 5. Month-over-month net sales decline rule (requires >= 2 months)
    if len(monthly) >= 2:
        prev_row = monthly.iloc[-2]
        curr_row = monthly.iloc[-1]
        prev_sales = float(prev_row["NetSales"])
        curr_sales = float(curr_row["NetSales"])
        if abs(prev_sales) > 0:
            mom_change = (curr_sales - prev_sales) / abs(prev_sales)
            if mom_change <= MOM_DECLINE_THRESHOLD:
                recommendations.append(
                    {
                        "rule_id": "MOM_NET_SALES_DECLINE",
                        "title": "Month-over-month net sales decrease observed",
                        "severity": "Medium",
                        "metric_name": f"MoM Change ({prev_row['Period']} -> {curr_row['Period']})",
                        "observed_value": f"{mom_change * 100:+.1f}%",
                        "threshold": f"<= {MOM_DECLINE_THRESHOLD * 100:.0f}%",
                        "evidence": (
                            f"Net sales moved from £{prev_sales:,.2f} in {prev_row['Period']} "
                            f"to £{curr_sales:,.2f} in {curr_row['Period']}. Note: verify whether "
                            "the latest month covers a full calendar period."
                        ),
                        "action": (
                            "Investigate partial-month coverage, stock availability, "
                            "seasonal timing, or elevated cancellations in the latest period."
                        ),
                    }
                )

    # 6. Duplicate lines informational rule
    if quality["duplicate_line_count"] > 0:
        dup_pct = (quality["duplicate_line_count"] / total_rows) * 100.0 if total_rows > 0 else 0.0
        recommendations.append(
            {
                "rule_id": "EXACT_DUPLICATE_LINES_PRESENT",
                "title": "Exact duplicate transaction lines detected",
                "severity": "Info",
                "metric_name": "Duplicate Lines (Composite Key)",
                "observed_value": f"{quality['duplicate_line_count']:,} ({dup_pct:.2f}%)",
                "threshold": "> 0 rows",
                "evidence": (
                    f"{quality['duplicate_line_count']:,} rows match an earlier row on "
                    "InvoiceNo + StockCode + InvoiceDate + Quantity + UnitPrice."
                ),
                "action": (
                    "Review whether repeated line items reflect legitimate split-line "
                    "POS entries or upstream export duplication before deduplicating."
                ),
            }
        )

    if not recommendations:
        recommendations.append(
            {
                "rule_id": "WITHIN_MONITORED_THRESHOLDS",
                "title": "Key operational ratios are within monitored thresholds",
                "severity": "Info",
                "metric_name": "Monitored Rules",
                "observed_value": f"Return ratio {return_ratio * 100:.1f}%, Missing IDs {missing_share * 100:.1f}%",
                "threshold": (
                    f"Returns < {RETURN_RATIO_HIGH_THRESHOLD * 100:.0f}%, "
                    f"Missing IDs < {MISSING_CUSTOMER_HIGH_THRESHOLD * 100:.0f}%"
                ),
                "evidence": (
                    f"Evaluated {total_rows:,} transaction lines totaling "
                    f"£{kpis['net_sales']:,.2f} net sales."
                ),
                "action": "Continue monitoring daily trends and incremental batch quality.",
            }
        )

    return recommendations
