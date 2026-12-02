# Implementation Guide
## OmniPulse — Streamlit MVP

## 1. Architecture decisions

The deployed application should remain intentionally small:
- UI: Streamlit.
- Data manipulation: pandas.
- Charts: Plotly Express.
- Optional lightweight ML: scikit-learn.
- Dataset source: UCI Online Retail XLSX.
- State: Streamlit session state.
- Deployment: Streamlit Community Cloud.

Do not add Spark, Kafka, Airflow, Docker, a database server, or cloud credentials to the MVP. These are valuable interview topics and future extensions, but they make a small portfolio app harder to deploy and maintain.

## 2. Runtime flow

1. Streamlit starts.
2. Load historical UCI data using `@st.cache_data`.
3. Normalize baseline schema and derive fields.
4. User uploads a CSV on the Ingestion page.
5. Validate required columns and row-level values.
6. Show preview and validation summary.
7. On explicit "Add valid rows" action, store valid upload rows and a fingerprint in `st.session_state`.
8. Build active dataset = baseline + accepted upload rows.
9. Run shared transformations.
10. Recompute all pages from the active dataset.
11. Reset clears upload rows and fingerprint.

The baseline must be immutable. Never assign an uploaded DataFrame into the baseline variable.

## 3. Suggested file structure

```text
omnipulse/
├── app.py
├── requirements.txt
├── README.md
├── description.md
├── prd.md
├── implementation.md
├── .streamlit/
│   └── config.toml
├── data/
│   ├── .gitkeep
│   └── README.md
├── src/
│   ├── __init__.py
│   ├── config.py
│   ├── data_loader.py
│   ├── validation.py
│   ├── transformations.py
│   ├── metrics.py
│   ├── insights.py
│   ├── anomaly.py
│   └── charts.py
├── pages/
│   ├── 1_Executive_Overview.py
│   ├── 2_Data_Ingestion.py
│   ├── 3_Data_Quality.py
│   ├── 4_Business_Insights.py
│   └── 5_Anomaly_Monitor.py
├── tests/
│   ├── test_validation.py
│   ├── test_transformations.py
│   └── test_metrics.py
└── .agent/
    └── skills/
        ├── streamlit-lightweight/SKILL.md
        ├── retail-data-pipeline/SKILL.md
        └── data-quality-analytics/SKILL.md
```

The agent may choose a single-file Streamlit multipage approach or use `st.navigation`. Keep business logic in `src/`, not in page files.

## 4. Dependencies

Keep `requirements.txt` minimal:
```text
streamlit>=1.38,<2
pandas>=2.1,<3
numpy>=1.26,<3
plotly>=5.20,<7
openpyxl>=3.1,<4
scikit-learn>=1.4,<2
```

Only include scikit-learn if the app implements a small model. Do not add it merely for appearance. Pin compatible versions after local testing.

## 5. Dataset loading

Preferred source:
- Page: https://archive.ics.uci.edu/dataset/352/online+retail
- XLSX: https://archive.ics.uci.edu/ml/machine-learning-databases/00352/Online%20Retail.xlsx

Implement `load_historical_data()`:
- First check `data/Online_Retail.xlsx`.
- Otherwise download the XLSX using `urllib.request` or `requests` with a timeout.
- Cache the result with `st.cache_data`.
- Read the first worksheet with `pandas.read_excel`.
- Normalize column names and types.
- If remote download fails, show instructions to place the file in `data/`.
- Do not bundle the 22.6 MB workbook in the repository.

## 6. Canonical schema

Required fields:
```python
REQUIRED_COLUMNS = [
    "InvoiceNo", "StockCode", "Description", "Quantity",
    "InvoiceDate", "UnitPrice", "CustomerID", "Country"
]
```

Normalization rules:
- Trim column names and strings.
- Preserve InvoiceNo and StockCode as strings.
- Parse InvoiceDate with `pd.to_datetime(errors="coerce")`.
- Parse Quantity and UnitPrice with `pd.to_numeric(errors="coerce")`.
- CustomerID may be null; otherwise preserve a string-like identifier.
- Do not drop negative Quantity rows.
- InvoiceNo beginning with C is a cancellation.
- Derive `LineRevenue = Quantity * UnitPrice`.

## 7. Upload validation contract

Create a validation function returning:
- `valid_df`
- `rejected_df`
- `summary` dictionary
- `issues_df` or row-level reason column

Checks:
1. Required columns exist.
2. InvoiceNo is non-empty.
3. StockCode is non-empty.
4. Quantity parses as numeric.
5. UnitPrice parses as numeric and is not null.
6. InvoiceDate parses.
7. UnitPrice is not negative.
8. Quantity is non-zero (zero quantity may be rejected with reason).
9. Missing Description, CustomerID, or Country are warnings, not automatic rejection.
10. Negative quantities and cancellation invoices are valid business events.

