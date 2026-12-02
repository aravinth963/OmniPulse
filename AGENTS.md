# Agent Instructions

## Authority
- `prd.md` is the source of truth for product behavior.
- `implementation.md` is the source of truth for architecture and implementation constraints.
- `description.md` explains the business purpose and should guide labels and UX.
- If instructions conflict, follow the PRD and explain any necessary deviation.

## Working rules
1. Inspect the repository before editing.
2. Build a working, lightweight Streamlit application; do not only produce mockups.
3. Keep UI code separate from reusable data logic.
4. Preserve the historical baseline; uploads are session-scoped incremental batches.
5. Recompute all analytics from the active dataset.
6. Validate input and make data loss visible.
7. Preserve valid cancellations and negative quantities.
8. Do not fabricate business insights or predictive results.
9. Keep dependencies small and deployment-friendly.
10. Add or update tests when changing data logic.
11. Run tests and a Streamlit startup check before declaring completion.
12. Report known limitations and any checks that could not be run.

## Security and privacy
- Do not add secrets, tokens, or credentials.
- Do not persist uploaded customer data to a public repository.
- Treat uploaded files as untrusted input.
- Enforce file type and size limits.
- Do not execute uploaded content.
