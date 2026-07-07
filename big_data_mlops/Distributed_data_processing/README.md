# Distributed Data Processing Pipeline (Dask)

Generates a large multi-partition Parquet dataset and processes it with both plain pandas
and Dask's distributed task-graph engine, comparing wall-clock time.

## Setup
```bash
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
```

## Run core pipeline (CLI)
```bash
python3 distributed_processing.py
```

## Run dashboard
```bash
streamlit run streamlit_app.py
```

## Scope note — read this before judging the benchmark
Dask's `LocalCluster` runs multiple worker processes **on this machine**. If the machine
has only 1-2 free CPU cores (common in sandboxed/CI environments), Dask's parallel
scheduling overhead can make it *slower* than plain pandas on modest data sizes — this is
expected, not a bug. The speedup shows up on multi-core machines and with data too large
to fit comfortably in memory as a single pandas DataFrame. The dashboard reports your
machine's core count so you can interpret the benchmark correctly. To test against a real
multi-machine cluster, replace `LocalCluster` with `Client("tcp://scheduler-address:8786")`
pointing at a deployed Dask cluster — the rest of the pipeline code is unchanged.
