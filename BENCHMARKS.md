# Benchmarks — before vs after the production upgrade

Method: identical harness before and after. `benchmarks/bench.py --repeat 10`
(mean + median of 10 runs after 1 warmup, reduced sizes, no network) on this
shared codespace, Python 3.14, pandas 3.x, mlflow 3.x. Micro-benchmarks here
have roughly ±20% run-to-run noise. No simulation algorithm was rewritten;
changes are correctness fixes (pandas-3 compatibility, Dask fallback), input
validation, and dropping the lakehouse index column on write.

Re-run: `python benchmarks/bench.py --repeat 10`

## Quality gates

| Metric | Before | After | Change |
|---|---|---|---|
| Automated tests | **0** | **54 passing** (22 unit + 17 BDD + 15 integration/security) | new |
| BDD coverage | none | 8 feature files, 17 scenarios covering all 7 projects | new |
| Core coverage (493 stmts) | 0% (untested) | **88%** | **+88 pp** |
| Ruff findings | 43 | **0** | **−100%** |
| mypy (check_untyped_defs) | 3 errors | **clean** (13 files) | fixed |
| CI | none | ruff + mypy + compile + pytest/BDD + boot tests + 7 CLI smoke (py3.11/3.12), advisory pip-audit | new |
| Dashboard boot-verified | 0/7 (never executed in CI) | **15/15** scripts (root + 7 wrappers + 7 standalone) via AppTest | new |
| Core CLIs passing | 6/7 (feature_store crashed on pandas 3) | **7/7** | crash fixed |
| Tracked binaries | 2 `__pycache__/*.pyc` in git | removed + `.gitignore` | fixed |

Per-module coverage after: recommender 96%, feature_store 93%, mlops_pipeline 93%,
drift_monitor 90%, ab_testing 86%, lakehouse 84%, distributed_processing 75%
(its Dask-cluster branch is exercised by the integration test at small scale).

Boot-test bug finds (things that were broken before, caught by executing the apps):
1. Feature-store dashboard (and core demo) crashed on pandas 3 — `include_groups` removal.
2. Recommender dashboard crashed: `st.session_state.items` resolves to the dict
   `.items()` method, not the stored DataFrame.
3. Distributed dashboard crashed when process-based Dask workers couldn't start
   embedded — now falls back to threaded workers with a printed notice.

## Runtime micro-benchmarks (mean ms/op, 10 reps, reduced sizes)

| Workload | Before | After | Δ mean | Note |
|---|---|---|---|---|
| ab_fixed (30-day sequential test) | 2.80 | 3.21 | +14.6% | noise (abs +0.4 ms) |
| bandit (Thompson, 6000 arrivals) | 122.06 | 129.68 | +6.2% | noise |
| lakehouse_build (medallion demo) | 63.97 | 45.34 | −29.1% | abs −18.6 ms; plausibly the dropped index column + noise — not claimed as an algorithmic gain |
| distributed_pandas_200k | 199.02 | 201.64 | +1.3% | noise |
| drift_monitor (1.5k rows + RF) | 303.71 | 297.74 | −2.0% | noise |
| feature_store_join (PIT join) | 31.65 | 30.78 | −2.8% | noise |
| mlops_cicd_3day (MLflow logging) | 775.24 | 785.32 | +1.3% | noise |
| recommender_1000ev (streaming) | 811.94 | 821.66 | +1.2% | noise |

Honest summary: **no runtime improvement is claimed.** All deltas except the
small lakehouse build are inside the ±20% noise band, and the simulation math
is unchanged (seeded determinism is asserted by tests). The measured wins are
correctness (a crashing project fixed, 6/7 → 7/7 CLIs), test coverage
(0 → 54 tests with TDD/BDD, 88% core coverage), lint/types (43 → 0, mypy clean),
security hardening (OWASP injection fixes with regression tests), and CI/boot
gates that execute every dashboard.
