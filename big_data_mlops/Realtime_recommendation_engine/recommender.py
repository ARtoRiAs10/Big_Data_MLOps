"""
Real-Time Recommendation Engine (Simulated Streaming Pipeline)
------------------------------------------------------------------
Simulates the architecture of a Kafka + Spark Streaming recommendation
pipeline using an in-process event queue and incremental matrix-factorization
style collaborative filtering: user interaction events stream in, get
buffered into micro-batches (mimicking Spark Streaming's micro-batch model),
and incrementally update user/item latent factors so recommendations improve
in real time as new events arrive.

In production this micro-batch queue would be Kafka topics consumed by Spark
Structured Streaming; here a Python queue + generator plays that role so the
core recommendation logic can run and be inspected without a cluster.
"""

import numpy as np
import pandas as pd


def generate_catalog(n_items=40, seed=0):
    rng = np.random.default_rng(seed)
    categories = ["electronics", "books", "home", "sports", "fashion"]
    items = pd.DataFrame(
        {
            "item_id": range(n_items),
            "category": rng.choice(categories, n_items),
            "true_factor": [rng.normal(0, 1, 8) for _ in range(n_items)],
        }
    )
    return items


def generate_event_stream(items, n_users=25, n_events=3000, seed=1):
    rng = np.random.default_rng(seed)
    users = pd.DataFrame(
        {
            "user_id": range(n_users),
            "true_factor": [rng.normal(0, 1, 8) for _ in range(n_users)],
        }
    )

    events = []
    for i in range(n_events):
        user_id = rng.integers(0, n_users)
        u_factor = users.loc[user_id, "true_factor"]
        scores = items["true_factor"].apply(lambda f, u=u_factor: np.dot(u, f))
        probs = np.exp(scores - scores.max())
        probs /= probs.sum()
        item_id = rng.choice(items.item_id, p=probs)
        event_type = rng.choice(["view", "click", "purchase"], p=[0.6, 0.3, 0.1])
        weight = {"view": 1, "click": 3, "purchase": 5}[str(event_type)]
        events.append(
            {"event_id": i, "user_id": user_id, "item_id": item_id, "event_type": event_type, "weight": weight}
        )
    return pd.DataFrame(events), users


class IncrementalMF:
    """Incremental matrix factorization updated per micro-batch (SGD on implicit feedback)."""

    def __init__(self, n_users, n_items, n_factors=8, lr=0.04, reg=0.02, seed=0):
        rng = np.random.default_rng(seed)
        self.U = rng.normal(0, 0.1, (n_users, n_factors))
        self.V = rng.normal(0, 0.1, (n_items, n_factors))
        self.lr, self.reg = lr, reg

    def update_batch(self, batch_events):
        for _, row in batch_events.iterrows():
            u, i, w = int(row.user_id), int(row.item_id), row.weight
            if not (0 <= u < self.U.shape[0] and 0 <= i < self.V.shape[0]):
                raise ValueError(f"event references unknown user/item: user={u}, item={i}")
            pred = self.U[u] @ self.V[i]
            error = w - pred
            u_vec, i_vec = self.U[u].copy(), self.V[i].copy()
            self.U[u] += self.lr * (error * i_vec - self.reg * u_vec)
            self.V[i] += self.lr * (error * u_vec - self.reg * i_vec)

    def recommend(self, user_id, n=5, exclude_items=None):
        scores = self.U[user_id] @ self.V.T
        if exclude_items:
            scores = scores.copy()
            scores[list(exclude_items)] = -np.inf
        top_items = np.argsort(-scores)[:n]
        return top_items, scores[top_items]


def run_streaming_simulation(n_users=25, n_items=40, n_events=3000, batch_size=50, seed=0):
    items = generate_catalog(n_items=n_items, seed=seed)
    events, users = generate_event_stream(items, n_users=n_users, n_events=n_events, seed=seed + 1)

    model = IncrementalMF(n_users, n_items, seed=seed)

    history = []
    seen_items: dict[int, set[int]] = {u: set() for u in range(n_users)}

    n_batches = len(events) // batch_size
    for b in range(n_batches):
        batch = events.iloc[b * batch_size : (b + 1) * batch_size]
        model.update_batch(batch)

        for _, row in batch.iterrows():
            seen_items[int(row.user_id)].add(int(row.item_id))

        # evaluate: for a sample user, how well does the model's full item ranking correlate
        # with their true underlying affinity ranking (Spearman-style rank correlation)?
        sample_user = 0
        u_factor = users.loc[sample_user, "true_factor"]
        true_scores = items["true_factor"].apply(lambda f, u=u_factor: np.dot(u, f)).values
        pred_scores = model.U[sample_user] @ model.V.T

        true_rank = pd.Series(true_scores).rank().values
        pred_rank = pd.Series(pred_scores).rank().values
        rank_corr = np.corrcoef(true_rank, pred_rank)[0, 1]

        rec_items, _rec_scores = model.recommend(sample_user, n=5, exclude_items=seen_items[sample_user])
        true_top5 = set(np.argsort(-true_scores)[:5])
        hit = len(set(rec_items) & true_top5) > 0

        history.append(
            {
                "batch": b,
                "events_processed": (b + 1) * batch_size,
                "sample_user": sample_user,
                "recommended_items": list(rec_items),
                "rank_correlation": rank_corr,
                "hit_in_top5": hit,
            }
        )

    hist_df = pd.DataFrame(history)
    rolling_hit_rate = hist_df.hit_in_top5.rolling(10, min_periods=1).mean()
    hist_df["rolling_hit_rate"] = rolling_hit_rate
    hist_df["rolling_rank_corr"] = hist_df.rank_correlation.rolling(10, min_periods=1).mean()

    return hist_df, model, items, users, events


if __name__ == "__main__":
    hist_df, model, items, users, events = run_streaming_simulation()
    print(hist_df.tail(10))
    print(f"\nFinal rolling hit-rate (recommendation quality): {hist_df.rolling_hit_rate.iloc[-1]:.2f}")
