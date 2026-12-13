"""
Feature Store — Consistent Train/Serve Feature Pipelines
------------------------------------------------------------
A minimal but functionally real feature store (Feast-inspired): feature
definitions are registered once, computed from raw event data, and stored
with point-in-time versioning in a local SQLite "offline store" for training
(point-in-time-correct joins to avoid label leakage) plus an in-memory
"online store" for low-latency serving — the two core feature-store guarantees:
(1) train/serve consistency, (2) point-in-time correctness.
"""

import os
import re
import sqlite3
import tempfile

import numpy as np
import pandas as pd

_TABLE_RE = re.compile(r"^[A-Za-z0-9_]+$")

DB_PATH = os.path.join(tempfile.gettempdir(), "feature_store_demo.db")


class FeatureStore:
    def __init__(self, db_path=DB_PATH):
        if os.path.exists(db_path):
            os.remove(db_path)
        self.conn = sqlite3.connect(db_path)
        self.online_store = {}  # entity_id -> {feature_name: (value, timestamp)}
        self.feature_registry = {}  # feature_name -> {"description": ..., "dtype": ...}

    def register_feature(self, name, description, dtype):
        self.feature_registry[name] = {"description": description, "dtype": dtype}

    def write_offline(self, df, entity_col, timestamp_col, feature_cols, table_name="features"):
        """Writes a feature dataframe (with entity + event timestamp) to the offline store."""
        if not _TABLE_RE.match(table_name):
            raise ValueError(f"invalid table name {table_name!r}")
        cols = [entity_col, timestamp_col, *feature_cols]
        df[cols].to_sql(table_name, self.conn, if_exists="append", index=False)

    def update_online(self, entity_id, features: dict, timestamp):
        """Updates the low-latency online store with the latest feature values."""
        if entity_id not in self.online_store:
            self.online_store[entity_id] = {}
        for name, value in features.items():
            self.online_store[entity_id][name] = (value, timestamp)

    def get_online_features(self, entity_id, feature_names):
        """Low-latency lookup, mimicking a Redis-backed online feature store."""
        result = {}
        for name in feature_names:
            if entity_id in self.online_store and name in self.online_store[entity_id]:
                result[name] = self.online_store[entity_id][name][0]
            else:
                result[name] = None
        return result

    def get_historical_features(
        self, entity_df, feature_cols, table_name="features", entity_col="entity_id", timestamp_col="event_timestamp"
    ):
        """
        Point-in-time-correct join: for each (entity, label_timestamp) row in entity_df,
        fetch the most recent feature values *as of that timestamp* (no future leakage).
        This is the critical guarantee a feature store provides for training data.
        """
        if not _TABLE_RE.match(table_name):
            raise ValueError(f"invalid table name {table_name!r}")
        feature_table = pd.read_sql(f"SELECT * FROM {table_name}", self.conn)
        feature_table[timestamp_col] = pd.to_datetime(feature_table[timestamp_col])
        entity_df = entity_df.copy()
        entity_df[timestamp_col] = pd.to_datetime(entity_df[timestamp_col])

        results = []
        for _, row in entity_df.iterrows():
            candidates = feature_table[
                (feature_table[entity_col] == row[entity_col]) & (feature_table[timestamp_col] <= row[timestamp_col])
            ]
            if len(candidates) == 0:
                feat_values = dict.fromkeys(feature_cols, np.nan)
            else:
                latest = candidates.sort_values(timestamp_col).iloc[-1]
                feat_values = {c: latest[c] for c in feature_cols}
            results.append({**row.to_dict(), **feat_values})

        return pd.DataFrame(results)


def generate_raw_events(n_entities=50, n_events_per_entity=20, seed=0):
    rng = np.random.default_rng(seed)
    rows = []
    for entity_id in range(n_entities):
        t0 = pd.Timestamp("2024-01-01") + pd.Timedelta(days=int(rng.integers(0, 30)))
        cumulative_spend = 0.0
        n_purchases = 0
        for e in range(n_events_per_entity):
            t = t0 + pd.Timedelta(hours=int(e * rng.integers(6, 48)))
            spend = rng.lognormal(3, 0.8)
            cumulative_spend += spend
            n_purchases += 1
            rows.append(
                {
                    "entity_id": entity_id,
                    "event_timestamp": t,
                    "avg_spend_7d": cumulative_spend / n_purchases,
                    "total_purchases": n_purchases,
                    "days_since_signup": (t - t0).days,
                }
            )
    return pd.DataFrame(rows)


def demo_pipeline():
    fs = FeatureStore()
    fs.register_feature("avg_spend_7d", "Rolling average spend", "float")
    fs.register_feature("total_purchases", "Cumulative purchase count", "int")
    fs.register_feature("days_since_signup", "Days since entity signup", "int")

    raw = generate_raw_events()
    fs.write_offline(raw, "entity_id", "event_timestamp", ["avg_spend_7d", "total_purchases", "days_since_signup"])

    # simulate online store updates (latest snapshot per entity, e.g. from a streaming job)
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

    # training: build point-in-time-correct feature set for a label dataframe
    rng = np.random.default_rng(1)
    # One random event per entity (version-proof replacement for the old
    # groupby.apply(..., include_groups=True) idiom removed in pandas 3):
    shuffled = raw.assign(_r=np.random.default_rng(1).random(len(raw))).sort_values("_r")
    label_events = shuffled.groupby("entity_id", group_keys=False).head(1).drop(columns="_r").reset_index(drop=True)
    label_events["label"] = rng.binomial(1, 0.3, len(label_events))

    training_df = fs.get_historical_features(
        label_events[["entity_id", "event_timestamp", "label"]],
        ["avg_spend_7d", "total_purchases", "days_since_signup"],
    )

    # serving: low-latency online lookup for a live entity
    sample_entity = 0
    online_features = fs.get_online_features(sample_entity, ["avg_spend_7d", "total_purchases", "days_since_signup"])

    return fs, raw, training_df, online_features, sample_entity


if __name__ == "__main__":
    fs, raw, training_df, online_features, sample_entity = demo_pipeline()
    print("Registered features:", list(fs.feature_registry.keys()))
    print("\nPoint-in-time training set (first 5 rows):")
    print(training_df.head())
    print(f"\nOnline (low-latency) features for entity {sample_entity}:")
    print(online_features)
