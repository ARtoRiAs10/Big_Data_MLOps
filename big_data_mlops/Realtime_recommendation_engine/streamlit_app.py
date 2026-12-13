import plotly.graph_objects as go
import streamlit as st
from recommender import run_streaming_simulation

st.set_page_config(page_title="Real-Time Recommendation Engine", layout="wide")
st.title("🛒 Real-Time Recommendation Engine (Simulated Kafka + Spark Streaming)")

st.markdown("""
Simulates the architecture of a **Kafka + Spark Structured Streaming** recommendation
pipeline: user interaction events stream in and get buffered into **micro-batches**
(Spark Streaming's core model), which incrementally update **matrix-factorization**
latent factors — so recommendation quality improves live as more events arrive.
""")

with st.sidebar:
    st.header("Stream Settings")
    n_users = st.slider("Number of users", 5, 60, 25, 5)
    n_items = st.slider("Catalog size (items)", 10, 100, 40, 10)
    n_events = st.slider("Total streamed events", 500, 8000, 3000, 500)
    batch_size = st.slider("Micro-batch size (events)", 10, 200, 50, 10)
    seed = st.number_input("Random seed", value=0, step=1)
    run = st.button("▶ Stream Events & Train", type="primary", use_container_width=True)

if "hist_df" not in st.session_state or run:
    with st.spinner("Streaming events through micro-batches, updating latent factors..."):
        hist_df, model, items, users, events = run_streaming_simulation(
            n_users=n_users, n_items=n_items, n_events=n_events, batch_size=batch_size, seed=int(seed)
        )
        st.session_state.update(hist_df=hist_df, model=model, items=items, users=users, events=events)

hist_df = st.session_state.hist_df
model = st.session_state.model
items = st.session_state["items"]  # bracket access: .items would resolve to dict.items method
events = st.session_state.events

c1, c2, c3 = st.columns(3)
c1.metric("Micro-batches Processed", len(hist_df))
c2.metric("Events Streamed", int(hist_df.events_processed.iloc[-1]))
c3.metric("Final Rank Correlation (rec. quality)", f"{hist_df.rolling_rank_corr.iloc[-1]:.3f}")

fig = go.Figure()
fig.add_trace(
    go.Scatter(
        x=hist_df.events_processed,
        y=hist_df.rank_correlation,
        name="Per-batch quality",
        mode="markers",
        marker={"color": "lightsteelblue", "size": 5},
    )
)
fig.add_trace(
    go.Scatter(
        x=hist_df.events_processed,
        y=hist_df.rolling_rank_corr,
        name="Rolling avg (10 batches)",
        line={"color": "royalblue", "width": 3},
    )
)
fig.update_layout(
    height=450,
    xaxis_title="Events processed (streaming progress)",
    yaxis_title="Rank correlation vs true user affinity",
    title="Recommendation Quality Improving in Real Time as Events Stream In",
)
st.plotly_chart(fig, use_container_width=True)

st.subheader("🎯 Live Recommendations for a Sample User")
user_pick = st.selectbox("Pick a user to inspect", options=list(range(len(st.session_state.users))))
rec_items, rec_scores = model.recommend(user_pick, n=8)
rec_df = items.loc[rec_items, ["item_id", "category"]].copy()
rec_df["predicted_affinity_score"] = rec_scores
st.dataframe(rec_df, use_container_width=True)

with st.expander("Raw event stream sample"):
    st.dataframe(events.head(200), use_container_width=True)

st.caption(
    "In production, the event source would be a Kafka topic and micro-batch consumption "
    "would run under Spark Structured Streaming's trigger interval, instead of the in-process "
    "Python queue used here for a self-contained demo."
)

st.download_button(
    "Download results (CSV)", hist_df.to_csv(index=False), file_name="recommender_history.csv", mime="text/csv"
)
