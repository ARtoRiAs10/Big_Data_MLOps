"""
End-to-End MLOps CI/CD Pipeline with MLflow
------------------------------------------------
Simulates a production MLOps loop: new data arrives in batches -> train
candidate model -> log params/metrics/model to MLflow tracking -> validate
against a quality gate -> if it beats the current "production" model,
auto-promote it (like a CI/CD deploy step) -> otherwise reject and keep
serving the old model. Repeats over multiple "days" as data drifts, showing
automated retraining decisions.
"""

import os
import tempfile

import mlflow
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split

MLRUNS_DIR = os.path.join(tempfile.gettempdir(), "mlops_demo_mlruns")
os.makedirs(MLRUNS_DIR, exist_ok=True)
DB_PATH = os.path.join(MLRUNS_DIR, "mlflow.db")
mlflow.set_tracking_uri(f"sqlite:///{DB_PATH}")
EXPERIMENT_NAME = "mlops_cicd_demo"


def generate_daily_batch(day, n_samples=800, seed_offset=0):
    rng = np.random.default_rng(day + seed_offset)
    X = rng.normal(0, 1, (n_samples, 6))
    # slow drift in the true decision boundary over "days" to require periodic retraining
    drift = day * 0.03
    weights = np.array([1.5, -1.2, 0.8, 0.5 + drift, -0.4, 0.3])
    logits = X @ weights + rng.normal(0, 0.5, n_samples)
    y = (logits > 0).astype(int)
    cols = [f"f{i}" for i in range(6)]
    df = pd.DataFrame(X, columns=cols)
    df["target"] = y
    return df


def run_cicd_simulation(n_days=15, quality_gate_auc=0.80, min_improvement=0.005):
    mlflow.set_experiment(EXPERIMENT_NAME)

    production_model = None
    production_auc = 0.0
    history = []

    for day in range(n_days):
        df = generate_daily_batch(day)
        X_train, X_val, y_train, y_val = train_test_split(
            df.drop(columns="target"), df.target, test_size=0.3, random_state=day
        )

        n_estimators = 100
        max_depth = 5

        with mlflow.start_run(run_name=f"day_{day}_candidate"):
            candidate = RandomForestClassifier(
                n_estimators=n_estimators, max_depth=max_depth, random_state=day, class_weight="balanced"
            )
            candidate.fit(X_train, y_train)
            candidate_auc = roc_auc_score(y_val, candidate.predict_proba(X_val)[:, 1])

            mlflow.log_param("day", day)
            mlflow.log_param("n_estimators", n_estimators)
            mlflow.log_param("max_depth", max_depth)
            mlflow.log_metric("val_auc", candidate_auc)
            mlflow.log_metric("quality_gate", quality_gate_auc)

            passed_gate = candidate_auc >= quality_gate_auc
            improved = production_model is None or (candidate_auc - production_auc) >= min_improvement

            promoted = passed_gate and improved
            mlflow.log_metric("promoted", int(promoted))

            if promoted:
                production_model = candidate
                production_auc = candidate_auc
                decision = "PROMOTED to production"
            elif not passed_gate:
                decision = "REJECTED (failed quality gate)"
            else:
                decision = "REJECTED (no improvement over production)"

            # evaluate current production model (old or newly promoted) on this day's data
            current_prod_auc = (
                roc_auc_score(y_val, production_model.predict_proba(X_val)[:, 1]) if production_model else np.nan
            )

        history.append(
            {
                "day": day,
                "candidate_auc": candidate_auc,
                "quality_gate": quality_gate_auc,
                "production_auc_after_decision": current_prod_auc,
                "promoted": promoted,
                "decision": decision,
            }
        )

    return pd.DataFrame(history)


if __name__ == "__main__":
    history = run_cicd_simulation()
    print(history)
    print(f"\nTotal promotions: {history.promoted.sum()} / {len(history)} days")
