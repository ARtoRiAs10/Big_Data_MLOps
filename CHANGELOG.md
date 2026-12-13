# Changelog

## [1.1.0] - Public repo + Streamlit/Render hosting
- Repository made **public** (full-history secret scan clean); branch protection enabled via API (required `test (3.11)`/`test (3.12)`, strict).
- Fixed CI workflow YAML syntax error (unquoted colon in step name) that prevented any job from starting.
- HOSTING.md rewritten: Streamlit Community Cloud (now eligible, recommended free) + Render single-service steps, heavy-dependency caveats.


## [1.0.0] - Production-grade upgrade
- License changed to **GNU GPLv3** (per maintainer request).
- TDD/BDD test suite covering the whole project: 22 unit tests, 17 Gherkin/BDD scenarios
  (`tests/features/`), 15 integration + OWASP security tests — 54 total, 89% core coverage.
- Fixed pandas-3 crash in feature store (core + dashboard sampling).
- OWASP hardening: lakehouse SELECT-only query guard + parameterized read_parquet,
  table/layer identifier validation, recommender input bounds, Dask cluster fallback.
- Fixed recommender dashboard crash (`session_state.items` dict-method collision, found by boot tests).
- Fixed lakehouse `__index_level_0__` leakage; PSI guard for constant features.
- CI: ruff + mypy + pytest (unit/BDD/security) + dashboard boot tests + 7 CLI smoke runs
  (py3.11/3.12), advisory pip-audit job, Dependabot.
- Unified multipage Streamlit app (`streamlit_app.py` + `pages/`), CSV export in all dashboards.
- Docker (`Dockerfile`, compose: unified :8508 + standalone :8501–8507) and Render single-service blueprint (`render.yaml`); see HOSTING.md.
- Removed tracked `__pycache__/*.pyc`; added `.gitignore`, `pyproject.toml`, root requirements.
- README corrected to the actual 7 projects; added AUDIT/BENCHMARKS/SECURITY/OPERATIONS/HOSTING docs.
