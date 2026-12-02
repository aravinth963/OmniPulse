# Product Requirements Document (PRD)
## OmniPulse — Intelligent Enterprise Data Integration & Optimization Platform

**Version:** 1.0  
**Product type:** Lightweight Streamlit web application  
**Primary users:** Business analysts, retail operations managers, data engineering reviewers, portfolio evaluators  
**Primary dataset:** UCI Online Retail (CC BY 4.0)

---

## 1. Product vision

Build a small, understandable data application that demonstrates the path from raw transaction data to trustworthy business insights. The application must support a fixed historical baseline and user-supplied incremental CSV batches. Uploading a batch must change the analytics immediately.

## 2. Problem statement

Static dashboards show a precomputed view and do not demonstrate data ingestion or transformation. Real business data arrives repeatedly, may contain invalid records, and needs to be validated before it can be trusted. OmniPulse makes this workflow visible through a simple browser interface.

## 3. Goals

1. Load and cache a well-known public historical retail dataset.
2. Allow users to upload a new transaction CSV.
3. Validate incoming data and clearly explain rejected rows.
4. Combine valid new rows with the historical baseline for the active session.
5. Recompute all dashboard metrics and visualizations from the combined data.
6. Provide understandable descriptive, diagnostic, and lightweight predictive/forward-looking signals.
7. Deploy as a low-cost, lightweight Streamlit application.

## 4. Non-goals

- Production-grade multi-user persistence.
- Authentication, role-based access, or tenant isolation.
- Real-time Kafka/Pub/Sub streaming.
- Distributed processing with Spark.
- Managed orchestration with Airflow.
- Enterprise connectors to CRM/ERP systems.
- Automated actions against external business systems.
- Claims of causal diagnosis or guaranteed forecasts.

## 5. Dataset and data contract

### 5.1 Historical baseline
Use UCI Online Retail:
- Dataset page: https://archive.ics.uci.edu/dataset/352/online+retail
- Direct download: https://archive.ics.uci.edu/ml/machine-learning-databases/00352/Online%20Retail.xlsx
- DOI: https://doi.org/10.24432/C5BW33
- License: CC BY 4.0
- 541,909 rows, 8 columns, 2010-12-01 through 2011-12-09.

### 5.2 Required upload columns
`InvoiceNo`, `StockCode`, `Description`, `Quantity`, `InvoiceDate`, `UnitPrice`, `CustomerID`, `Country`

- `InvoiceNo`: string; values beginning with C indicate cancellation.
- `StockCode`: string.
- `Description`: string; missing values allowed but counted.
- `Quantity`: numeric; negative values may represent returns/cancellations and must not be automatically discarded.
- `InvoiceDate`: parseable date/time.
- `UnitPrice`: numeric; negative or null values are invalid for the MVP unless explicitly documented.
- `CustomerID`: nullable identifier.
- `Country`: string; missing values counted.

### 5.3 Derived fields
- `LineRevenue = Quantity * UnitPrice`
- `IsCancellation = InvoiceNo begins with C (case-insensitive)`
- `IsReturnOrNegativeLine = Quantity < 0 OR IsCancellation`
- `InvoiceMonth`, `InvoiceDateOnly`
- Normalized string identifiers (trim whitespace; preserve leading zeros and letter suffixes).

Use GBP (£) for currency labels because the source dataset records prices in sterling.

## 6. User stories

### Data ingestion
- As a user, I can download a CSV template so I know the required schema.
- As a user, I can upload a CSV batch.
- As a user, I can preview the uploaded data before accepting it.
- As a user, I can see validation results and rejected-row reasons.
- As a user, I can append valid records to the historical baseline for the current session.
- As a user, I can reset the upload and return to the historical baseline.

### Analytics
- As a user, I can see headline sales and customer KPIs.
- As a user, I can filter analytics by date and country.
- As a user, I can see revenue trends, product rankings, and country rankings.
- As a user, I can see returns/cancellations separately from positive sales.
- As a user, I can inspect customer RFM segments when customer IDs exist.

### Trust and quality
- As a user, I can see data-quality checks and the number of affected records.
- As a user, I can distinguish missing customer IDs from invalid transaction rows.
- As a user, I can see when the dashboard is using baseline-only or baseline-plus-upload data.
- As a user, I can see the source and historical date range.

## 7. Functional requirements

### FR-01: Baseline loading
- On first app load, load the UCI dataset from a cached local file if present.
- If no local file exists, download the XLSX and cache it using Streamlit caching.
- If download fails, display a helpful message instructing the user to place `Online_Retail.xlsx` in `data/`.
- Do not download the file on every rerun.

### FR-02: Upload
- Accept `.csv` files only in the MVP.
- Enforce a reasonable upload limit (e.g. 50 MB) and show a friendly message if exceeded.
- Read upload as strings first where appropriate to preserve identifiers.
- Validate required columns; show missing column names before processing.
- Do not mutate the baseline DataFrame.

### FR-03: Validation
- Validate parseable dates, numeric quantity and unit price, non-empty invoice and stock codes.
- Permit missing `CustomerID` and `Description`, but report them.
- Preserve valid negative quantities and cancellation invoices.
- Show accepted/rejected counts and sample rejection reasons.
- Never silently discard rows.

