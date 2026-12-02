# OmniPulse — Intelligent Enterprise Data Integration & Optimization Platform

OmniPulse is a lightweight, interactive Streamlit retail analytics and batch-ingestion application built on the public **UCI Online Retail** dataset.

Unlike static dashboards, OmniPulse loads an immutable historical baseline and lets users upload incremental CSV transaction batches, validate schema and row-level rules with explicit rejection reasons, append valid records to the current session, and dynamically recompute every KPI, chart, data-quality report, customer RFM summary, statistical anomaly signal, and rule-based recommendation.

---

## Key Capabilities

1. **Executive Overview (`pages/1_Executive_Overview.py`)**
   - Net Sales (£), Positive Sales (£), Returns & Cancellations (£), Non-Cancellation Invoices, Identified Customers, and Positive/Net Units Sold.
   - Daily and monthly revenue trend charts, top 10 products by positive sales, and top 10 countries by net sales.
   - Sanitized CSV downloads for filtered transactions and trend summaries.

2. **Data Ingestion (`pages/2_Data_Ingestion.py`)**
   - Downloadable CSV schema template.
   - Upload validation (`.csv`, up to 50 MB) preserving string identifiers (`InvoiceNo`, `StockCode`, leading zeros) and valid negative quantities / `C`-prefixed cancellation invoices.
   - Row-level rejection reporting with explicit reasons and downloadable rejected-rows CSV.
   - Explicit confirmation button to append valid rows, SHA-256 upload fingerprinting to block duplicate appends on Streamlit reruns, and one-click **Reset to historical baseline**.

3. **Data Quality (`pages/3_Data_Quality.py`)**
   - Completeness by field, exact duplicate line detection (`InvoiceNo + StockCode + InvoiceDate + Quantity + UnitPrice`), missing `CustomerID`/`Description`/`Country` counts, cancellation/return counts, and sample issue inspection.
   - Downloadable Data Quality report CSV.

4. **Business Insights (`pages/4_Business_Insights.py`)**
   - Product and country performance tables and charts.
   - Separate returns/cancellations trend and top returned SKUs.
   - Customer RFM segmentation for non-null `CustomerID` rows (quantile ranks when >= 12 identified customers, small-sample fallback otherwise).
   - Deterministic, evidence-backed recommendations displaying the measured metric and threshold that triggered each rule.

5. **Anomaly Monitor (`pages/5_Anomaly_Monitor.py`)**
   - Daily net revenue monitoring against a trailing rolling median and MAD baseline (with rolling std fallback when MAD is zero).
   - Requires at least 14 daily observations before generating flags; clearly labels anomalies as statistical investigation signals rather than causal diagnoses or fraud claims.

---

## Dataset Attribution & Local Fallback

- **Dataset:** UCI Online Retail by Daqing Chen (2015)
- **Source:** https://archive.ics.uci.edu/dataset/352/online+retail
- **Direct XLSX:** https://archive.ics.uci.edu/ml/machine-learning-databases/00352/Online%20Retail.xlsx
- **DOI:** https://doi.org/10.24432/C5BW33
- **License:** Creative Commons Attribution 4.0 (CC BY 4.0)
- **Coverage:** 541,909 transaction-line records, 8 columns, 2010-12-01 through 2011-12-09, prices in GBP (£).

On startup, OmniPulse checks for `data/Online_Retail.xlsx`. If absent, it downloads the workbook from the UCI repository and caches the normalized DataFrame with `@st.cache_data`. Do not commit `data/Online_Retail.xlsx` to git. If network download is unavailable, download `Online Retail.xlsx` manually and place it at `data/Online_Retail.xlsx`.

---

## Architecture

```text
omnipulse/
├── app.py                        # Streamlit entrypoint & navigation
├── requirements.txt              # Minimal dependencies
├── pyproject.toml                # Pytest configuration
├── .streamlit/config.toml        # Theme & headless server settings
├── data/                         # Optional local fallback location
├── src/
│   ├── config.py                 # Constants, thresholds, session keys
│   ├── data_loader.py            # Local/remote UCI loader + @st.cache_data
│   ├── validation.py             # CSV parsing, schema & row validation, SHA-256 fingerprint
│   ├── transformations.py        # Normalization, derived fields, filtering, deduplication
│   ├── metrics.py                # KPIs, trends, product/country stats, RFM, quality
│   ├── insights.py               # Deterministic rule-based recommendations
│   ├── anomaly.py                # Rolling median + MAD daily anomaly detection
│   ├── charts.py                 # Plotly Express visualizations
│   └── ui_state.py               # Shared session state & sidebar filter plumbing
├── pages/
│   ├── 1_Executive_Overview.py
│   ├── 2_Data_Ingestion.py
│   ├── 3_Data_Quality.py
│   ├── 4_Business_Insights.py
│   └── 5_Anomaly_Monitor.py
└── tests/
    ├── conftest.py
    ├── test_validation.py
    ├── test_transformations.py
    ├── test_metrics.py
    └── test_app_integration.py
```

---

## Local Setup & Execution

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
streamlit run app.py
```

### Running Tests (Offline)

```bash
pip install pytest
pytest -v
```

---

## Streamlit Community Cloud Deployment

1. Push this repository (without `data/Online_Retail.xlsx` or `.venv/`) to GitHub.
2. Open [Streamlit Community Cloud](https://share.streamlit.io/) and create a new app pointing to your repository.
3. Set the main file path to `app.py` and confirm `requirements.txt` is at the repository root.
4. Deploy. No secrets, database servers, or API keys are required; the baseline workbook is fetched and cached at runtime.

---

## Known Limitations (MVP Scope)

- Uploaded CSV batches are stored in `st.session_state` for the active browser session only (not persisted to a database or object storage).
- Each confirmed upload replaces the active uploaded batch rather than stacking multiple historical batches.
- The historical dataset ends in December 2011; uploaded batches simulate incremental feeds.
# OmniPulse
