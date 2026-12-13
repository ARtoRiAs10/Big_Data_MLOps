"""
Data Drift & Model Monitoring System
------------------------------------------
Monitors a deployed model's input feature distributions and prediction
distribution over time against a reference (training) baseline, using
standard statistical drift metrics: Population Stability Index (PSI),
Kolmogorov-Smirnov test, and prediction-distribution drift — the same
metrics production tools like Evidently AI / Fiddler / Arize compute, plus
automated threshold-based alerting.
"""

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.ensemble import RandomForestClassifier


def generate_reference_and_production_data(n_reference=3000, n_production=3000, seed=0, drift_severity=1.0):
    rng = np.random.default_rng(seed)

    reference = pd.DataFrame(
        {
            "age": rng.normal(40, 12, n_reference).clip(18, 90),
            "income": rng.lognormal(10.5, 0.5, n_reference),
            "credit_score": rng.normal(680, 60, n_reference).clip(300, 850),
            "debt_ratio": rng.beta(2, 5, n_reference),
        }
    )

    # production data drifts: age shifts older, income distribution widens, credit_score drops
    production = pd.DataFrame(
        {
            "age": rng.normal(40 + 8 * drift_severity, 12, n_production).clip(18, 90),
            "income": rng.lognormal(10.5 - 0.1 * drift_severity, 0.5 + 0.3 * drift_severity, n_production),
            "credit_score": rng.normal(680 - 40 * drift_severity, 60, n_production).clip(300, 850),
            "debt_ratio": rng.beta(2, 5, n_production),  # unchanged (no drift) — used as a control
        }
    )

    return reference, production


def train_reference_model(reference_df, seed=1):
    rng = np.random.default_rng(seed)
    true_logit = (
        (reference_df.credit_score - 680) / 60
        - (reference_df.debt_ratio - 0.3) * 3
        + rng.normal(0, 0.5, len(reference_df))
    )
    y = (true_logit > 0).astype(int)
    model = RandomForestClassifier(n_estimators=100, max_depth=5, random_state=seed)
    model.fit(reference_df, y)
    return model


def compute_psi(reference, production, n_bins=10):
    """Population Stability Index — the standard drift metric (PSI > 0.2 = significant drift)."""
    breakpoints = np.unique(np.percentile(reference, np.linspace(0, 100, n_bins + 1)))
    if len(breakpoints) < 3:  # (near-)constant reference feature: no measurable drift
        return 0.0
    breakpoints[0], breakpoints[-1] = -np.inf, np.inf
    ref_counts, _ = np.histogram(reference, bins=breakpoints)
    prod_counts, _ = np.histogram(production, bins=breakpoints)

    ref_pct = np.clip(ref_counts / len(reference), 1e-4, None)
    prod_pct = np.clip(prod_counts / len(production), 1e-4, None)

    psi = np.sum((prod_pct - ref_pct) * np.log(prod_pct / ref_pct))
    return psi


def compute_ks_test(reference, production):
    statistic, p_value = stats.ks_2samp(reference, production)
    return statistic, p_value


def run_drift_monitoring(reference_df, production_df, model, psi_alert_threshold=0.2, ks_alert_threshold=0.05):
    feature_report = []
    for col in reference_df.columns:
        psi = compute_psi(reference_df[col].values, production_df[col].values)
        ks_stat, ks_pvalue = compute_ks_test(reference_df[col].values, production_df[col].values)
        drift_detected = psi > psi_alert_threshold or ks_pvalue < ks_alert_threshold
        feature_report.append(
            {
                "feature": col,
                "psi": psi,
                "ks_statistic": ks_stat,
                "ks_pvalue": ks_pvalue,
                "drift_detected": drift_detected,
                "severity": "HIGH" if psi > 0.25 else ("MEDIUM" if psi > 0.1 else "LOW"),
            }
        )
    feature_report_df = pd.DataFrame(feature_report)

    ref_preds = model.predict_proba(reference_df)[:, 1]
    prod_preds = model.predict_proba(production_df)[:, 1]
    pred_psi = compute_psi(ref_preds, prod_preds)
    pred_ks_stat, pred_ks_pvalue = compute_ks_test(ref_preds, prod_preds)

    prediction_drift = {
        "psi": pred_psi,
        "ks_statistic": pred_ks_stat,
        "ks_pvalue": pred_ks_pvalue,
        "drift_detected": pred_psi > psi_alert_threshold,
        "ref_mean_pred": ref_preds.mean(),
        "prod_mean_pred": prod_preds.mean(),
    }

    return feature_report_df, prediction_drift, ref_preds, prod_preds


if __name__ == "__main__":
    reference, production = generate_reference_and_production_data(drift_severity=1.0)
    model = train_reference_model(reference)
    feature_report, prediction_drift, ref_preds, prod_preds = run_drift_monitoring(reference, production, model)
    print(feature_report)
    print("\nPrediction drift:", prediction_drift)
