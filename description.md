# OmniPulse — Intelligent Enterprise Data Integration & Optimization Platform

## What this project does

OmniPulse is a lightweight, interactive data platform prototype for a retail business. It demonstrates how raw transaction data can be ingested, validated, combined with historical data, transformed into analytics-ready information, and used to surface business signals.

The app starts with the public UCI Online Retail dataset as its historical baseline. A user can then upload a new CSV transaction batch. The application validates the new data, reports data-quality issues, combines valid rows with the baseline, and recalculates all analytics. This makes the dashboard behave like a small operational data product rather than a static portfolio dashboard.

## Business problem

Retail businesses often have transaction records spread across exports and operational systems. Decision-makers need a consistent view of revenue, orders, customers, products, returns, and unusual changes. Poorly formatted, duplicated, or incomplete data can distort those decisions.

OmniPulse demonstrates a simple workflow:

1. **Ingest:** Load a known historical transaction dataset and accept new CSV batches.
2. **Validate:** Check required columns, types, missing values, invalid quantities/prices, dates, and duplicate transaction lines.
3. **Transform:** Standardize fields and derive line revenue, month, country/product/customer summaries, and cancellation/return indicators.
4. **Integrate:** Combine the historical baseline with the accepted upload for the current session.
5. **Analyze:** Recalculate KPIs, time trends, product and country performance, customer segments, and return/cancellation metrics.
6. **Detect:** Flag unusual daily revenue or order activity using a transparent statistical baseline.
7. **Recommend:** Generate rule-based business suggestions from the observed data, with the evidence shown alongside each suggestion.

## Dataset

**UCI Online Retail** by Daqing Chen, published in the UCI Machine Learning Repository.

- Source: https://archive.ics.uci.edu/dataset/352/online+retail
- DOI: https://doi.org/10.24432/C5BW33
- License: Creative Commons Attribution 4.0 (CC BY 4.0)
- 541,909 transaction-line records.
- Date coverage: 1 December 2010 to 9 December 2011.
- Fields: InvoiceNo, StockCode, Description, Quantity, InvoiceDate, UnitPrice, CustomerID, Country.

The dataset includes cancellations (invoice numbers beginning with `C`), negative quantities, and missing customer identifiers. The app must preserve and explain these business realities rather than blindly deleting them.

## What changes when new data is uploaded?

The baseline remains unchanged. Uploaded records are treated as a new batch and combined with the baseline for the current app session. All relevant charts, tables, KPIs, quality metrics, anomaly signals, and recommendations must use the combined dataset.

A visible data mode indicator should show:
- Historical baseline only, or
- Historical baseline + uploaded batch.

A reset action should remove the uploaded batch from the session and return to the baseline view.

## Main application pages

### 1. Executive Overview
- Net sales value (GBP).
- Positive sales value.
- Returns/cancellations value.
- Unique invoices.
- Active identified customers.
- Units sold (net).
- Sales trend by day/month.
- Top products and countries.
- Data mode and selected date range.

### 2. Data Ingestion
- Upload CSV.
- Download a CSV template.
- Preview uploaded records.
- Validate schema and row-level quality.
- Show accepted and rejected row counts with reasons.
- Append valid records to the current session dataset.
- Reset uploaded batch.

### 3. Data Quality
- Completeness by field.
- Duplicate line count.
- Invalid quantity/price/date counts.
- Missing customer ID count.
- Cancellation/return count.
- Validation issue sample table.

### 4. Business Insights
- Product performance.
- Country performance.
- Customer RFM-style segmentation (Recency, Frequency, Monetary).
- Monthly and daily sales trends.
- Returns and cancellations.
- Rule-based recommendations with metric evidence.

### 5. Anomaly Monitor
- Daily net revenue and invoice counts.
- Simple rolling median / median absolute deviation or robust z-score detection.
- Highlight unusual dates and show the observed value versus baseline.
- Do not describe anomalies as confirmed fraud or root causes.

## What this project is not

- It is not a production multi-tenant enterprise platform.
- It does not connect to real CRM, ERP, payment, or logistics systems.
- It does not provide real-time streaming; uploads simulate arrival of a new batch.
- It does not use a large language model to invent recommendations.
- It does not claim forecasts are certain. The MVP should prefer transparent historical trend summaries; optional forecasting must be clearly labelled experimental.

## Intended audience

Recruiters and interviewers hiring data engineers, analytics engineers, or junior data engineers. The project demonstrates data ingestion, schema validation, data cleaning, integration, transformations, analytical modelling, data quality, and a deployable data application.

## Suggested portfolio description

**OmniPulse is a lightweight Streamlit data integration and business intelligence platform built on the UCI Online Retail dataset. It combines historical transactions with newly uploaded CSV batches, validates and transforms records, and dynamically refreshes sales, customer, product, returns, anomaly, and recommendation views. The project demonstrates practical ETL/ELT concepts, data quality controls, incremental batch ingestion, analytical data modelling, and decision-support reporting in a deployable Python application.**