### FR-04: Append and deduplication
- Combine accepted rows with baseline for the current session.
- Detect exact duplicate transaction lines using a documented composite key such as `InvoiceNo + StockCode + InvoiceDate + Quantity + UnitPrice`.
- Do not remove historical duplicates without reporting them.
- Prevent the same upload from being appended multiple times on Streamlit reruns. Use a stable upload fingerprint and session state.
- Provide a reset control.

### FR-05: Dynamic analytics
All metrics must be derived from the active combined DataFrame on each data change. No hard-coded KPI values or static chart data.

### FR-06: Date and country filters
- Filters should apply consistently to KPIs, charts, tables, anomaly view, and recommendations.
- Default to full available date range.
- Handle a dataset containing only one date.

### FR-07: Business metrics
- Positive sales: sum of positive `LineRevenue`.
- Returns/cancellations: absolute sum of negative `LineRevenue` on return/cancellation lines; label clearly.
- Net sales: sum of `LineRevenue`, including negative lines.
- Invoice count: distinct invoice numbers excluding cancellation invoices for the order count; show cancellations separately.
- Customer count: distinct non-null customer IDs.
- Units sold: sum of positive quantities; optionally show net quantity separately.
- Explain definitions in tooltips or an info section.

### FR-08: Customer analytics
- Compute RFM only for non-null customer IDs.
- Recency is relative to the latest date in the active filtered dataset, not today's date.
- Frequency is distinct non-cancellation invoices.
- Monetary is net line revenue.
- Use transparent quantile-based segments; handle small datasets gracefully.

### FR-09: Anomaly monitoring
- Aggregate daily net revenue.
- Use a simple robust method such as rolling median with median absolute deviation, or a documented z-score fallback.
- Require a minimum history window before flagging anomalies.
- Display anomaly date, observed value, baseline, and deviation.
- Label results as statistical signals, not proof of a cause or fraud.

### FR-10: Recommendations
Generate deterministic rule-based recommendations from the current data. Every recommendation must show its supporting metric and threshold. Examples:
- High return ratio: investigate product return patterns.
- Revenue concentration: review dependency on top products/countries.
- Recent revenue decline: investigate product availability or campaign changes.
- High missing-customer share: improve customer ID capture.
Do not make unsupported claims.

### FR-11: Export
Allow users to download:
- Current filtered data as CSV.
- Data quality report as CSV.
- Daily or monthly aggregate report as CSV.

## 8. User experience requirements

- Simple, clean Streamlit UI.
- Sidebar navigation or tabs for Overview, Ingestion, Data Quality, Business Insights, and Anomaly Monitor.
- Show dataset mode and upload status near the top.
- Use GBP formatting with separators and sensible rounding.
- Charts must have titles, axis labels, and hover details.
- Show empty states instead of errors when filters return no data.
- Keep tables bounded with a row limit and optional download.
- Include a visible data source / attribution note.
- Avoid excessive animation, heavy UI frameworks, and unnecessary dependencies.

## 9. Non-functional requirements

- Lightweight deployment suitable for Streamlit Community Cloud.
- Use pandas for processing; avoid Spark/Kafka/Airflow in the deployed MVP.
- Cache historical data loading.
- Cache expensive deterministic transformations where safe.
- Keep functions modular and testable.
- Handle malformed uploads without crashing the app.
- Do not persist uploaded data beyond the session unless explicitly implemented later.
- No secrets or API keys required.
- No database server required.

## 10. Success metrics / acceptance criteria

1. App starts with the baseline dataset or displays actionable fallback instructions.
2. Baseline dataset loads only once per cache lifecycle.
3. Valid upload is previewed and validated.
4. Invalid rows are explained and excluded from analytics.
5. Valid uploaded rows change at least the KPI totals, trend chart, product/country summaries where relevant.
6. Re-running the app does not append the same upload repeatedly.
7. Reset returns all metrics to baseline-only values.
8. Missing CustomerID rows do not crash customer analytics.
9. Cancellation and negative quantity records are handled transparently.
10. App works with a small synthetic CSV and with the UCI dataset.
11. `streamlit run app.py` works locally.
12. Streamlit Community Cloud deployment instructions are documented.

## 11. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Dataset download unavailable | Support local file fallback and clear error text |
| Large dataset memory use | Use pandas, cache baseline, avoid copies where possible |
| Upload duplicate on rerun | Session-state upload fingerprint |
| New batch has a different schema | Validate and show missing/extra columns |
| Forecast misleading on sparse data | Prefer descriptive trend signals; label any forecast experimental |
| Historical and uploaded periods overlap | Show source flag and deduplication report |
| Upload contains future dates | Include them in active analytics and clearly identify uploaded period |

## 12. Future enhancements (not MVP)
- BigQuery or Redshift destination.
- AWS S3 object storage for uploads.
- Authentication and persistent upload history.
- REST API ingestion connectors.
- GCP Dataflow / Pub/Sub streaming demonstration.
- Automated tests and CI pipeline.
- Forecasting with backtesting and confidence intervals.
