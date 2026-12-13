import plotly.graph_objects as go
import streamlit as st
from drift_monitor import generate_reference_and_production_data, run_drift_monitoring, train_reference_model

st.set_page_config(page_title="Data Drift Monitoring", layout="wide")
st.title("📉 Data Drift & Model Monitoring Dashboard")

st.markdown("""
Monitors a deployed model's **input feature distributions** and **prediction distribution**
against a reference (training) baseline using **PSI** (Population Stability Index) and
**Kolmogorov-Smirnov tests** — the same metrics production monitoring tools (Evidently AI,
Arize, Fiddler) compute, with automated threshold-based alerting.
""")

with st.sidebar:
    st.header("Simulation Settings")
    drift_severity = st.slider("Drift severity (0 = no drift, 1 = strong drift)", 0.0, 2.0, 1.0, 0.1)
    psi_threshold = st.slider("PSI alert threshold", 0.05, 0.5, 0.2, 0.05)
    n_samples = st.slider("Samples per dataset", 1000, 8000, 3000, 500)
    seed = st.number_input("Random seed", value=0, step=1)
    run = st.button("▶ Run Monitoring Check", type="primary", use_container_width=True)

if "feature_report" not in st.session_state or run:
    with st.spinner("Comparing production data against reference baseline..."):
        reference, production = generate_reference_and_production_data(
            n_reference=n_samples, n_production=n_samples, seed=int(seed), drift_severity=drift_severity
        )
        model = train_reference_model(reference, seed=int(seed) + 1)
        feature_report, prediction_drift, ref_preds, prod_preds = run_drift_monitoring(
            reference, production, model, psi_alert_threshold=psi_threshold
        )
        st.session_state.update(
            reference=reference,
            production=production,
            feature_report=feature_report,
            prediction_drift=prediction_drift,
            ref_preds=ref_preds,
            prod_preds=prod_preds,
        )

reference, production = st.session_state.reference, st.session_state.production
feature_report = st.session_state.feature_report
prediction_drift = st.session_state.prediction_drift
ref_preds, prod_preds = st.session_state.ref_preds, st.session_state.prod_preds

n_drifted = feature_report.drift_detected.sum()
c1, c2, c3 = st.columns(3)
c1.metric("Features Monitored", len(feature_report))
c2.metric("🚨 Drifted Features", int(n_drifted))
c3.metric(
    "Prediction Drift (PSI)",
    f"{prediction_drift['psi']:.3f}",
    "🚨 ALERT" if prediction_drift["drift_detected"] else "✅ stable",
)

st.subheader("📋 Feature Drift Report")


def highlight_severity(val):
    colors = {
        "HIGH": "background-color: #f8d7da",
        "MEDIUM": "background-color: #fff3cd",
        "LOW": "background-color: #d4edda",
    }
    return colors.get(val, "")


st.dataframe(
    feature_report.style.map(highlight_severity, subset=["severity"]).format(
        {"psi": "{:.3f}", "ks_statistic": "{:.3f}", "ks_pvalue": "{:.2e}"}
    ),
    use_container_width=True,
)

st.subheader("📊 Distribution Comparison: Reference vs Production")
feature_pick = st.selectbox("Select feature to inspect", options=reference.columns.tolist())
fig = go.Figure()
fig.add_trace(
    go.Histogram(
        x=reference[feature_pick],
        name="Reference (training)",
        opacity=0.6,
        marker_color="royalblue",
        histnorm="probability density",
        nbinsx=40,
    )
)
fig.add_trace(
    go.Histogram(
        x=production[feature_pick],
        name="Production (live)",
        opacity=0.6,
        marker_color="firebrick",
        histnorm="probability density",
        nbinsx=40,
    )
)
fig.update_layout(barmode="overlay", height=400, title=f"{feature_pick}: Reference vs Production Distribution")
st.plotly_chart(fig, use_container_width=True)

st.subheader("🎯 Prediction Distribution Drift")
fig2 = go.Figure()
fig2.add_trace(
    go.Histogram(
        x=ref_preds,
        name="Reference predictions",
        opacity=0.6,
        marker_color="royalblue",
        histnorm="probability density",
        nbinsx=30,
    )
)
fig2.add_trace(
    go.Histogram(
        x=prod_preds,
        name="Production predictions",
        opacity=0.6,
        marker_color="firebrick",
        histnorm="probability density",
        nbinsx=30,
    )
)
fig2.update_layout(
    barmode="overlay", height=350, title="Model Output Probability Distribution: Reference vs Production"
)
st.plotly_chart(fig2, use_container_width=True)

if n_drifted > 0:
    st.error(
        f"🚨 **{n_drifted} feature(s) show significant drift.** Consider retraining the model on recent "
        f"production data, or investigating the upstream data source for pipeline issues."
    )
else:
    st.success("✅ No significant drift detected — model inputs remain consistent with training distribution.")

st.download_button(
    "Download results (CSV)", feature_report.to_csv(index=False), file_name="drift_report.csv", mime="text/csv"
)