Show sample rejected rows with reason. Never silently drop invalid rows.

## 8. Upload state and idempotency

Use Streamlit session state keys:
- `uploaded_valid_df`
- `uploaded_fingerprint`
- `upload_name`
- `upload_validation_summary`

Compute a stable fingerprint from file bytes (SHA-256). Append only when the user presses an explicit button. If the same fingerprint has already been accepted in this session, do not append it again. A new upload should replace the current active upload batch in the MVP, not accumulate multiple batches, unless the UI explicitly offers a multi-batch feature.

`Reset to historical baseline` clears all upload state.

## 9. Business definitions

Use consistent definitions across every page:
- `line_revenue = Quantity * UnitPrice`
- `positive_sales = sum(line_revenue where line_revenue > 0)`
- `returns_value = abs(sum(line_revenue where line_revenue < 0))`
- `net_sales = sum(line_revenue)`
- `invoice_count = nunique(InvoiceNo)` for non-cancellation invoices
- `cancellation_invoice_count = nunique(InvoiceNo)` for invoices beginning with C
- `identified_customers = nunique(CustomerID excluding null)`
- `units_sold = sum(Quantity where Quantity > 0)`
- `net_units = sum(Quantity)`

Do not label `net_sales` as gross revenue. Explain that invoice-line data can contain cancellations and returns.

## 10. Analytics

### Overview
- KPI cards: net sales, positive sales, returns value, invoices, identified customers, positive units.
- Daily/monthly net sales trend.
- Top products by positive sales.
- Top countries by net sales.
- Active data mode and date range.

### Customer RFM
For non-null CustomerID:
- Recency: days between customer's last purchase and maximum active dataset date.
- Frequency: distinct non-cancellation invoices.
- Monetary: net sales.
- Use quantile ranks only when there are enough customers; otherwise use clear fallback labels.
- Do not claim RFM segments are ground truth.

### Anomaly detection
- Aggregate net sales by day.
- Use a rolling median and median absolute deviation (MAD) or a robust z-score.
- Require at least 14 daily observations before generating signals.
- Use a conservative threshold and show baseline window.
- If insufficient history, explain that more daily data is needed.
- Anomaly is a signal for investigation, not a causal diagnosis.

### Recommendations
Create deterministic rules with evidence:
- Returns share = returns value / positive sales.
- Customer ID missing share.
- Top product revenue share.
- Month-over-month change only when at least two comparable months exist.
- Recommendations should say "review/investigate/consider", not assert a cause.

## 11. UI design

Use a clean, compact interface:
- App title and short subtitle.
- Sidebar: data mode, upload status, date filter, country filter.
- Navigation pages: Overview, Ingestion, Data Quality, Business Insights, Anomaly Monitor.
- KPI cards in rows.
- Plotly charts with readable labels and hover details.
- Use GBP (£) labels.
- Show source attribution in About / footer area.
- Use `st.info`, `st.warning`, and `st.success` sparingly.
- Do not create a large custom frontend or use a heavy component library.

## 12. Testing requirements

Test at minimum:
- Correct schema accepted.
- Missing required column rejected.
- Invalid date rejected.
- Invalid quantity rejected.
- Negative quantity retained.
- Cancellation invoice retained and classified.
- Missing CustomerID retained but counted.
- Duplicate upload not appended twice.
- Reset returns baseline-only state.
- Metrics change after valid rows are appended.
- Empty filter result does not crash charts.
- Tiny dataset works (including one date and one customer).

Use small synthetic DataFrames in tests. Do not depend on downloading the UCI file during unit tests.

## 13. Deployment

For Streamlit Community Cloud:
1. Push code to GitHub.
2. Ensure `requirements.txt` is at repository root.
3. Configure main file as `app.py`.
4. Deploy from Streamlit Community Cloud.
5. The app downloads/caches the public baseline at runtime.
6. If runtime network download is blocked, provide the local-file fallback documented in the app.

Avoid writing uploaded files to a permanent local path in a hosted deployment. Streamlit Community Cloud storage is not a durable database. Session-state upload behavior is sufficient for this MVP.

## 14. Definition of done

- App launches with a useful baseline view.
- Upload flow includes preview, validation, explicit append, and reset.
- Every dashboard page uses the active combined dataset.
- Uploading valid new dates/records visibly changes the analytics.
- Re-uploading the same file does not duplicate it.
- Data-quality issues are visible and downloadable.
- No unsupported AI-generated claims.
- Tests pass.
- README explains setup, dataset attribution, and deployment.
