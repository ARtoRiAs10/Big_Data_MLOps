import plotly.graph_objects as go
import streamlit as st
from mlops_pipeline import run_cicd_simulation

st.set_page_config(page_title="MLOps CI/CD Pipeline", layout="wide")
st.title("🔁 End-to-End MLOps CI/CD Pipeline with MLflow")

st.markdown("""
Simulates a production MLOps loop: each "day", new data arrives → a **candidate model
trains** → params/metrics are logged to **MLflow tracking** → the candidate is checked
against a **quality gate** (min AUC) and must **beat the current production model** to be
**auto-promoted** — the same gate-and-promote logic used in real ML CI/CD pipelines.
""")

with st.sidebar:
    st.header("Pipeline Settings")
    n_days = st.slider("Number of days to simulate", 5, 30, 15)
    quality_gate = st.slider("Quality gate (min AUC)", 0.5, 0.95, 0.80, 0.02)
    min_improvement = st.slider("Min improvement to promote", 0.0, 0.05, 0.005, 0.005)
    run = st.button("▶ Run CI/CD Simulation", type="primary", use_container_width=True)

if "history" not in st.session_state or run:
    with st.spinner("Running daily train → log → gate → promote cycle via MLflow..."):
        st.session_state.history = run_cicd_simulation(
            n_days=n_days, quality_gate_auc=quality_gate, min_improvement=min_improvement
        )

history = st.session_state.history

c1, c2, c3 = st.columns(3)
c1.metric("Total Promotions", int(history.promoted.sum()))
c2.metric("Days Simulated", len(history))
c3.metric("Final Production AUC", f"{history.production_auc_after_decision.iloc[-1]:.4f}")

fig = go.Figure()
fig.add_trace(
    go.Scatter(
        x=history.day,
        y=history.candidate_auc,
        name="Candidate model AUC",
        mode="lines+markers",
        line={"color": "royalblue"},
    )
)
fig.add_trace(
    go.Scatter(
        x=history.day,
        y=history.production_auc_after_decision,
        name="Production model AUC",
        mode="lines+markers",
        line={"color": "seagreen", "width": 3},
    )
)
fig.add_trace(
    go.Scatter(x=history.day, y=history.quality_gate, name="Quality gate", line={"color": "gray", "dash": "dash"})
)
promoted_days = history[history.promoted]
fig.add_trace(
    go.Scatter(
        x=promoted_days.day,
        y=promoted_days.candidate_auc,
        mode="markers",
        marker={"size": 14, "color": "gold", "symbol": "star", "line": {"width": 1, "color": "black"}},
        name="🚀 Promoted",
    )
)
fig.update_layout(
    height=500,
    xaxis_title="Day",
    yaxis_title="Validation AUC",
    title="Candidate vs Production Model Performance Over Time",
)
st.plotly_chart(fig, use_container_width=True)

st.subheader("📋 Daily CI/CD Decisions")


def color_decision(val):
    if "PROMOTED" in val:
        return "background-color: #d4edda"
    elif "quality gate" in val:
        return "background-color: #f8d7da"
    return "background-color: #fff3cd"


st.dataframe(
    history[["day", "candidate_auc", "production_auc_after_decision", "decision"]]
    .style.map(color_decision, subset=["decision"])
    .format({"candidate_auc": "{:.4f}", "production_auc_after_decision": "{:.4f}"}),
    use_container_width=True,
    height=400,
)

st.info(
    "💡 Every run is also logged to a local MLflow tracking store "
    "(`file:{...}/mlops_demo_mlruns` via SQLite). Run `mlflow ui --backend-store-uri sqlite:///<path>/mlflow.db` "
    "to browse full experiment history, params, and metrics in the MLflow web UI."
)

st.download_button(
    "Download results (CSV)", history.to_csv(index=False), file_name="mlops_run_history.csv", mime="text/csv"
)
