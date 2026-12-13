"""Integration test (Dask vs pandas equivalence) and OWASP-driven security tests.

Security tests map to the OWASP checklist in SECURITY.md:
  A03 Injection  -> lakehouse SELECT-only guard, identifier validation
  A04 Insecure design / resource bounds -> input validation on recommender events,
                    lakehouse layer allow-list, parquet-partition discovery filter
  A08 Data integrity -> feature-store table-name validation (no arbitrary SQL names)
"""

import numpy as np
import pandas as pd
import pytest


def test_dask_matches_pandas_on_small_dataset(dist):
    data_dir, _ = dist.generate_partitioned_dataset(n_rows=20_000, n_partitions=4, seed=0)
    pandas_result, _ = dist.run_pandas_pipeline(data_dir)
    dask_result, _elapsed, n_partitions = dist.run_dask_pipeline(data_dir, n_workers=2)
    assert n_partitions == 4
    merged = pandas_result.merge(dask_result, on=["region", "category"], suffixes=("_pd", "_dk"))
    assert len(merged) == len(pandas_result) == 25
    assert np.allclose(merged.total_revenue_pd, merged.total_revenue_dk, rtol=1e-9)
    assert (merged.n_transactions_pd == merged.n_transactions_dk).all()


# --- A03: SQL injection (lakehouse query surface, incl. dashboard SQL box) -----


@pytest.fixture(scope="module")
def lake(lake_mod):
    return lake_mod.build_demo_lakehouse()


@pytest.mark.parametrize(
    "bad_sql",
    [
        "DELETE FROM x",
        "DROP TABLE x",
        "INSERT INTO x VALUES (1)",
        "UPDATE x SET a = 1",
        "SELECT 1; DROP TABLE x",
        "SELECT * FROM x; DELETE FROM y",
        "PRAGMA database_list",
        "",
    ],
)
def test_lakehouse_rejects_non_select_sql(lake, bad_sql):
    with pytest.raises(ValueError):
        lake.query(bad_sql)


def test_lakehouse_allows_legitimate_select(lake):
    out = lake.query(
        "SELECT region, COUNT(*) AS n FROM read_parquet('"
        + lake._table_path("silver", "cleaned_orders", 1)
        + "') GROUP BY region"
    )
    assert set(out.columns) == {"region", "n"}
    assert out.n.sum() > 0


# --- A03/A08: identifier & layer validation (no string-built SQL with raw names) -


def test_lakehouse_rejects_bad_layer_and_table(lake_mod, tmp_path):
    lh = lake_mod.Lakehouse(lake_dir=str(tmp_path / "lh"))
    df = pd.DataFrame({"a": [1]})
    with pytest.raises(ValueError):
        lh.write_table("platinum", "orders", df)
    with pytest.raises(ValueError):
        lh.write_table("silver", "orders; DROP TABLE x", df)
    with pytest.raises(ValueError):
        lh.write_table("silver", "../escape", df)


def test_feature_store_rejects_malicious_table_names(feature, tmp_path):
    store = feature.FeatureStore(db_path=str(tmp_path / "fs.db"))
    df = pd.DataFrame({"entity_id": [1], "event_timestamp": ["2024-01-01"], "value": [1.0]})
    with pytest.raises(ValueError):
        store.write_offline(df, "entity_id", "event_timestamp", ["value"], table_name="x; DROP TABLE y")
    labels = pd.DataFrame({"entity_id": [1], "event_timestamp": ["2024-01-02"]})
    with pytest.raises(ValueError):
        store.get_historical_features(labels, ["value"], table_name="features WHERE 1=1 --")


def test_lakehouse_tables_have_no_index_artifacts(lake):
    for layer, table in [("bronze", "raw_orders"), ("silver", "cleaned_orders"), ("gold", "daily_revenue_by_region")]:
        df = lake.read_table(layer, table)
        assert "__index_level_0__" not in df.columns, f"{layer}.{table} leaks an index column"


# --- A04: input validation bounds -------------------------------------------------


def test_recommender_rejects_out_of_range_events(recommender):
    mf = recommender.IncrementalMF(n_users=2, n_items=3, seed=0)
    bad_user = pd.DataFrame({"user_id": [99], "item_id": [0], "weight": [1]})
    bad_item = pd.DataFrame({"user_id": [0], "item_id": [-1], "weight": [1]})
    with pytest.raises(ValueError):
        mf.update_batch(bad_user)
    with pytest.raises(ValueError):
        mf.update_batch(bad_item)


def test_distributed_pipeline_ignores_non_parquet_files(dist, tmp_path):
    data_dir, _ = dist.generate_partitioned_dataset(n_rows=4_000, n_partitions=2, seed=0)
    (tmp_path / "notes.txt").write_text("not data")  # unrelated files in the dir must be skipped
    import os
    import shutil

    shutil.copy(tmp_path / "notes.txt", os.path.join(data_dir, "notes.txt"))
    result, _ = dist.run_pandas_pipeline(data_dir)
    assert result.n_transactions.sum() == 4_000
