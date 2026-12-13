"""Repeatable micro-benchmarks for the 7 Big-Data/MLOps cores (no network).

Usage: python benchmarks/bench.py [--repeat N]
Modules are loaded by file path. Reduced sizes keep one pass fast while
exercising the same algorithms. The Dask workload times the pandas
equivalent on the same generated partitions — spinning up a Dask cluster
per rep would measure startup, not processing; the Dask path itself is
covered by the smoke/integration tests at small scale.
"""

import argparse
import importlib.util
import statistics
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "big_data_mlops"


def load(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def build_workloads():
    ab = load("ab_testing", "AB_testing_platform/ab_testing.py")
    lh = load("lakehouse", "Data_lakehouse/lakehouse.py")
    dist = load("distributed_processing", "Distributed_data_processing/distributed_processing.py")
    drift = load("drift_monitor", "Drift_monitoring_dashboard/drift_monitor.py")
    fs = load("feature_store", "Feature_store/feature_store.py")
    mlops = load("mlops_pipeline", "Mlops_cicd_pipeline/mlops_pipeline.py")
    rec = load("recommender", "Realtime_recommendation_engine/recommender.py")

    def drift_work():
        ref, prod = drift.generate_reference_and_production_data(n_reference=1500, n_production=1500, seed=0)
        model = drift.train_reference_model(ref)
        return drift.run_drift_monitoring(ref, prod, model)

    def fs_work():
        store = fs.FeatureStore(db_path="/tmp/bench_feature_store.db")
        raw = fs.generate_raw_events(n_entities=20, n_events_per_entity=10, seed=0)
        store.write_offline(
            raw, "entity_id", "event_timestamp", ["avg_spend_7d", "total_purchases", "days_since_signup"]
        )
        labels = raw[["entity_id", "event_timestamp"]].head(20)
        return store.get_historical_features(labels, ["avg_spend_7d"])

    def dist_work():
        data_dir, _ = dist.generate_partitioned_dataset(n_rows=200_000, n_partitions=4, seed=0)
        return dist.run_pandas_pipeline(data_dir)

    return {
        "ab_fixed": lambda: ab.simulate_fixed_ab_test(),
        "bandit": lambda: ab.simulate_thompson_sampling_bandit(),
        "lakehouse_build": lambda: lh.build_demo_lakehouse(),
        "distributed_pandas_200k": dist_work,
        "drift_monitor": drift_work,
        "feature_store_join": fs_work,
        "mlops_cicd_3day": lambda: mlops.run_cicd_simulation(n_days=3),
        "recommender_1000ev": lambda: rec.run_streaming_simulation(n_events=1000),
    }


def bench(fn, repeat):
    fn()  # warmup
    ts = []
    for _ in range(repeat):
        t0 = time.perf_counter()
        fn()
        ts.append((time.perf_counter() - t0) * 1000)
    return statistics.mean(ts), statistics.median(ts)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--repeat", type=int, default=10)
    args = ap.parse_args()
    print(f"{'workload':<26} {'mean_ms':>10} {'median_ms':>10} reps={args.repeat}")
    for name, fn in build_workloads().items():
        mean, med = bench(fn, args.repeat)
        print(f"{name:<26} {mean:>10.2f} {med:>10.2f}")
