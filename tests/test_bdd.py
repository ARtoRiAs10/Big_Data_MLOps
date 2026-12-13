"""BDD step definitions (pytest-bdd) for tests/features/*.feature.

Each scenario drives the same public APIs the unit tests cover, expressed
as behaviour: given/when/then at the feature level rather than asserting
implementation details.
"""

import numpy as np
import pandas as pd
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

scenarios("features/ab_testing.feature")
scenarios("features/drift_monitoring.feature")
scenarios("features/feature_store.feature")
scenarios("features/lakehouse.feature")
scenarios("features/mlops_pipeline.feature")
scenarios("features/recommender.feature")
scenarios("features/distributed_processing.feature")
scenarios("features/security.feature")


@pytest.fixture()
def ctx():
    return {}


# --- A/B testing ---------------------------------------------------------------


@given("the fixed AB test simulator with true rates 0.10 and 0.12")
def _(ctx):
    ctx["true_a"], ctx["true_b"] = 0.10, 0.12


@when("I run the 30-day fixed split experiment", target_fixture="fixed_df")
def _(ab, ctx):
    return ab.simulate_fixed_ab_test(true_rate_a=ctx["true_a"], true_rate_b=ctx["true_b"], seed=0)


@then("variant B's cumulative rate exceeds variant A's")
def _(fixed_df):
    assert fixed_df.b_rate.iloc[-1] > fixed_df.a_rate.iloc[-1]


@then("every always-valid p-value is between 0 and 1")
def _(fixed_df):
    assert fixed_df.always_valid_p.between(0, 1).all()


@given("the Thompson sampling bandit with true rates 0.10, 0.12 and 0.08")
def _(ctx):
    ctx["rates"] = (0.10, 0.12, 0.08)


@when("I run the bandit for 6000 arrivals", target_fixture="bandit_out")
def _(ab, ctx):
    return ab.simulate_thompson_sampling_bandit(true_rates=ctx["rates"], n_total=6000, seed=1)


@then("arm B received the most pulls")
def _(bandit_out):
    _, pulls, _, _ = bandit_out
    assert max(pulls, key=pulls.get) == "B"


@then("total pulls equal the number of arrivals")
def _(bandit_out):
    _, pulls, _, _ = bandit_out
    assert sum(pulls.values()) == 6000


# --- Drift monitoring ------------------------------------------------------------


@given(parsers.parse("reference and production data with drift severity {severity}"))
def _(ctx, drift, severity):
    ctx["ref"], ctx["prod"] = drift.generate_reference_and_production_data(seed=0, drift_severity=float(severity))
    ctx["model"] = drift.train_reference_model(ctx["ref"])


@when("I run the drift monitor against a model trained on the reference", target_fixture="drift_out")
def _(ctx, drift):
    return drift.run_drift_monitoring(ctx["ref"], ctx["prod"], ctx["model"])


@then("credit_score is flagged as drifted with PSI above 0.2")
def _(drift_out):
    report = drift_out[0].set_index("feature")
    assert report.loc["credit_score", "psi"] > 0.2
    assert bool(report.loc["credit_score", "drift_detected"])


@then("debt_ratio shows LOW severity and no drift alert")
def _(drift_out):
    report = drift_out[0].set_index("feature")
    assert report.loc["debt_ratio", "severity"] == "LOW"
    assert not report.loc["debt_ratio", "drift_detected"]


@then("no feature is flagged as drifted")
def _(drift_out):
    assert not drift_out[0].drift_detected.any()


# --- Feature store -----------------------------------------------------------------


@given("a feature store with entity 7 events worth 10, 20 and 30 over time")
def _(ctx, feature, tmp_path):
    store = feature.FeatureStore(db_path=str(tmp_path / "fs.db"))
    events = pd.DataFrame(
        {
            "entity_id": [7, 7, 7],
            "event_timestamp": pd.to_datetime(["2024-01-01", "2024-01-03", "2024-01-05"]),
            "avg_spend_7d": [10.0, 20.0, 30.0],
        }
    )
    store.write_offline(events, "entity_id", "event_timestamp", ["avg_spend_7d"])
    ctx["store"] = store


