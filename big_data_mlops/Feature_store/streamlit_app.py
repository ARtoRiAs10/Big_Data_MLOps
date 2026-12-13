import streamlit as st
from feature_store import FeatureStore, generate_raw_events

st.set_page_config(page_title="Feature Store", layout="wide")
st.title("🗃️ Feature Store — Consistent Train/Serve Pipelines")

st.markdown("""
A minimal Feast-inspired feature store with the two core guarantees production feature
stores provide: **(1) point-in-time correctness** for training data (no future leakage —
each label row only sees feature values that existed *at that time*), and
**(2) train/serve consistency** via a shared offline (SQLite) + online (in-memory) store.
""")

with st.sidebar:
    st.header("Settings")
    n_entities = st.slider("Number of entities (e.g. customers)", 10, 200, 50, 10)
    n_events = st.slider("Events per entity", 5, 50, 20, 5)
    seed = st.number_input("Random seed", value=0, step=1)
    run = st.button("▶ Build Feature Store", type="primary", use_container_width=True)

if "training_df" not in st.session_state or run:
    with st.spinner("Registering features, writing offline store, building point-in-time training set..."):
        fs = FeatureStore()
        fs.register_feature("avg_spend_7d", "Rolling average spend", "float")
        fs.register_feature("total_purchases", "Cumulative purchase count", "int")
        fs.register_feature("days_since_signup", "Days since entity signup", "int")

        raw = generate_raw_events(n_entities=n_entities, n_events_per_entity=n_events, seed=int(seed))
        fs.write_offline(raw, "entity_id", "event_timestamp", ["avg_spend_7d", "total_purchases", "days_since_signup"])

        latest_per_entity = raw.sort_values("event_timestamp").groupby("entity_id").tail(1)
        for _, row in latest_per_entity.iterrows():
            fs.update_online(
                row.entity_id,
                {
                    "avg_spend_7d": row.avg_spend_7d,
                    "total_purchases": row.total_purchases,
                    "days_since_signup": row.days_since_signup,
                },
                row.event_timestamp,
            )

        import numpy as np

        rng = np.random.default_rng(1)
        shuffled = raw.assign(_r=np.random.default_rng(1).random(len(raw))).sort_values("_r")
        label_events = shuffled.groupby("entity_id", group_keys=False).head(1).drop(columns="_r").reset_index(drop=True)
        label_events["label"] = rng.binomial(1, 0.3, len(label_events))

        training_df = fs.get_historical_features(
            label_events[["entity_id", "event_timestamp", "label"]],
            ["avg_spend_7d", "total_purchases", "days_since_signup"],
        )

        st.session_state.update(fs=fs, raw=raw, training_df=training_df)

fs, raw, training_df = st.session_state.fs, st.session_state.raw, st.session_state.training_df

c1, c2, c3 = st.columns(3)
c1.metric("Registered Features", len(fs.feature_registry))
c2.metric("Raw Events (offline store)", len(raw))
c3.metric("Entities in Online Store", len(fs.online_store))

st.subheader("📖 Feature Registry")
st.table({name: meta["description"] + f"  ({meta['dtype']})" for name, meta in fs.feature_registry.items()})

st.subheader("🎓 Point-in-Time Training Set")
st.markdown("Each row's features are the values **as of that row's timestamp** — no leakage from future events.")
st.dataframe(training_df, use_container_width=True)

st.subheader("⚡ Live Online Feature Lookup")
entity_pick = st.selectbox("Pick an entity to query the online store", options=sorted(fs.online_store.keys()))
online_feats = fs.get_online_features(entity_pick, ["avg_spend_7d", "total_purchases", "days_since_signup"])
c1, c2, c3 = st.columns(3)
c1.metric("avg_spend_7d", f"{online_feats['avg_spend_7d']:.2f}")
c2.metric("total_purchases", online_feats["total_purchases"])
c3.metric("days_since_signup", online_feats["days_since_signup"])

with st.expander("Raw event log for this entity (offline store)"):
    st.dataframe(raw[raw.entity_id == entity_pick].sort_values("event_timestamp"), use_container_width=True)

st.caption(
    "The online-store values above match the *latest* row in the offline log for this entity — "
    "demonstrating train/serve consistency: the same feature definitions produce both."
)

st.download_button(
    "Download results (CSV)", training_df.to_csv(index=False), file_name="training_features.csv", mime="text/csv"
)
