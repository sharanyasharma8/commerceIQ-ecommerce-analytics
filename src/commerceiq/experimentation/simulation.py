"""Synthetic session-level data generator for the recommendation-placement scenario."""

from __future__ import annotations

import numpy as np
import pandas as pd


def generate_experiment_data(
    n_sessions: int = 50_000,
    baseline_purchase_rate: float = 0.025,
    minimum_detectable_effect: float = 0.005,
    add_to_cart_rate: float = 0.10,
    treatment_allocation: float = 0.50,
    mean_revenue_per_purchase: float = 80.0,
    revenue_sigma: float = 0.60,
    seed: int = 42,
) -> pd.DataFrame:
    """Generate one reproducible, randomized observation per eligible session.

    The treatment uplift is a simulation assumption applied to purchase
    conversion. It is not estimated from historical GA4 behaviour.
    """
    if not isinstance(n_sessions, (int, np.integer)) or n_sessions < 4:
        raise ValueError("n_sessions must be an integer of at least 4")
    if not isinstance(seed, (int, np.integer)) or seed < 0:
        raise ValueError("seed must be a non-negative integer")

    numeric = np.asarray(
        [
            baseline_purchase_rate,
            minimum_detectable_effect,
            add_to_cart_rate,
            treatment_allocation,
            mean_revenue_per_purchase,
            revenue_sigma,
        ],
        dtype=float,
    )
    if not np.isfinite(numeric).all():
        raise ValueError("Experiment configuration values must be finite")
    if not 0 < baseline_purchase_rate < 1:
        raise ValueError("baseline_purchase_rate must be between 0 and 1")
    if minimum_detectable_effect <= 0:
        raise ValueError("minimum_detectable_effect must be positive")
    if not 0 < baseline_purchase_rate + minimum_detectable_effect < 1:
        raise ValueError("baseline purchase rate plus MDE must be between 0 and 1")
    if not 0 < add_to_cart_rate < 1:
        raise ValueError("add_to_cart_rate must be between 0 and 1")
    if not 0 < treatment_allocation < 1:
        raise ValueError("treatment_allocation must be between 0 and 1")
    if mean_revenue_per_purchase <= 0 or revenue_sigma < 0:
        raise ValueError("mean revenue must be positive and revenue sigma non-negative")

    rng = np.random.default_rng(int(seed))
    session_ids = np.array([f"session_{index:08d}" for index in range(n_sessions)])
    treatment = rng.binomial(1, treatment_allocation, size=n_sessions).astype(bool)
    purchase_probabilities = np.where(
        treatment,
        baseline_purchase_rate + minimum_detectable_effect,
        baseline_purchase_rate,
    )
    purchase = rng.binomial(1, purchase_probabilities, size=n_sessions).astype(int)
    add_to_cart = rng.binomial(1, add_to_cart_rate, size=n_sessions).astype(int)

    purchase_revenue = rng.lognormal(
        mean=np.log(mean_revenue_per_purchase) - (revenue_sigma**2) / 2,
        sigma=revenue_sigma,
        size=n_sessions,
    )
    revenue_per_session = np.where(purchase == 1, purchase_revenue, 0.0)

    return pd.DataFrame(
        {
            "session_id": session_ids,
            "variant": np.where(treatment, "treatment", "control"),
            "add_to_cart": add_to_cart,
            "purchase": purchase,
            "revenue_per_session": revenue_per_session,
            "allocation_probability": float(treatment_allocation),
            "is_simulated": True,
            "seed": int(seed),
        }
    )
