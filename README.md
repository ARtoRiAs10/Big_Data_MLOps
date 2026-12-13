# Big Data & MLOps — 7 Systems with Streamlit Dashboards

**▶ Live app: https://rtcs-bigdata.streamlit.app/** (Streamlit Community Cloud — all 7 dashboards in the sidebar)

Seven self-contained, runnable Python implementations of big-data / MLOps
systems — each with working core logic, a Streamlit dashboard that visualizes
it live, and automated tests (unit + BDD/Gherkin + OWASP security). Every
simulator is seeded, so its output is deterministic.

```
Big_Data_MLOps/
├── streamlit_app.py                 <- unified app: all 7 dashboards, one URL
├── pages/                           <- multipage wrappers (01…07)
├── .streamlit/config.toml           <- Streamlit config
├── render.yaml                      <- Render free single-service blueprint
├── pyproject.toml                   <- metadata + ruff/pytest/mypy config
├── requirements.txt                 <- consolidated runtime deps
├── requirements-dev.txt             <- dev deps (pytest, pytest-bdd, mypy, ruff, pip-audit)
├── benchmarks/bench.py              <- repeatable timing harness
├── scripts/boot_test_dashboards.py  <- CI: executes all dashboards headlessly
├── tests/                           <- 54 tests (unit + BDD + security), 88% core coverage
└── big_data_mlops/
    ├── Mlops_cicd_pipeline/             mlops_pipeline.py      (MLflow CI/CD + quality gate)
    ├── Realtime_recommendation_engine/  recommender.py         (micro-batch streaming + inc. MF)
    ├── Distributed_data_processing/     distributed_processing.py (Dask vs pandas, Parquet)
    ├── Feature_store/                   feature_store.py       (point-in-time joins, SQLite)
    ├── Drift_monitoring_dashboard/      drift_monitor.py       (PSI/KS drift alerts)
    ├── AB_testing_platform/             ab_testing.py          (sequential test + Thompson bandit)
    └── Data_lakehouse/                  lakehouse.py           (DuckDB Bronze/Silver/Gold)
```

Every project folder has the same structure:

```
<project>/
├── requirements.txt      <- exact pip dependencies for this project
├── <core_logic>.py        <- the pipeline/algorithm, also runnable standalone as a CLI
├── streamlit_app.py       <- interactive dashboard visualizing it live
└── README.md              <- project-specific setup, run commands, scope notes
```

## Quick start

```bash
# Unified app (all 7 dashboards, one process):
pip install -r requirements.txt
streamlit run streamlit_app.py        # http://localhost:8501

# Or a single project standalone:
cd big_data_mlops/Feature_store
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
python3 feature_store.py              # core CLI demo
streamlit run streamlit_app.py        # its dashboard
```

## Tests — TDD + BDD + OWASP security

```bash
pip install -r requirements-dev.txt
ruff check . && ruff format --check .
mypy big_data_mlops benchmarks scripts tests
python -m pytest -q --cov=big_data_mlops   # 54 tests: 22 unit + 17 BDD + 15 integration/security
python scripts/boot_test_dashboards.py     # executes all 15 dashboard scripts (AppTest)
python benchmarks/bench.py --repeat 10     # timing harness (see BENCHMARKS.md)
```

- **Unit tests** (`tests/test_units.py`) pin each core's contract: PIT-join no-leakage,
  PSI/KS behaviour, bandit allocation, promotion gating, lakehouse time-travel, Dask≡pandas.
- **BDD** (`tests/features/*.feature` + `tests/test_bdd.py`, pytest-bdd): one Gherkin
  feature per project (+ a security feature), scenarios written as behaviour.
- **Security tests** (`tests/test_integration_security.py`) map to the OWASP checklist
  in [SECURITY.md](SECURITY.md) — e.g. the lakehouse SQL surface rejects DELETE/DROP/
  multi-statements, table identifiers are validated, recommender events are bounds-checked.
- **Boot tests** execute every dashboard headlessly in CI — this caught 3 real crashes
  (pandas-3 `include_groups`, a `session_state.items` dict-method collision, and Dask
  worker-process startup in embedded contexts) that compile checks missed.

CI (`.github/workflows/ci.yml`, Python 3.11 + 3.12) runs exactly the commands above,
plus a smoke run of all 7 core CLIs and an advisory `pip-audit` job (OWASP A06).

## Benchmark results (before → after the production upgrade)

Full method and per-workload table in [BENCHMARKS.md](BENCHMARKS.md).

| Metric | Before | After | Improvement |
|---|---|---|---|
| Automated tests | **0** | **54 passing** (22 unit + 17 BDD + 15 security/integration) | new |
| Core coverage (493 stmts) | 0% (untested) | **88%** | **+88 pp** |
| Ruff findings | 43 | **0** | **−100%** |
| mypy errors | 3 | **0** | fixed |
| Core CLIs passing | 6/7 | **7/7** | crash fixed |
| Dashboards boot-verified | 0/15 scripts | **15/15** | new |
| Runtime per workload | baselined | all within ±20% noise (lakehouse build −29% mean, abs −19 ms) | **no claim** (see BENCHMARKS.md) |

