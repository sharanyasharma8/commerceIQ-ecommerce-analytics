"""Synthetic user-level data generator for the recommendation-placement experiment."""

from __future__ import annotations

import numpy as np
import pandas as pd


def generate_experiment_data(
    n_users: int = 20_000,
    baseline_conversion_rate: float = 0.10,
    minimum_detectable_effect: float = 0.015,
    purchase_conversion_rate: float = 0.025,
    treatment_allocation: float = 0.50,
    mean_revenue_per_purchase: float = 80.0,
    revenue_sigma: float = 0.60,
    seed: int = 42,
) -> pd.DataFrame:
    """Generate a reproducible, user-randomized experiment (simulation only).

    Each user is assigned once. Cart conversion is generated from the configured
    baseline and absolute treatment uplift. Purchase conversion is independent of
    assignment by design and serves only as a synthetic guardrail.
    """
    if not isinstance(n_users, (int, np.integer)) or n_users < 4:
        raise ValueError("n_users must be an integer of at least 4")
    if not isinstance(seed, (int, np.integer)) or seed < 0:
        raise ValueError("seed must be a non-negative integer")
    numeric = np.asarray(
        [
            baseline_conversion_rate,
            minimum_detectable_effect,
            purchase_conversion_rate,
            treatment_allocation,
            mean_revenue_per_purchase,
            revenue_sigma,
        ],
        dtype=float,
    )
    if not np.isfinite(numeric).all():
        raise ValueError("Experiment configuration values must be finite")
    if not 0 < baseline_conversion_rate < 1:
        raise ValueError("baseline_conversion_rate must be between 0 and 1")
    if minimum_detectable_effect <= 0:
        raise ValueError("minimum_detectable_effect must be positive")
    if not 0 < baseline_conversion_rate + minimum_detectable_effect < 1:
        raise ValueError("baseline conversion plus MDE must be between 0 and 1")
    if not 0 < purchase_conversion_rate < 1:
        raise ValueError("purchase_conversion_rate must be between 0 and 1")
    if not 0 < treatment_allocation < 1:
        raise ValueError("treatment_allocation must be between 0 and 1")
    if mean_revenue_per_purchase <= 0 or revenue_sigma < 0:
        raise ValueError("mean revenue must be positive and revenue sigma non-negative")

    rng = np.random.default_rng(int(seed))
    user_ids = np.array([f"user_{index:08d}" for index in range(n_users)])
    treatment = rng.binomial(1, treatment_allocation, size=n_users).astype(bool)
    cart_probabilities = np.where(
        treatment,
        baseline_conversion_rate + minimum_detectable_effect,
        baseline_conversion_rate,
    )
    add_to_cart = rng.binomial(1, cart_probabilities, size=n_users).astype(int)

    # The synthetic purchase guardrail is deliberately independent of assignment.
    purchase = rng.binomial(1, purchase_conversion_rate, size=n_users).astype(int)
    purchase_revenue = rng.lognormal(
        mean=np.log(mean_revenue_per_purchase) - (revenue_sigma**2) / 2,
        sigma=revenue_sigma,
        size=n_users,
    )
    revenue_per_user = np.where(purchase == 1, purchase_revenue, 0.0)

    return pd.DataFrame(
        {
            "user_id": user_ids,
            "variant": np.where(treatment, "treatment", "control"),
            "add_to_cart": add_to_cart,
            "purchase": purchase,
            "revenue_per_user": revenue_per_user,
            "allocation_probability": float(treatment_allocation),
            "is_simulated": True,
            "seed": int(seed),
        }
    )
