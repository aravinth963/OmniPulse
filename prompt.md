# Antigravity Master Build Prompt — OmniPulse

You are a senior Python data engineer and Streamlit product developer. Build the application described in `prd.md`, `implementation.md`, and `description.md`. Read those files and the skills under `.agent/skills/` before coding. Treat the PRD as the product contract.

## Product
Build **OmniPulse — Intelligent Enterprise Data Integration & Optimization Platform**, a lightweight Streamlit application using the UCI Online Retail dataset as historical baseline data.

## Critical behavior
This is not a static dashboard.
1. Load the historical UCI Online Retail dataset.
2. Let the user upload a new transaction CSV matching the documented schema.
3. Preview and validate the uploaded data.
4. On explicit user confirmation, append valid rows to the historical baseline for the current session.
5. Recalculate all KPIs, charts, tables, data quality metrics, anomaly signals, and recommendations from the combined dataset.
6. Provide a reset button to return to historical baseline only.
7. Prevent duplicate appends on Streamlit reruns using a SHA-256 upload fingerprint in session state.
8. Preserve valid returns/cancellations and explain how they affect net sales.
9. Never mutate the cached historical baseline.
10. Make it obvious in the UI whether the user is viewing baseline-only or baseline + uploaded data.

## Dataset
Use UCI Online Retail:
- https://archive.ics.uci.edu/dataset/352/online+retail
- Direct XLSX: https://archive.ics.uci.edu/ml/machine-learning-databases/00352/Online%20Retail.xlsx
- DOI: https://doi.org/10.24432/C5BW33
- CC BY 4.0.
- Fields: InvoiceNo, StockCode, Description, Quantity, InvoiceDate, UnitPrice, CustomerID, Country.

Implement a cached download with a local fallback at `data/Online_Retail.xlsx`. Do not commit the full dataset.

## Technical constraints
- Python + Streamlit.
- pandas, numpy, Plotly Express, openpyxl; scikit-learn only if a genuinely useful lightweight feature is implemented.
- Use modular files as specified in `implementation.md`.
- Keep dependencies and memory use low.
- No Spark, Kafka, Airflow, database server, authentication, external paid APIs, or LLM dependency in the deployed MVP.
- Use session state for the single active uploaded batch.
- Do not claim persistent storage or real-time streaming.
- All charts and metrics must be computed from current active data, never hard-coded.
- Use GBP (£) for monetary labels.
- Include clear loading, error, empty, and success states.
- Keep UI professional, accessible, responsive, and simple.

## Required pages
1. Executive Overview
2. Data Ingestion
3. Data Quality
4. Business Insights
5. Anomaly Monitor

## Required features
- KPI cards: net sales, positive sales, returns value, non-cancellation invoices, identified customers, positive units.
- Date and country filters applied consistently.
- Daily/monthly revenue trend.
- Top products and countries.
- Customer RFM summary, gracefully handling null IDs and small datasets.
- Data quality summary: missingness, duplicates, invalid records, cancellations/returns.
- Row-level rejected record reasons.
- Download current filtered data, rejected rows, and summary reports as CSV.
- Robust daily anomaly signal only after enough observations; label it as a statistical flag, not a cause.
- Rule-based recommendations with supporting metrics and thresholds.
- Dataset source, license, date range, and limitations visible in app.

## Implementation workflow
Work in phases and keep the app runnable after each phase.

### Phase 1 — inspect and scaffold
- Read all specification and skill files.
- Create the exact folder structure.
- Create minimal `requirements.txt`, `.streamlit/config.toml`, and README.
- Implement data loading and schema normalization.
- Add a small synthetic fixture for tests.
- Run syntax checks and tests.

### Phase 2 — ingestion and validation
- Implement upload, preview, validation, accepted/rejected rows.
- Add explicit append and reset actions.
- Implement stable upload fingerprint and idempotency.
- Test invalid dates, missing required columns, negative quantities, cancellations, and missing customer IDs.

### Phase 3 — transformations and metrics
- Implement canonical derived columns and business metric definitions.
- Keep functions pure where possible.
- Test metric calculations with tiny fixtures.
- Ensure baseline is immutable.

### Phase 4 — UI and analytics
- Implement the five pages.
- Add consistent filters and visualizations.
- Recompute every visual from active data.
- Add RFM, anomaly monitor, and evidence-based recommendations.
- Add exports.

### Phase 5 — quality and deployment
- Run all tests.
- Test the app with a small sample CSV.
- Test upload/reset/re-upload behavior.
- Verify all pages work with empty filters and tiny datasets.
- Verify Streamlit startup.
- Review package size and dependencies.
- Complete README and deployment instructions.

## Code quality expectations
- Type hints for important functions.
- Docstrings for public functions.
- Clear separation between UI and data logic.
- No giant monolithic `app.py`.
- No silent exception swallowing.
- Avoid deprecated Streamlit APIs.
- Use stable, readable naming.
- Do not create fake metrics or sample values in production UI.
- Never fabricate an anomaly, recommendation, forecast, or upload result.
- Include tests that do not require network access.

## Required deliverables
- Working application source code.
- `requirements.txt`.
- `README.md`.
- `prd.md`, `implementation.md`, `description.md`.
- `.streamlit/config.toml`.
- `.agent/skills/` skill files.
- Unit tests.
- CSV upload template generator or downloadable template.
- Dataset attribution and clear local fallback instructions.

## Acceptance test (must actually perform)
1. Start the app with baseline only.
2. Record baseline KPIs.
3. Upload a valid CSV containing transactions with dates later than the baseline and at least one new product/customer/country where possible.
4. Confirm append.
5. Verify the date range, net sales, invoice count, product/country charts, and data quality page change appropriately.
6. Re-upload the same file and verify it is not appended twice.
7. Reset and verify baseline KPIs return.
8. Upload a malformed CSV and verify clear validation errors.
9. Verify a negative quantity and a cancellation invoice are preserved and classified.
10. Run unit tests.

Do not stop after writing a plan. Implement the application, run it, fix errors, and report exactly what was built and what tests were executed. If an environment restriction prevents a test, state that honestly.
