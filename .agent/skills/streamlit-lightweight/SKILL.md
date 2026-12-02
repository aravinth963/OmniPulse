---
name: streamlit-lightweight
description: Build and maintain a small, deployable Streamlit application with clean navigation, session state, caching, accessible charts, and minimal dependencies.
---

# Streamlit Lightweight Skill

- Prefer native Streamlit components over custom frontend frameworks.
- Keep page files focused on presentation; put logic in `src/`.
- Use `st.cache_data` for deterministic data loading and transformations.
- Use `st.session_state` for user-controlled session state.
- Never mutate a cached DataFrame; copy before mutation.
- Make uploads explicit: preview first, confirm append second.
- Use stable fingerprints to prevent duplicate processing on reruns.
- Provide helpful errors, empty states, and bounded table previews.
- Keep requirements minimal and compatible with Streamlit Community Cloud.
- Use Plotly Express for simple, responsive charts.
- Ensure every chart is derived from current active data.
