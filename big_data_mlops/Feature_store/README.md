# Feature Store — Consistent Train/Serve Pipelines

Minimal Feast-inspired feature store: SQLite offline store with point-in-time-correct
historical feature retrieval (no label leakage) + in-memory online store for low-latency
serving, sharing one feature registry for train/serve consistency.

## Setup
```bash
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
```

## Run core pipeline (CLI)
```bash
python3 feature_store.py
```

## Run dashboard
```bash
streamlit run streamlit_app.py
```

## Scope note
Uses SQLite for the offline store and a Python dict for the online store, instead of
Feast's typical BigQuery/Snowflake (offline) + Redis/DynamoDB (online) backends — the same
API contract (register → write_offline → get_historical_features / get_online_features)
would carry over to swapping in those production backends.
