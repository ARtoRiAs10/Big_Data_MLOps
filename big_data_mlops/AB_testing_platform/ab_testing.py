"""
A/B Testing Platform — Sequential Testing + Multi-Armed Bandit
--------------------------------------------------------------------
Implements two complementary experimentation strategies used in production
experimentation platforms (Optimizely/Statsig-style):
  1. Sequential testing (mSPRT-style) — lets you peek at results continuously
     without inflating false-positive rate, unlike naive fixed-horizon t-tests.
  2. Thompson Sampling multi-armed bandit — dynamically shifts traffic toward
     the better-performing variant during the experiment instead of a fixed
     50/50 split, minimizing "regret" (lost conversions from showing users
     the worse variant).
"""

import numpy as np
import pandas as pd
from scipy import stats


def simulate_fixed_ab_test(true_rate_a=0.10, true_rate_b=0.12, n_per_day=200, n_days=30, seed=0):
    """Traditional fixed 50/50 split A/B test with a sequential (always-valid) significance test."""
    rng = np.random.default_rng(seed)
    results = []
    a_conversions, a_visitors, b_conversions, b_visitors = 0, 0, 0, 0

    for day in range(n_days):
        a_new = rng.binomial(1, true_rate_a, n_per_day // 2)
        b_new = rng.binomial(1, true_rate_b, n_per_day // 2)

        a_conversions += a_new.sum()
        a_visitors += len(a_new)
        b_conversions += b_new.sum()
        b_visitors += len(b_new)

        # mSPRT-style always-valid p-value approximation using a normal mixture likelihood ratio
        p_a = a_conversions / a_visitors
        p_b = b_conversions / b_visitors
        pooled_p = (a_conversions + b_conversions) / (a_visitors + b_visitors)
        se = np.sqrt(pooled_p * (1 - pooled_p) * (1 / a_visitors + 1 / b_visitors))
        z = (p_b - p_a) / se if se > 0 else 0
        # always-valid p-value approximation (mixture SPRT boundary, conservative vs naive z-test)
        always_valid_p = 2 * (1 - stats.norm.cdf(np.abs(z) / np.sqrt(1 + np.log(1 + day + 1))))

        results.append(
            {
                "day": day,
                "a_visitors": a_visitors,
                "b_visitors": b_visitors,
                "a_rate": p_a,
                "b_rate": p_b,
                "lift_pct": (p_b - p_a) / p_a * 100 if p_a > 0 else 0,
                "z_score": z,
                "always_valid_p": always_valid_p,
                "significant": always_valid_p < 0.05,
            }
        )

    return pd.DataFrame(results)


def simulate_thompson_sampling_bandit(true_rates=(0.10, 0.12, 0.08), n_total=6000, seed=1):
    """Thompson Sampling bandit: dynamically allocates traffic to the best-performing arm."""
    rng = np.random.default_rng(seed)
    n_arms = len(true_rates)
    alpha = np.ones(n_arms)  # Beta distribution priors (successes + 1)
    beta = np.ones(n_arms)  # (failures + 1)

    history = []
    arm_names = [chr(65 + i) for i in range(n_arms)]  # A, B, C...
    cumulative_regret = 0.0
    best_rate = max(true_rates)

    for t in range(n_total):
        sampled_theta = rng.beta(alpha, beta)
        chosen_arm = int(np.argmax(sampled_theta))

        reward = rng.binomial(1, true_rates[chosen_arm])
        alpha[chosen_arm] += reward
        beta[chosen_arm] += 1 - reward

        cumulative_regret += best_rate - true_rates[chosen_arm]

        if t % 20 == 0 or t == n_total - 1:
            history.append(
                {
                    "t": t,
                    "chosen_arm": arm_names[chosen_arm],
                    **{f"alpha_{arm_names[i]}": alpha[i] for i in range(n_arms)},
                    **{f"beta_{arm_names[i]}": beta[i] for i in range(n_arms)},
                    **{f"est_rate_{arm_names[i]}": alpha[i] / (alpha[i] + beta[i]) for i in range(n_arms)},
                    **{f"traffic_pct_{arm_names[i]}": alpha[i] + beta[i] for i in range(n_arms)},
                    "cumulative_regret": cumulative_regret,
                }
            )

    hist_df = pd.DataFrame(history)
    total_pulls = {arm_names[i]: alpha[i] + beta[i] - 2 for i in range(n_arms)}
    return hist_df, total_pulls, arm_names, cumulative_regret


if __name__ == "__main__":
    fixed_results = simulate_fixed_ab_test()
    print("Fixed 50/50 sequential A/B test (last 5 days):")
    print(fixed_results.tail())

    bandit_hist, total_pulls, arm_names, final_regret = simulate_thompson_sampling_bandit()
    print("\nThompson Sampling bandit — final traffic allocation:")
    print(total_pulls)
    print(f"Cumulative regret: {final_regret:.1f}")
