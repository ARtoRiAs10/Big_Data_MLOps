import plotly.graph_objects as go
import streamlit as st
from ab_testing import simulate_fixed_ab_test, simulate_thompson_sampling_bandit
from plotly.subplots import make_subplots

st.set_page_config(page_title="A/B Testing Platform", layout="wide")
st.title("🧪 A/B Testing Platform — Sequential Testing + Multi-Armed Bandit")

tab1, tab2 = st.tabs(["📐 Sequential A/B Test", "🎰 Thompson Sampling Bandit"])

with tab1:
    st.markdown("""
    Traditional 50/50 A/B test using an **always-valid (mSPRT-style) sequential test** —
    unlike a naive t-test, you can check significance *every day* without inflating the
    false-positive rate from repeated peeking.
    """)
    c1, c2, c3, c4 = st.columns(4)
    rate_a = c1.slider("True conversion rate A", 0.02, 0.30, 0.10, 0.01)
    rate_b = c2.slider("True conversion rate B", 0.02, 0.30, 0.12, 0.01)
    n_per_day = c3.slider("Visitors per day", 50, 1000, 200, 50)
    n_days = c4.slider("Test duration (days)", 5, 90, 30, 5)

    if st.button("▶ Run Sequential A/B Test", type="primary"):
        st.session_state.fixed_results = simulate_fixed_ab_test(
            true_rate_a=rate_a, true_rate_b=rate_b, n_per_day=n_per_day, n_days=n_days
        )

    if "fixed_results" in st.session_state:
        results = st.session_state.fixed_results
        sig_day = results[results.significant].day.min() if results.significant.any() else None

        m1, m2, m3 = st.columns(3)
        m1.metric("Final Lift (B vs A)", f"{results.lift_pct.iloc[-1]:+.1f}%")
        m2.metric("Significant?", "Yes ✅" if results.significant.iloc[-1] else "Not yet")
        m3.metric("First Significant Day", sig_day if sig_day is not None else "—")

        fig = make_subplots(
            rows=2, cols=1, shared_xaxes=True, subplot_titles=("Conversion Rates Over Time", "Always-Valid p-value")
        )
        fig.add_trace(
            go.Scatter(x=results.day, y=results.a_rate, name="Variant A", line={"color": "gray"}), row=1, col=1
        )
        fig.add_trace(
            go.Scatter(x=results.day, y=results.b_rate, name="Variant B", line={"color": "royalblue"}), row=1, col=1
        )
        fig.add_trace(
            go.Scatter(x=results.day, y=results.always_valid_p, name="p-value", line={"color": "darkorange"}),
            row=2,
            col=1,
        )
        fig.add_hline(y=0.05, line_dash="dash", line_color="red", row=2, col=1)
        fig.update_layout(height=550, xaxis2_title="Day")
        st.plotly_chart(fig, use_container_width=True)
        with st.expander("Daily results"):
            st.dataframe(results, use_container_width=True)

with tab2:
    st.markdown("""
    **Thompson Sampling** dynamically shifts traffic toward the best-performing variant
    *during* the experiment (instead of a fixed split), minimizing lost conversions
    ("regret") from continuing to show users an inferior variant.
    """)
    c1, c2, c3, c4 = st.columns(4)
    rate_a2 = c1.slider("True rate A", 0.02, 0.30, 0.10, 0.01, key="bandit_a")
    rate_b2 = c2.slider("True rate B", 0.02, 0.30, 0.12, 0.01, key="bandit_b")
    rate_c2 = c3.slider("True rate C", 0.02, 0.30, 0.08, 0.01, key="bandit_c")
    n_total = c4.slider("Total visitors", 500, 20000, 6000, 500, key="bandit_n")

    if st.button("▶ Run Thompson Sampling Bandit", type="primary"):
        (
            st.session_state.bandit_hist,
            st.session_state.total_pulls,
            st.session_state.arm_names,
            st.session_state.final_regret,
        ) = simulate_thompson_sampling_bandit(true_rates=(rate_a2, rate_b2, rate_c2), n_total=n_total)

    if "bandit_hist" in st.session_state:
        hist = st.session_state.bandit_hist
        total_pulls = st.session_state.total_pulls
        arm_names = st.session_state.arm_names

        m1, m2, m3 = st.columns(3)
        m1.metric("Best Arm", max(total_pulls, key=total_pulls.get))
        m2.metric("Cumulative Regret", f"{st.session_state.final_regret:.1f}")
        m3.metric("Traffic to Best Arm", f"{max(total_pulls.values()) / sum(total_pulls.values()) * 100:.1f}%")

        fig2 = go.Figure()
        for arm in arm_names:
            fig2.add_trace(go.Scatter(x=hist.t, y=hist[f"est_rate_{arm}"], name=f"Arm {arm} estimated rate"))
        fig2.update_layout(
            height=400,
            xaxis_title="Visitor #",
            yaxis_title="Estimated conversion rate",
            title="Bandit's Belief About Each Arm's Conversion Rate Over Time",
        )
        st.plotly_chart(fig2, use_container_width=True)

        fig3 = go.Figure(go.Bar(x=arm_names, y=[total_pulls[a] for a in arm_names], marker_color="royalblue"))
        fig3.update_layout(height=300, title="Final Traffic Allocation per Arm", yaxis_title="Visitors shown this arm")
        st.plotly_chart(fig3, use_container_width=True)

        fig4 = go.Figure(go.Scatter(x=hist.t, y=hist.cumulative_regret, line={"color": "firebrick"}))
        fig4.update_layout(
            height=300,
            title="Cumulative Regret Over Time (lower is better)",
            xaxis_title="Visitor #",
            yaxis_title="Cumulative regret",
        )
        st.plotly_chart(fig4, use_container_width=True)

if "fixed_results" in st.session_state:
    st.download_button(
        "Download fixed A/B results (CSV)",
        st.session_state.fixed_results.to_csv(index=False),
        file_name="ab_fixed_results.csv",
        mime="text/csv",
    )
if "bandit_hist" in st.session_state:
    st.download_button(
        "Download bandit history (CSV)",
        st.session_state.bandit_hist.to_csv(index=False),
        file_name="bandit_history.csv",
        mime="text/csv",
    )
