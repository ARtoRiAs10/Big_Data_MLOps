.PHONY: test lint format bench smoke list clean boot typecheck dashboards

test:
	python3 -m pytest -q --cov=big_data_mlops --cov-report=term

lint:
	ruff check .
	ruff format --check .

typecheck:
	mypy big_data_mlops benchmarks scripts tests

boot:
	python3 scripts/boot_test_dashboards.py

format:
	ruff format .

bench:
	python3 benchmarks/bench.py --repeat 10

smoke:
	@for core in $$(find big_data_mlops -name "*.py" ! -name "streamlit_app.py" | sort); do \
		echo "== $$core"; python3 "$$core" > /dev/null 2>&1 || { echo "FAIL $$core"; exit 1; }; done
	@echo "all core CLIs OK"

dashboards:
	@echo "streamlit run streamlit_app.py  # unified: all 7 dashboards, one URL"
	@for app in $$(find big_data_mlops -name "streamlit_app.py" | sort); do \
		echo "streamlit run $$app"; done

clean:
	find . -name __pycache__ -type d -exec rm -rf {} + 2>/dev/null; rm -rf .pytest_cache .ruff_cache .mypy_cache .coverage htmlcov
