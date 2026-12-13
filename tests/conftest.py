"""Load the 7 standalone project cores by file path (same pattern as the
Streamlit dashboards in each project folder)."""

import importlib.util
import os
from pathlib import Path

import pytest

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")

BASE = Path(__file__).resolve().parent.parent / "big_data_mlops"
MODULES = {
    "ab": "AB_testing_platform/ab_testing.py",
    "lakehouse": "Data_lakehouse/lakehouse.py",
    "distributed": "Distributed_data_processing/distributed_processing.py",
    "drift": "Drift_monitoring_dashboard/drift_monitor.py",
    "feature": "Feature_store/feature_store.py",
    "mlops": "Mlops_cicd_pipeline/mlops_pipeline.py",
    "recommender": "Realtime_recommendation_engine/recommender.py",
}


def load(name):
    spec = importlib.util.spec_from_file_location(name, BASE / MODULES[name])
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="session")
def ab():
    return load("ab")


@pytest.fixture(scope="session")
def lake_mod():
    return load("lakehouse")


@pytest.fixture(scope="session")
def dist():
    return load("distributed")


@pytest.fixture(scope="session")
def drift():
    return load("drift")


@pytest.fixture(scope="session")
def feature():
    return load("feature")


@pytest.fixture(scope="session")
def mlops():
    return load("mlops")


@pytest.fixture(scope="session")
def recommender():
    return load("recommender")
