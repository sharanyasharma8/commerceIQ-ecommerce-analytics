import numpy as np
import pandas as pd
import pytest

from commerceiq.experimentation.evaluation import evaluate_experiment
from commerceiq.experimentation.simulation import generate_experiment_data
from commerceiq.statistics import (
    reconcile_metric,
    required_sample_size_two_proportions,
    welch_mean_difference_ci,
)


def test_metric_reconciliation_is_explicit_and_tolerant():
    result = reconcile_metric(source_value=125.0, recomputed_value=125.0 / 5 * 5)
    assert result.within_tolerance
    assert result.difference == 0
    failed = reconcile_metric(source_value=10, recomputed_value=10.2, tolerance=0.01)
    assert not failed.within_tolerance


def test_sample_size_decreases_for_larger_mde():
    smaller_effect = required_sample_size_two_proportions(0.10, 0.01)
    larger_effect = required_sample_size_two_proportions(0.10, 0.03)
    assert smaller_effect > larger_effect > 0


def test_invalid_sample_size_inputs_are_rejected():
    with pytest.raises(ValueError):
        required_sample_size_two_proportions(0.9, 0.2)


def test_welch_confidence_interval_contains_observed_mean_difference():
    treatment = np.array([4, 5, 6, 7, 8], dtype=float)
    control = np.array([1, 2, 3, 4, 5], dtype=float)
    low, high = welch_mean_difference_ci(treatment, control)
    assert low <= treatment.mean() - control.mean() <= high


def test_simulation_is_reproducible_and_assigns_each_user_once():
    first = generate_experiment_data(n_users=1500, seed=7)
    second = generate_experiment_data(n_users=1500, seed=7)
    pd.testing.assert_frame_equal(first, second)
    assert first["user_id"].is_unique
    assert set(first["variant"]) == {"control", "treatment"}
    assert first["is_simulated"].all()


def test_experiment_evaluation_includes_test_ci_srm_and_guardrails():
    data = generate_experiment_data(n_users=8000, seed=12)
    result = evaluate_experiment(data)
    assert result["experiment_label"].startswith("SIMULATED")
    assert "confidence_interval" in result["primary_add_to_cart"]
    assert "p_value" in result["primary_add_to_cart"]
    assert "flagged" in result["sample_ratio_mismatch"]
    assert "revenue_per_assigned_user_guardrail" in result
    assert "purchase_conversion_guardrail" in result
    assert result["sample_size"]["required_per_arm"] > 0
    assert 0 <= result["sample_size"]["achieved_power_at_configured_mde"] <= 1


def test_evaluator_rejects_non_simulated_or_duplicate_user_rows():
    data = generate_experiment_data(n_users=100, seed=1)
    data.loc[0, "is_simulated"] = False
    with pytest.raises(ValueError, match="simulated"):
        evaluate_experiment(data)
    data = generate_experiment_data(n_users=100, seed=1)
    data.loc[1, "user_id"] = data.loc[0, "user_id"]
    with pytest.raises(ValueError, match="exactly once"):
        evaluate_experiment(data)


def test_sql_funnel_rate_reconciliation_uses_contract_numerators_and_denominators():
    # The contract states these exact count/rate relationships. Recompute only
    # in this reconciliation test; runtime analysis passes the SQL rates through.
    import pandas as pd
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    funnel = pd.read_csv(root / "tests/fixtures/funnel_performance.csv")
    checks = [
        ("add_to_cart_sessions", "product_view_sessions", "view_to_cart_rate"),
        ("checkout_sessions", "add_to_cart_sessions", "cart_to_checkout_rate"),
        ("purchase_sessions", "checkout_sessions", "checkout_to_purchase_rate"),
        ("purchase_sessions", "sessions", "session_purchase_conversion_rate"),
    ]
    for numerator, denominator, source_rate in checks:
        for _, row in funnel.iterrows():
            recomputed = row[numerator] / row[denominator]
            result = reconcile_metric(row[source_rate], recomputed, tolerance=0.0002)
            assert result.within_tolerance