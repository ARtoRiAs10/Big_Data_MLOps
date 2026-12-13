"""Unit tests for the core logic of all 7 projects (TDD-built against the
documented behaviour of each module; see tests/features/ for BDD form)."""

import numpy as np
import pandas as pd
import pytest

# --- A/B testing ---------------------------------------------------------------


def test_fixed_ab_test_shape_and_rates(ab):
    df = ab.simulate_fixed_ab_test(seed=0)
    assert len(df) == 30
    assert df.a_visitors.iloc[-1] == 3000
    assert df.b_rate.iloc[-1] > df.a_rate.iloc[-1]  # true B (0.12) > A (0.10)
    assert df.always_valid_p.between(0, 1).all()


def test_fixed_ab_test_no_difference_not_significant(ab):
    df = ab.simulate_fixed_ab_test(true_rate_a=0.10, true_rate_b=0.10, seed=0)
    assert not df.significant.any()


def test_bandit_allocates_most_traffic_to_best_arm(ab):
    _, pulls, _arm_names, regret = ab.simulate_thompson_sampling_bandit(seed=1)
    assert sum(pulls.values()) == 6000
    assert max(pulls, key=pulls.get) == "B"  # true rates (0.10, 0.12, 0.08)
    assert regret >= 0


def test_bandit_pulls_bounded_by_horizon(ab):
    _, pulls, _, _ = ab.simulate_thompson_sampling_bandit(n_total=100, seed=2)
    assert sum(pulls.values()) == 100


# --- Drift monitoring ------------------------------------------------------------


def test_psi_zero_for_identical_distributions(drift):
    rng = np.random.default_rng(0)
    x = rng.normal(0, 1, 2000)
    assert drift.compute_psi(x, x.copy()) == pytest.approx(0.0, abs=1e-9)


def test_psi_high_for_shifted_distribution(drift):
    rng = np.random.default_rng(0)
    ref = rng.normal(0, 1, 2000)
    prod = rng.normal(2, 1, 2000)
    assert drift.compute_psi(ref, prod) > 0.2


def test_psi_constant_feature_is_zero(drift):
    # Degenerate reference (all identical): guarded against duplicate breakpoints.
    assert drift.compute_psi(np.ones(500), np.ones(500) * 2) == 0.0


def test_drift_report_flags_shifted_and_clears_control_feature(drift):
    ref, prod = drift.generate_reference_and_production_data(seed=0, drift_severity=1.0)
    model = drift.train_reference_model(ref)
    report, _pred_drift, _, _ = drift.run_drift_monitoring(ref, prod, model)
    by_feature = report.set_index("feature")
    assert by_feature.loc["credit_score", "psi"] > 0.2
    assert by_feature.loc["debt_ratio", "severity"] == "LOW"
    assert not by_feature.loc["debt_ratio", "drift_detected"]


def test_drift_severity_zero_means_no_drift(drift):
    ref, prod = drift.generate_reference_and_production_data(seed=0, drift_severity=0.0)
    model = drift.train_reference_model(ref)
    report, _, _, _ = drift.run_drift_monitoring(ref, prod, model)
    assert not report.drift_detected.any()


# --- Feature store (point-in-time correctness) ------------------------------------


@pytest.fixture()
def feature_store(feature, tmp_path):
    store = feature.FeatureStore(db_path=str(tmp_path / "fs.db"))
    events = pd.DataFrame(
        {
            "entity_id": [7, 7, 7],
            "event_timestamp": pd.to_datetime(["2024-01-01", "2024-01-03", "2024-01-05"]),
            "avg_spend_7d": [10.0, 20.0, 30.0],
        }
    )
    store.write_offline(events, "entity_id", "event_timestamp", ["avg_spend_7d"])
    return store


def test_point_in_time_join_never_leaks_future(feature_store):
    labels = pd.DataFrame(
        {
            "entity_id": [7],
            "event_timestamp": pd.to_datetime(["2024-01-04"]),  # between event 2 and 3
            "label": [1],
        }
    )
    out = feature_store.get_historical_features(labels, ["avg_spend_7d"])
    assert out.avg_spend_7d.iloc[0] == 20.0  # latest AS OF 2024-01-04, not the future 30.0


def test_point_in_time_before_first_event_is_nan(feature_store):
    labels = pd.DataFrame(
        {
            "entity_id": [7],
            "event_timestamp": pd.to_datetime(["2023-12-31"]),
            "label": [0],
        }
    )
    out = feature_store.get_historical_features(labels, ["avg_spend_7d"])
    assert np.isnan(out.avg_spend_7d.iloc[0])