## What improved (X improved Y by doing Z)

| X (before) | Improved Y (after) | By doing Z |
|---|---|---|
| 0 tests; correctness verified by running demos once | **54 tests, 88% core coverage** | TDD/BDD suite: unit contracts per core, Gherkin scenarios per project (`tests/features/`), integration equivalence (Dask≡pandas), OWASP security regressions |
| Feature store crashed on pandas 3 (`include_groups` removed) — core + dashboard | **7/7 CLIs pass** | Replacing `groupby.apply(sample, include_groups=True)` with a version-proof shuffle-then-`head(1)` per entity |
| Dashboard SQL box executed any SQL incl. DROP/DELETE (OWASP A03) | **SELECT-only, single-statement queries; parameterized parquet reads** | Guard in `Lakehouse.query()` + bound-parameter `read_parquet(?)` + layer/table identifier allow-lists, with parametrized security tests |
| Recommender dashboard crashed on load (`session_state.items` is the dict method) | **15/15 dashboards boot in CI** | Bracket access `st.session_state["items"]`, found + guarded by the AppTest boot suite |
| Distributed dashboard crashed when Dask worker processes couldn't start embedded | **Threaded-cluster fallback** | try process cluster → except → threaded `LocalCluster(processes=False)`; `try/finally` close in the core pipeline |
| Ruff 43 findings, mypy 3 errors | **0 / clean** | Autofixes + manual fixes (late-binding lambdas, typed collections), then `ruff format` + `mypy --check-untyped-defs` in CI |
| No CI; heavy-dep breakage found by hand | **Every push gated** (py3.11/3.12) | GitHub Actions: install dev deps, ruff, mypy, compile, unit+BDD+security tests, dashboard boot tests, 7 CLI smoke runs, advisory pip-audit |
| README claimed "21 projects / three categories" (only this category exists in this repo) | **README matches the actual 7 projects** | Rewriting from the real tree; sibling portfolios noted as separate repos |
| Lakehouse silver tables leaked `__index_level_0__` columns | **Clean schemas** | `reset_index(drop=True)` on write + a regression test |
| Runtime speed | **No claim** — all workloads within ±20% noise (lakehouse build −29% mean on −19 ms abs) | Algorithm math unchanged (seeded outputs asserted by tests); see BENCHMARKS.md |

## OWASP summary

Full A01–A10 checklist with evidence and residual risks: [SECURITY.md](SECURITY.md).
Headlines: injection surface hardened and test-locked (A03), no unsafe deserialization
(A08), no outbound requests/SSRF surface (A10), dependency audits in CI (A06).
Accepted-by-design: dashboards are unauthenticated local demo tools over synthetic
data (A01) — don't expose them against real data without front-door auth.

## Architecture

```mermaid
flowchart LR
  RAW[Generated raw events / parquet partitions] --> LH[01-07 cores]
  LH -->|MLflow sqlite| ML[mlops_pipeline]
  LH -->|DuckDB on Parquet| DUCK[lakehouse bronze/silver/gold]
  LH -->|SQLite offline + in-memory online| FSRC[feature_store]
  LH -->|[^] Dask/pandas| DIST[distributed_processing]
  LH --> DASH[Streamlit dashboards x7 + unified app]
  DASH -->|CSV download| USER[You]
  T[tests: unit + BDD + OWASP] --> LH
  CI[GitHub Actions: lint/type/test/boot/smoke/audit] --> LH
```

## Known limitations (honest scope)

- Simulations generate synthetic data locally; MLflow/SQLite/lakehouse stores are
  real but local files in `/tmp`. No cloud storage, Kafka, or Spark cluster (Dask local cluster is real).
- The lakehouse SQL surface is deliberately SELECT-only after hardening; writes go
  through `write_table()` (validated layer/table) instead of ad-hoc SQL.
- The recommender's headline metric tracks one sample user (noisy by design); tests
  assert the improving trend rather than a fixed hit-rate.

## Docs

- [AUDIT.md](AUDIT.md) — detection evidence (Module E big-data + C MLOps), findings, fixes
- [BENCHMARKS.md](BENCHMARKS.md) — before/after quality gates + runtime table and method
- [SECURITY.md](SECURITY.md) — OWASP Top-10 checklist with evidence
- [HOSTING.md](HOSTING.md) — free hosting: Render single-service blueprint (Vercel verdict inside)
- [OPERATIONS.md](OPERATIONS.md) — deploy/rollback runbook
- [CHANGELOG.md](CHANGELOG.md) · [CONTRIBUTING.md](CONTRIBUTING.md)

Requirements: Python 3.10+. License: **GNU GPLv3** (see [LICENSE](LICENSE)).
