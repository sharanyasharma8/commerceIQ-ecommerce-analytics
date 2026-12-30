import numpy as np
import pandas as pd

from commerceiq.research.hillstrom_uplift import evaluate_hillstrom_uplift


def make_hillstrom():
    rng = np.random.default_rng(8)
    rows = []
    for segment in ("No E-Mail", "Mens E-Mail", "Womens E-Mail"):
        treatment = segment != "No E-Mail"
        for customer in range(600):
            recency = int(rng.integers(1, 13))
            history = float(rng.lognormal(3, 0.8))
            mens = int(rng.integers(0, 2))
            womens = int(rng.integers(0, 2))
            base = -2.2 + (0.05 * history) - (0.07 * recency)
            uplift = 0.45 if treatment and ((segment.startswith("Mens") and mens) or (segment.startswith("Womens") and womens)) else 0.0
            probability = 1 / (1 + np.exp(-(base + uplift)))
            rows.append({
                "id": f"{segment}-{customer}", "segment": segment,
                "conversion": int(rng.random() < probability), "recency": recency,
                "history": history, "mens": mens, "womens": womens,
                "channel": rng.choice(["Web", "Phone", "Multichannel"]),
            })
    return pd.DataFrame(rows)


def test_hillstrom_runs_two_randomized_contrasts_and_compares_policies():
    result = evaluate_hillstrom_uplift(make_hillstrom())
    assert set(result["contrasts"]) == {"mens", "womens"}
    for contrast in result["contrasts"].values():
        assert set(contrast["ranked_policies"]) == {"outcome_propensity", "s_learner", "t_learner"}
        assert np.isfinite(contrast["ranked_policies"]["t_learner"]["qini_area"])
        assert "policy_conversion_value" in contrast["ranked_policies"]["s_learner"]


def test_hillstrom_does_not_claim_roi_without_campaign_costs():
    result = evaluate_hillstrom_uplift(make_hillstrom())
    assert result["campaign_costs_available"] is False
    assert result["roi_reported"] is False
