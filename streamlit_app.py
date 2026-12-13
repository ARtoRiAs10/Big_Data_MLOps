"""Unified entry point: all 7 Big-Data/MLOps dashboards in one Streamlit app.

Run locally:  streamlit run streamlit_app.py
Hosting:      see HOSTING.md (Streamlit Cloud / single Render free service).
Each sidebar page executes the corresponding per-project streamlit_app.py
unchanged (pages/*.py wrappers).
"""

import streamlit as st

st.set_page_config(page_title="Big Data & MLOps", layout="wide")
st.title("📊 Big Data & MLOps — 7 Systems, One App")
st.markdown("""
Seven self-contained big-data / MLOps simulations. Pick a project in the
sidebar — each page is the same dashboard that also runs standalone from
its project folder.

| # | Dashboard | Technique |
|---|---|---|
| 01 | MLOps CI/CD Pipeline | MLflow-tracked training, quality gate, auto-promotion |
| 02 | Realtime Recommendation | Micro-batch streaming + incremental matrix factorization |
| 03 | Distributed Processing | Dask vs pandas over partitioned Parquet |
| 04 | Feature Store | Point-in-time-correct joins + online serving (SQLite) |
| 05 | Drift Monitoring | PSI / KS drift metrics with alerting |
| 06 | A/B Testing Platform | Sequential testing + Thompson Sampling bandits |
| 07 | Data Lakehouse | Bronze/Silver/Gold on Parquet via DuckDB, lineage + time travel |

Every dashboard exports its result table as CSV. The test suite
(unit + BDD + security, see `tests/`) covers every core; OWASP notes in
`SECURITY.md`.
""")
st.info("👈 Use the sidebar pages to open a dashboard. Locally: `streamlit run streamlit_app.py`.")
