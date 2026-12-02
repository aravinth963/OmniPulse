---
name: retail-data-pipeline
description: Ingest, normalize, validate, transform, and analyze UCI Online Retail transaction data and incremental CSV batches.
---

# Retail Data Pipeline Skill

## Source schema
InvoiceNo, StockCode, Description, Quantity, InvoiceDate, UnitPrice, CustomerID, Country.

## Rules
- Preserve invoice and stock identifiers as strings.
- Parse dates and numeric fields explicitly.
- Treat InvoiceNo beginning with C as cancellation.
- Preserve negative Quantity values as valid return/cancellation events.
- Missing CustomerID is allowed but must be counted.
- Derive LineRevenue = Quantity * UnitPrice.
- Keep source rows and derived fields distinguishable.
- Keep the historical baseline immutable.
- Append validated upload rows only after explicit confirmation.
- Deduplicate only with a documented composite key and report duplicate counts.
- A new upload should not be silently merged multiple times due to Streamlit reruns.
- Never assume uploaded records are newer; inspect their actual dates.
