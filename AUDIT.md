# Audit — Big_Data_MLOps

Skill applied: `production-grade-repo` (SKILL.md Phase 0–2, local copy — not committed).

## Assumptions (user unreachable for clarification rounds)
- Goal: portfolio/demo-grade big-data/MLOps simulations, made production-grade as a codebase (tests incl. TDD/BDD, CI, lint/types, OWASP hardening, docs) — not a deployed production data platform, so no cloud infra, auth system, or paid services added.
- License: set to **GNU GPLv3** per explicit user request (replaces the previous Apache-2.0 LICENSE).
- "Correct it" = fix defects found + make docs truthful. No new paid dependencies.

## Detected type(s) with evidence
- **Big data / data engineering (primary)** — Dask distributed processing over partitioned
  Parquet, DuckDB Bronze/Silver/Gold lakehouse with lineage + time travel.
- **AI/ML + MLOps (secondary)** — MLflow-tracked CI/CD promotion pipeline with quality
  gate, PSI/KS drift monitoring, feature store (point-in-time joins), Thompson-sampling
  A/B platform, streaming recommender (incremental matrix factorization).
- **Web dashboards (tertiary)** — `streamlit_app.py` + plotly in all 7 projects.
Evidence: 7 project folders in `big_data_mlops/`, 1,337 lines across cores+dashboards
pre-upgrade, per-project requirements (dask/mlflow/duckdb/sklearn/scipy), no tests/CI/packaging.

## Baseline (before changes)
- 6/7 core CLIs exit 0. **`feature_store.py` crashes on pandas 3** (`groupby.apply(include_groups=True)` removed) — also present in its Streamlit app.
- Ruff (default rules): **43 findings**. mypy: **3 errors** under check_untyped_defs.
- **0 automated tests** of any kind. No CI, no `.gitignore`, two tracked `__pycache__/*.pyc` binaries.
- README claimed "21 Full Implementations / three categories" — only this one category (7 projects) exists in this repo; sibling portfolios are separate repos.
- Security surface: lakehouse `query()` executed arbitrary SQL from a dashboard text box
  (incl. DDL/DML/multi-statement); `read_parquet('{path}')` and feature-store
  `read_sql(f"...{table_name}")` built SQL by string interpolation; lakehouse
  `write_table` accepted any layer/table name; silver tables leaked `__index_level_0__`.
- Boot-testing all dashboards (AppTest) found 3 more real bugs (see BENCHMARKS.md):
  recommender dashboard crashed on `st.session_state.items` (dict-method collision);
  feature-store dashboard crashed on pandas 3; distributed dashboard crashed when a
  process-based Dask cluster couldn't start in an embedded context.

## Findings and fixes
| Sev | Finding | Fix |
|---|---|---|
| P1 | Feature store (core + dashboard) crashes on pandas ≥3 | Version-proof shuffle-then-head(1) sampling; regression-covered by unit + BDD + boot tests |
| P1 | Dashboard SQL box could DROP/DELETE (OWASP A03) | SELECT-only single-statement guard in `Lakehouse.query()`; parameterized `read_parquet(?)`; tests in `test_integration_security.py` + `security.feature` |
| P1 | Recommender dashboard crashed: `session_state.items` resolves to dict method | Bracket access `st.session_state["items"]`, found by boot tests, guarded by boot suite in CI |
| P1 | Dask pipeline crashed when worker processes couldn't start (embedded/CI) | Try process cluster, fall back to threaded cluster with a printed notice; try/finally close |
| P1 | Zero tests for correctness-critical logic (PIT joins, PSI, bandits, promotion gate) | TDD/BDD suite: 22 unit + 17 Gherkin scenarios + 15 integration/security = **54 tests**, covering all 7 cores |
| P2 | SQL identifier injection via table names; arbitrary lakehouse layer/path | Regex/allow-list validation in lakehouse + feature store; input bounds in recommender events |
| P2 | Lakehouse tables leaked `__index_level_0__` index columns | `reset_index(drop=True)` on write; test asserts clean schemas |
| P2 | PSI crashed/degenerated on constant features | Unique-breakpoint guard returns 0.0 |
| P2 | Tracked `.pyc` binaries; no `.gitignore`/CI/lint/types | Removed from tracking, `.gitignore`, GitHub Actions (ruff+mypy+pytest/BDD+boot+smoke, py3.11/3.12), pip-audit advisory job, Dependabot |
| P2 | README claimed 21 projects across 3 categories | Rewritten to the actual 7 projects in this repo |
| P2 | 43 ruff findings; 3 mypy errors | Autofixes + manual fixes (lambda late-binding, any-annotation, import order); ruff format; mypy clean |

## OWASP
Full checklist in SECURITY.md (A01–A10), each item evidenced; injection items covered
by automated tests. Residual accepted risks are documented there (unauthenticated
local dashboards over synthetic data; SELECT can read local Parquet paths in the
local demo — restrict network exposure).

## Known limitations (documented, preserved intentionally)
- Simulations generate synthetic data locally; no real Kafka/Spark/cloud storage. The
  Dask engine is real (local cluster), DuckDB/SQLite/MLflow stores are real but local files.
- Lakehouse `query()` is deliberately SELECT-only after hardening — write operations
  go through `write_table()`, not ad-hoc SQL.
- Recommender headline metric is a single sample user's rank correlation (noisy);
  tests assert the improving trend, not a fixed hit-rate.

## Gates after
lint ok (0) | types ok (mypy clean) | tests 54 passed (88% core coverage, 493 stmts) |
boot 15/15 | 7/7 CLIs exit 0 | docker unified image serves /healthz 200
