# End-to-End MLOps CI/CD Pipeline with MLflow

Simulates daily train → log (MLflow) → quality-gate → auto-promote cycles, the core loop
of a production MLOps CI/CD system.

## Setup
```bash
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
```

## Run core pipeline (CLI)
```bash
python3 mlops_pipeline.py
```

## Run dashboard
```bash
streamlit run streamlit_app.py
```

## Inspect full MLflow experiment history
```bash
mlflow ui --backend-store-uri sqlite:////tmp/mlops_demo_mlruns/mlflow.db
```
(On Windows/Mac replace the temp path with the one printed by `mlops_pipeline.py`.)

## Scope note
Runs locally with an MLflow SQLite backend instead of a hosted MLflow tracking server, and
"CI/CD" here is simulated in a single script's loop rather than a real GitHub Actions/Jenkins
pipeline. To productionize: trigger `mlops_pipeline.py`'s daily cycle from a scheduled CI job,
and point `mlflow.set_tracking_uri` at a shared MLflow server.
