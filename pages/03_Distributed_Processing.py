"""Multipage wrapper: executes the standalone Distributed_data_processing dashboard unchanged."""

import runpy
import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent / "big_data_mlops" / "Distributed_data_processing"
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

runpy.run_path(str(PROJECT_DIR / "streamlit_app.py"), run_name="__main__")