def test_online_store_roundtrip_and_missing(feature_store):
    feature_store.update_online(7, {"avg_spend_7d": 99.0}, pd.Timestamp("2024-01-06"))
    got = feature_store.get_online_features(7, ["avg_spend_7d", "never_registered"])
    assert got["avg_spend_7d"] == 99.0
    assert got["never_registered"] is None
    assert feature_store.get_online_features(404, ["avg_spend_7d"])["avg_spend_7d"] is None


def test_demo_pipeline_runs(feature):
    _, raw, training, online, _ = feature.demo_pipeline()
    assert len(raw) == 50 * 20
    assert len(training) == 50  # one sampled label event per entity
    assert training.avg_spend_7d.notna().all()
    assert online["avg_spend_7d"] is not None


# --- Lakehouse -------------------------------------------------------------------


@pytest.fixture(scope="module")
def lake(lake_mod):
    return lake_mod.build_demo_lakehouse()


def test_lakehouse_layers_and_cleaning(lake):
    silver = lake.read_table("silver", "cleaned_orders", version=1)
    assert "__index_level_0__" not in silver.columns
    assert silver.region.notna().all()
    assert silver.order_id.is_unique


def test_lakehouse_time_travel_versions(lake):
    v1 = lake.read_table("silver", "cleaned_orders", version=1)
    v2 = lake.read_table("silver", "cleaned_orders", version=2)  # schema evolution
    v_latest = lake.read_table("silver", "cleaned_orders")
    assert "discount_applied" not in v1.columns
    assert "discount_applied" in v2.columns
    assert len(v_latest) == len(v2)


def test_lakehouse_lineage_and_gold_totals(lake):
    edges = lake.get_lineage_graph()
    pairs = set(zip(edges["from"], edges["to"], strict=False))
    assert ("bronze.raw_orders", "silver.cleaned_orders") in pairs
    assert ("silver.cleaned_orders", "gold.daily_revenue_by_region") in pairs
    gold = lake.read_table("gold", "daily_revenue_by_region")
    silver = lake.read_table("silver", "cleaned_orders", version=1)
    assert gold.total_revenue.sum() == pytest.approx(silver.amount.sum(), rel=1e-9)


# --- Recommender -------------------------------------------------------------------


def test_event_stream_shapes_and_weights(recommender):
    items = recommender.generate_catalog(n_items=10, seed=0)
    events, users = recommender.generate_event_stream(items, n_users=5, n_events=200, seed=1)
    assert len(events) == 200 and len(users) == 5
    assert set(events.weight) <= {1, 3, 5}
    assert events.item_id.between(0, 9).all()


def test_recommend_excludes_seen_and_respects_n(recommender):
    mf = recommender.IncrementalMF(n_users=3, n_items=10, seed=0)
    top, _ = mf.recommend(0, n=3, exclude_items={1, 2, 3})
    assert len(top) == 3 and not ({1, 2, 3} & set(top.tolist()))


def test_streaming_simulation_quality_improves(recommender):
    hist, _model, _items, _users, _events = recommender.run_streaming_simulation(
        n_users=10, n_items=20, n_events=1500, batch_size=50, seed=0
    )
    assert len(hist) == 30
    assert hist.rolling_hit_rate.between(0, 1).all()
    # Rank correlation with true affinity should be higher after learning than at batch 0.
    assert hist.rolling_rank_corr.iloc[-1] > hist.rank_correlation.iloc[0]


# --- MLOps pipeline -------------------------------------------------------------


def test_daily_batch_shape_and_labels(mlops):
    df = mlops.generate_daily_batch(day=3, n_samples=100)
    assert df.shape == (100, 7)
    assert set(df.target.unique()) <= {0, 1}


def test_cicd_simulation_gates_and_history(mlops):
    hist = mlops.run_cicd_simulation(n_days=2)
    assert list(hist.day) == [0, 1]
    assert hist.candidate_auc.between(0, 1).all()
    # Day 0 has no production model yet: promoted only if it passes the gate.
    day0 = hist.iloc[0]
    assert bool(day0.promoted) <= bool(day0.candidate_auc >= 0.80)


# --- Distributed processing (pandas path; dask covered by integration test) ------


def test_distributed_pandas_pipeline_totals(dist, tmp_path):
    data_dir, _n_rows = dist.generate_partitioned_dataset(n_rows=20_000, n_partitions=4, seed=0)
    result, elapsed = dist.run_pandas_pipeline(data_dir)
    assert elapsed > 0
    assert result.n_transactions.sum() == 20_000
    assert set(result.region) == {"north", "south", "east", "west", "central"}
    assert result.total_revenue.is_monotonic_decreasing
