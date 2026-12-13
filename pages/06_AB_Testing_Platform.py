"""Multipage wrapper: executes the standalone AB_testing_platform dashboard unchanged."""

import runpy
import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent / "big_data_mlops" / "AB_testing_platform"
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

runpy.run_path(str(PROJECT_DIR / "streamlit_app.py"), run_name="__main__")
