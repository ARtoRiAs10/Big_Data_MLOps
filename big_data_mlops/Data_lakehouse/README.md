# Data Lakehouse — Governance & Lineage Tracking

Mini Delta Lake/Iceberg-inspired lakehouse on local Parquet files queried via DuckDB, with
Bronze/Silver/Gold medallion architecture, schema registry, version/commit log (time
travel), and lineage tracking.

## Setup
```bash
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
```

## Run core pipeline (CLI)
```bash
python3 lakehouse.py
```

## Run dashboard
```bash
streamlit run streamlit_app.py
```
Try the "Time Travel" section to compare table versions, and run custom SQL directly on
the Parquet files in the SQL editor at the bottom.

## Scope note
Uses local Parquet files + a hand-rolled commit log instead of the real Delta Lake / Apache
Iceberg transaction log format — DuckDB's `read_parquet` gives genuine SQL-on-files
querying, which is the core lakehouse capability, while the versioning/lineage/governance
layer is a simplified from-scratch implementation of the same ideas those formats provide
natively (ACID transactions, schema enforcement, time travel).
