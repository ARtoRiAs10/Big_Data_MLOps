import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from lakehouse import build_demo_lakehouse

st.set_page_config(page_title="Data Lakehouse", layout="wide")
st.title("🏞️ Data Lakehouse — Governance & Lineage Tracking")

st.markdown("""
A mini lakehouse (Delta Lake/Iceberg-inspired) on local Parquet files queried with
**DuckDB** — a real SQL engine that queries Parquet directly (the core lakehouse idea:
SQL on open table formats, no separate database load step). Implements the **Bronze →
Silver → Gold medallion architecture**, a **schema registry**, **commit/version log**
(time travel), and **data lineage** tracking.
""")

if "lh" not in st.session_state or st.sidebar.button("▶ Rebuild Lakehouse", type="primary", use_container_width=True):
    with st.spinner("Ingesting bronze data, cleaning to silver, aggregating to gold..."):
        st.session_state.lh = build_demo_lakehouse()

lh = st.session_state.lh

c1, c2, c3, c4 = st.columns(4)
c1.metric("Tables", len({(c["layer"], c["table"]) for c in lh.commit_log}))
c2.metric("Total Versions (commits)", len(lh.commit_log))
c3.metric("Schema Registrations", len(lh.schema_registry))
c4.metric("Lineage Edges", len(lh.get_lineage_graph()))

st.subheader("🥉🥈🥇 Medallion Architecture — Bronze / Silver / Gold")
layer_tabs = st.tabs(["🥉 Bronze (raw)", "🥈 Silver (cleaned)", "🥇 Gold (business-ready)"])
layers = ["bronze", "silver", "gold"]
tables_by_layer = {
    layer_name: sorted({c["table"] for c in lh.commit_log if c["layer"] == layer_name}) for layer_name in layers
}

for tab, layer in zip(layer_tabs, layers, strict=False):
    with tab:
        for table_name in tables_by_layer[layer]:
            versions = [c for c in lh.commit_log if c["layer"] == layer and c["table"] == table_name]
            latest_version = max(v["version"] for v in versions)
            st.markdown(
                f"**`{layer}.{table_name}`** — {len(versions)} version(s), latest has {versions[-1]['n_rows']:,} rows"
            )
            df_preview = lh.read_table(layer, table_name, version=latest_version)
            st.dataframe(df_preview.head(10), use_container_width=True)

st.subheader("📜 Commit Log (Version History)")

commit_df = pd.DataFrame(lh.commit_log)[["layer", "table", "version", "n_rows", "description", "timestamp"]]
st.dataframe(commit_df, use_container_width=True)

st.subheader("🕰️ Time Travel — Compare Table Versions")
versioned_tables = sorted(
    {
        (c["layer"], c["table"])
        for c in lh.commit_log
        if len([x for x in lh.commit_log if x["layer"] == c["layer"] and x["table"] == c["table"]]) > 1
    }
)
if versioned_tables:
    layer_pick, table_pick = st.selectbox(
        "Pick a table with multiple versions", options=versioned_tables, format_func=lambda x: f"{x[0]}.{x[1]}"
    )
    versions_available = sorted(
        {c["version"] for c in lh.commit_log if c["layer"] == layer_pick and c["table"] == table_pick}
    )
    v1, v2 = st.columns(2)
    version_a = v1.selectbox("Version A", versions_available, index=0)
    version_b = v2.selectbox("Version B", versions_available, index=len(versions_available) - 1)
    df_a = lh.read_table(layer_pick, table_pick, version=version_a)
    df_b = lh.read_table(layer_pick, table_pick, version=version_b)
    cols_a, cols_b = set(df_a.columns), set(df_b.columns)
    st.write(f"**v{version_a} columns:** {sorted(cols_a)}")
    st.write(f"**v{version_b} columns:** {sorted(cols_b)}")
    if cols_a != cols_b:
        st.warning(f"⚠️ Schema evolution detected — new columns in v{version_b}: {sorted(cols_b - cols_a)}")
else:
    st.info("No tables with multiple versions in this run.")

st.subheader("🔗 Data Lineage Graph")
lineage_df = lh.get_lineage_graph()
fig = go.Figure()
layer_order = {"bronze": 0, "silver": 1, "gold": 2}
node_x, node_y, node_labels = [], [], []
all_nodes = sorted(set(lineage_df["from"]).union(set(lineage_df["to"])))
for node in all_nodes:
    layer = node.split(".")[0]
    node_x.append(layer_order.get(layer, 0))
    node_y.append(hash(node) % 100 / 100)
    node_labels.append(node)

for _, row in lineage_df.iterrows():
    x0, y0 = node_x[all_nodes.index(row["from"])], node_y[all_nodes.index(row["from"])]
    x1, y1 = node_x[all_nodes.index(row["to"])], node_y[all_nodes.index(row["to"])]
    fig.add_trace(go.Scatter(x=[x0, x1], y=[y0, y1], mode="lines", line={"color": "gray"}, showlegend=False))
fig.add_trace(
    go.Scatter(
        x=node_x,
        y=node_y,
        mode="markers+text",
        text=node_labels,
        textposition="top center",
        marker={
            "size": 20,
            "color": ["#cd7f32" if "bronze" in n else "#c0c0c0" if "silver" in n else "#ffd700" for n in all_nodes],
        },
    )
)
fig.update_layout(
    height=400,
    xaxis={"tickvals": [0, 1, 2], "ticktext": ["Bronze", "Silver", "Gold"], "title": "Layer"},
    yaxis={"visible": False},
    title="Table Lineage: Bronze → Silver → Gold",
)
st.plotly_chart(fig, use_container_width=True)

st.subheader("💻 Run SQL Directly on the Lakehouse (DuckDB)")
default_query = f"""SELECT region, SUM(total_revenue) as revenue, SUM(n_orders) as orders
FROM read_parquet('{lh._table_path("gold", "daily_revenue_by_region", 1)}')
GROUP BY region ORDER BY revenue DESC"""
sql_input = st.text_area("SQL query", value=default_query, height=120)
if st.button("▶ Run Query"):
    try:
        result = lh.query(sql_input)
        st.dataframe(result, use_container_width=True)
    except Exception as e:
        st.error(f"Query error: {e}")

st.download_button(
    "Download results (CSV)", commit_df.to_csv(index=False), file_name="lakehouse_commit_log.csv", mime="text/csv"
)