@when("I request historical features as of the middle event time", target_fixture="hist_out")
def _(ctx):
    labels = pd.DataFrame({"entity_id": [7], "event_timestamp": pd.to_datetime(["2024-01-04"]), "label": [1]})
    return ctx["store"].get_historical_features(labels, ["avg_spend_7d"])


@then("the joined value is the latest value not after that time")
def _(hist_out):
    assert hist_out.avg_spend_7d.iloc[0] == 20.0


@then("it is never the future value")
def _(hist_out):
    assert hist_out.avg_spend_7d.iloc[0] != 30.0


@given("an online store updated for entity 7")
def _(ctx, feature, tmp_path):
    store = feature.FeatureStore(db_path=str(tmp_path / "fs2.db"))
    store.update_online(7, {"avg_spend_7d": 42.0}, pd.Timestamp("2024-01-06"))
    ctx["store"] = store


@when("I request online features for entity 7 and an unknown entity", target_fixture="online_out")
def _(ctx):
    known = ctx["store"].get_online_features(7, ["avg_spend_7d"])
    unknown = ctx["store"].get_online_features(999, ["avg_spend_7d"])
    return known, unknown


@then("the known entity returns its stored value")
def _(online_out):
    assert online_out[0]["avg_spend_7d"] == 42.0


@then("the unknown entity returns null")
def _(online_out):
    assert online_out[1]["avg_spend_7d"] is None


# --- Lakehouse -----------------------------------------------------------------------


@given("a built demo lakehouse")
def _(ctx, lake_mod):
    ctx["lh"] = lake_mod.build_demo_lakehouse()


@given("a built demo lakehouse with two silver versions")
def _(ctx, lake_mod):
    ctx["lh"] = lake_mod.build_demo_lakehouse()


@when("I read the silver cleaned_orders table", target_fixture="silver1")
def _(ctx):
    return ctx["lh"].read_table("silver", "cleaned_orders", version=1)


@then("it has no null regions and unique order ids")
def _(silver1):
    assert silver1.region.notna().all()
    assert silver1.order_id.is_unique


@then("the gold total revenue equals the silver amount sum")
def _(ctx, silver1):
    gold = ctx["lh"].read_table("gold", "daily_revenue_by_region")
    assert gold.total_revenue.sum() == pytest.approx(silver1.amount.sum(), rel=1e-9)


@when("I read version 1 and version 2 of cleaned_orders", target_fixture="versions")
def _(ctx):
    return (
        ctx["lh"].read_table("silver", "cleaned_orders", version=1),
        ctx["lh"].read_table("silver", "cleaned_orders", version=2),
    )


@then("version 1 lacks the discount_applied column")
def _(versions):
    assert "discount_applied" not in versions[0].columns


@then("version 2 has the discount_applied column")
def _(versions):
    assert "discount_applied" in versions[1].columns


@when("I get the lineage graph", target_fixture="edges")
def _(ctx):
    g = ctx["lh"].get_lineage_graph()
    return set(zip(g["from"], g["to"], strict=False))


@then("bronze.raw_orders feeds silver.cleaned_orders")
def _(edges):
    assert ("bronze.raw_orders", "silver.cleaned_orders") in edges


@then("silver.cleaned_orders feeds gold.daily_revenue_by_region")
def _(edges):
    assert ("silver.cleaned_orders", "gold.daily_revenue_by_region") in edges


# --- MLOps pipeline ---------------------------------------------------------------------


@given("the CICD simulation with quality gate AUC 0.99")
def _(ctx):
    ctx["gate"] = 0.99


@when("I run it for 2 days", target_fixture="hist2")
def _(ctx, mlops):
    return mlops.run_cicd_simulation(n_days=2, quality_gate_auc=ctx["gate"])


@then("no day is promoted")
def _(hist2):
    assert not hist2.promoted.any()


@then("every decision is a rejection")
def _(hist2):
    assert hist2.decision.str.startswith("REJECTED").all()


@given("day 3 of the batch generator")
def _(ctx):
    ctx["day"] = 3


