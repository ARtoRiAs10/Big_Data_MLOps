import os

import plotly.graph_objects as go
import streamlit as st
from distributed_processing import generate_partitioned_dataset, run_dask_pipeline, run_pandas_pipeline

st.set_page_config(page_title="Distributed Data Processing", layout="wide")
st.title("⚡ Distributed Data Processing Pipeline (Dask)")

st.markdown("""
Generates a large synthetic transaction dataset split across multiple Parquet partitions,
then processes it two ways: **single-threaded pandas** vs **Dask's distributed task-graph
engine** (a local multi-worker cluster here — the same API scales unchanged to a real
multi-machine Dask cluster).
""")

n_cores = os.cpu_count()
st.info(
    f"🖥️ This machine reports **{n_cores} CPU core(s)** available. Dask's speedup over "
    f"pandas scales with free cores — on a single-core machine, cluster/IPC overhead can "
    f"make Dask *slower* than plain pandas for small data; the benefit shows up on "
    f"multi-core machines and larger-than-RAM datasets."
)

with st.sidebar:
    st.header("Dataset Settings")
    n_rows = st.select_slider(
        "Total rows", options=[200_000, 500_000, 1_000_000, 2_000_000, 5_000_000], value=1_000_000
    )
    n_partitions = st.slider("Number of partitions", 2, 16, 8)
    n_workers = st.slider("Dask workers", 1, 8, min(4, n_cores) if n_cores else 4)
    seed = st.number_input("Random seed", value=0, step=1)
    run = st.button("▶ Generate Data & Run Both Pipelines", type="primary", use_container_width=True)

if "pandas_time" not in st.session_state or run:
    with st.spinner(f"Generating {n_rows:,} rows across {n_partitions} Parquet partitions..."):
        data_dir, n_rows_actual = generate_partitioned_dataset(n_rows=n_rows, n_partitions=n_partitions, seed=int(seed))
    with st.spinner("Running pandas (single-threaded) pipeline..."):
        pandas_result, pandas_time = run_pandas_pipeline(data_dir)
    with st.spinner(f"Running Dask pipeline ({n_workers} workers)..."):
        dask_result, dask_time, actual_partitions = run_dask_pipeline(data_dir, n_workers=n_workers)
    st.session_state.update(
        pandas_result=pandas_result,
        pandas_time=pandas_time,
        dask_result=dask_result,
        dask_time=dask_time,
        actual_partitions=actual_partitions,
        n_rows_actual=n_rows_actual,
    )

pandas_time = st.session_state.pandas_time
dask_time = st.session_state.dask_time
pandas_result = st.session_state.pandas_result
dask_result = st.session_state.dask_result

c1, c2, c3 = st.columns(3)
c1.metric("Rows Processed", f"{st.session_state.n_rows_actual:,}")
c2.metric("Pandas Time", f"{pandas_time:.2f}s")
c3.metric("Dask Time", f"{dask_time:.2f}s", f"{pandas_time / dask_time:.2f}x vs pandas")

fig = go.Figure(
    go.Bar(
        x=["Pandas (single-threaded)", f"Dask ({n_workers} workers)"],
        y=[pandas_time, dask_time],
        marker_color=["gray", "royalblue"],
    )
)
fig.update_layout(height=350, yaxis_title="Wall-clock time (seconds)", title="Pipeline Execution Time")
st.plotly_chart(fig, use_container_width=True)

st.subheader("📊 Aggregation Result (Revenue by Region x Category)")
st.dataframe(dask_result.head(15), use_container_width=True)

fig2 = go.Figure(
    go.Bar(
        x=dask_result.head(10).region + " / " + dask_result.head(10).category,
        y=dask_result.head(10).total_revenue,
        marker_color="seagreen",
    )
)
fig2.update_layout(
    height=400,
    xaxis_title="Region / Category",
    yaxis_title="Total Revenue",
    title="Top 10 Region x Category Combinations by Revenue",
)
st.plotly_chart(fig2, use_container_width=True)

st.download_button(
    "Download results (CSV)",
    pandas_result.to_csv(index=False),
    file_name="distributed_pandas_result.csv",
    mime="text/csv",
)
