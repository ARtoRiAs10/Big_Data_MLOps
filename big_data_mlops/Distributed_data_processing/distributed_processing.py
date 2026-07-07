"""
Distributed Data Processing Pipeline for Large-Scale Datasets (Dask)
-----------------------------------------------------------------------
Generates a large synthetic transaction dataset partitioned across multiple
files/partitions, then processes it with Dask's distributed task-graph engine
(a local multi-process/multi-thread cluster here, the same API scales to a
real Dask cluster on many machines) — comparing wall-clock time against a
single-threaded pandas equivalent to demonstrate the parallel speedup.
"""
import numpy as np
import pandas as pd
import dask.dataframe as dd
from dask.distributed import Client, LocalCluster
import time
import os
import tempfile
import shutil

DATA_DIR = os.path.join(tempfile.gettempdir(), "distributed_demo_data")


def generate_partitioned_dataset(n_rows=2_000_000, n_partitions=8, seed=0):
    if os.path.exists(DATA_DIR):
        shutil.rmtree(DATA_DIR)
    os.makedirs(DATA_DIR)

    rng = np.random.default_rng(seed)
    rows_per_partition = n_rows // n_partitions

    regions = ["north", "south", "east", "west", "central"]
    categories = ["electronics", "grocery", "apparel", "home", "sports"]

    for p in range(n_partitions):
        r = np.random.default_rng(seed + p)
        df = pd.DataFrame({
            "transaction_id": np.arange(p * rows_per_partition, (p + 1) * rows_per_partition),
            "amount": r.lognormal(3, 1, rows_per_partition),
            "region": r.choice(regions, rows_per_partition),
            "category": r.choice(categories, rows_per_partition),
            "quantity": r.integers(1, 10, rows_per_partition),
            "discount_pct": r.uniform(0, 0.3, rows_per_partition),
        })
        df.to_parquet(os.path.join(DATA_DIR, f"part_{p:03d}.parquet"))

    return DATA_DIR, n_rows


def run_pandas_pipeline(data_dir):
    t0 = time.time()
    files = sorted(os.listdir(data_dir))
    dfs = [pd.read_parquet(os.path.join(data_dir, f)) for f in files]
    df = pd.concat(dfs, ignore_index=True)

    df["net_amount"] = df.amount * df.quantity * (1 - df.discount_pct)
    result = df.groupby(["region", "category"]).agg(
        total_revenue=("net_amount", "sum"),
        avg_order_value=("net_amount", "mean"),
        n_transactions=("transaction_id", "count"),
    ).reset_index()
    elapsed = time.time() - t0
    return result.sort_values("total_revenue", ascending=False), elapsed


def run_dask_pipeline(data_dir, n_workers=4):
    cluster = LocalCluster(n_workers=n_workers, threads_per_worker=1, silence_logs=50, dashboard_address=None)
    client = Client(cluster)

    t0 = time.time()
    ddf = dd.read_parquet(data_dir)
    ddf["net_amount"] = ddf.amount * ddf.quantity * (1 - ddf.discount_pct)

    result = ddf.groupby(["region", "category"]).agg(
        total_revenue=("net_amount", "sum"),
        avg_order_value=("net_amount", "mean"),
        n_transactions=("transaction_id", "count"),
    ).compute()
    elapsed = time.time() - t0

    n_partitions = ddf.npartitions
    client.close()
    cluster.close()

    return result.reset_index().sort_values("total_revenue", ascending=False), elapsed, n_partitions


if __name__ == "__main__":
    import os as _os
    print(f"Available CPU cores: {_os.cpu_count()}")
    data_dir, n_rows = generate_partitioned_dataset(n_rows=1_000_000, n_partitions=8)
    print(f"Generated {n_rows:,} rows across 8 parquet partitions")

    pandas_result, pandas_time = run_pandas_pipeline(data_dir)
    print(f"\nPandas (single-threaded) pipeline: {pandas_time:.2f}s")

    dask_result, dask_time, n_partitions = run_dask_pipeline(data_dir, n_workers=4)
    print(f"Dask ({4} workers requested) pipeline: {dask_time:.2f}s  ({n_partitions} partitions)")
    print(f"Speedup: {pandas_time / dask_time:.2f}x  (only >1x on machines with multiple free CPU cores)")

    print("\nTop regions/categories by revenue:")
    print(dask_result.head())