@when("I generate a batch of 100 samples", target_fixture="batch")
def _(ctx, mlops):
    return mlops.generate_daily_batch(day=ctx["day"], n_samples=100)


@then("it has 6 feature columns plus a binary target")
def _(batch):
    assert batch.shape == (100, 7)
    assert set(batch.target.unique()) <= {0, 1}


# --- Recommender -------------------------------------------------------------------------


@given("a streaming simulation with 10 users and 20 items")
def _(ctx):
    ctx["cfg"] = {"n_users": 10, "n_items": 20, "n_events": 1500, "batch_size": 50, "seed": 0}


@when("I process events in micro-batches", target_fixture="stream_out")
def _(ctx, recommender):
    return recommender.run_streaming_simulation(**ctx["cfg"])


@then("the final rolling rank correlation exceeds the first batch correlation")
def _(stream_out):
    hist = stream_out[0]
    assert hist.rolling_rank_corr.iloc[-1] > hist.rank_correlation.iloc[0]


@then("hit rates stay between 0 and 1")
def _(stream_out):
    assert stream_out[0].rolling_hit_rate.between(0, 1).all()


@given("an incremental matrix factorization model")
def _(ctx, recommender):
    ctx["mf"] = recommender.IncrementalMF(n_users=3, n_items=10, seed=0)


@when("I recommend 3 items excluding items 1, 2 and 3 for user 0", target_fixture="recs")
def _(ctx):
    return ctx["mf"].recommend(0, n=3, exclude_items={1, 2, 3})[0]


@then("exactly 3 items are returned")
def _(recs):
    assert len(recs) == 3


@then("none of the excluded items appear")
def _(recs):
    assert not ({1, 2, 3} & set(recs.tolist()))


# --- Distributed ---------------------------------------------------------------------------


@given("a generated dataset of 20000 rows in 4 partitions")
def _(ctx, dist):
    ctx["data_dir"], _ = dist.generate_partitioned_dataset(n_rows=20_000, n_partitions=4, seed=0)


@when("I run the pandas pipeline", target_fixture="dist_pd")
def _(ctx, dist):
    return dist.run_pandas_pipeline(ctx["data_dir"])[0]


@then("transaction counts sum to 20000")
def _(dist_pd):
    assert dist_pd.n_transactions.sum() == 20_000


@then("revenue is sorted descending")
def _(dist_pd):
    assert dist_pd.total_revenue.is_monotonic_decreasing


@when("I run both the pandas and Dask pipelines", target_fixture="both_pipes")
def _(ctx, dist):
    pd_result, _ = dist.run_pandas_pipeline(ctx["data_dir"])
    dk_result, _, _ = dist.run_dask_pipeline(ctx["data_dir"], n_workers=2)
    return pd_result, dk_result


@then("regional revenue totals agree for every group")
def _(both_pipes):
    pd_result, dk_result = both_pipes
    merged = pd_result.merge(dk_result, on=["region", "category"], suffixes=("_pd", "_dk"))
    assert len(merged) == len(pd_result)
    assert np.allclose(merged.total_revenue_pd, merged.total_revenue_dk, rtol=1e-9)


# --- Security (OWASP) ------------------------------------------------------------------------


@when("I submit a DELETE statement to the query API")
def _(ctx):
    with pytest.raises(ValueError):
        ctx["lh"].query("DELETE FROM cleaned_orders")


@then("the query is rejected before execution")
def _(ctx):
    pass  # the ValueError above is the assertion (no statement reached DuckDB)


@given("a feature store backed by a temporary database")
def _(ctx, feature, tmp_path):
    ctx["fs"] = feature.FeatureStore(db_path=str(tmp_path / "sec.db"))
    ctx["feature_mod"] = feature


@when("I write features to a table named with an injected statement")
def _(ctx):
    df = pd.DataFrame({"entity_id": [1], "event_timestamp": ["2024-01-01"], "value": [1.0]})
    with pytest.raises(ValueError):
        ctx["fs"].write_offline(df, "entity_id", "event_timestamp", ["value"], table_name="x; DROP TABLE features")


@then("the write is rejected with a validation error")
def _(ctx):
    assert "fs" in ctx  # rejection raised in the When step
