---
name: data-quality-analytics
description: Implement transparent data validation, quality reporting, anomaly signals, and evidence-based business recommendations.
---

# Data Quality and Analytics Skill

- Distinguish hard errors (reject row) from soft warnings (retain and report).
- Return rejected rows with explicit reason strings.
- Do not silently discard malformed rows.
- Missing customer identifiers and descriptions are warnings, not necessarily invalid transactions.
- Negative quantities and cancellation invoices are valid business events.
- Show metric definitions and denominator choices.
- Anomaly detection requires adequate history and must be described as a statistical signal.
- Recommendations must include the measured evidence and threshold that triggered them.
- Do not claim causality, fraud, or guaranteed future outcomes.
- Handle small datasets, nulls, empty filters, and zero denominators safely.
