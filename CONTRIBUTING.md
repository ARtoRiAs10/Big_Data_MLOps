# Contributing

```bash
pip install -r requirements-dev.txt
ruff check . && ruff format --check .
mypy big_data_mlops benchmarks scripts tests
python -m pytest -q --cov=big_data_mlops
python scripts/boot_test_dashboards.py
```

- Tests are TDD/BDD: add/extend a Gherkin scenario in `tests/features/` for new behaviour,
  plus unit tests in `tests/test_units.py`. Security-sensitive paths need a case in
  `tests/test_integration_security.py` (see SECURITY.md OWASP mapping).
- Keep each project self-contained: core logic runnable as `python3 <core>.py`.
- Simulations must stay seeded/deterministic; run `python3 benchmarks/bench.py` if you touch a hot loop.
