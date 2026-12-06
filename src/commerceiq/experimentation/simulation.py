"""Synthetic experiment data generation for the recommendation-placement test."""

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
    """Generate user-randomized synthetic experiment observations.

    The primary outcome is whether an assigned user adds at least one product
    to cart. The treatment has a configured absolute uplift in that outcome.
    Purchase conversion is generated independently of treatment as a guardrail,
    so the simulator does not assume that more carts necessarily mean more sales.
    Every user appears once and has one immutable assignment in the generated run.
    """
    if n_users < 4:
        raise ValueError("n_users must be at least 4")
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
        raise ValueError("Revenue parameters must be positive (sigma may be zero)")

    rng = np.random.default_rng(seed)
    user_ids = np.array([f"user_{index:08d}" for index in range(n_users)])
    treatment = rng.binomial(1, treatment_allocation, size=n_users).astype(bool)
    cart_probabilities = np.where(
        treatment,
        baseline_conversion_rate + minimum_detectable_effect,
        baseline_conversion_rate,
    )
    add_to_cart = rng.binomial(1, cart_probabilities, size=n_users).astype(int)

    # Keep the purchase guardrail independent of experiment assignment.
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
            "allocation_probability": treatment_allocation,
            "is_simulated": True,
            "seed": seed,
        }
    )
