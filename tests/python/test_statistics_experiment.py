import numpy as np
import pandas as pd
import pytest
from scipy.stats import fisher_exact

from commerceiq.contracts import MetricContract
from commerceiq.experimentation.evaluation import (
    build_experiment_report,
    evaluate_experiment,
    observed_purchase_baseline,
)
from commerceiq.experimentation.simulation import generate_experiment_data
from commerceiq.statistics import (
    reconcile_metric,
    required_sample_size_two_proportions,
    welch_mean_difference_ci,
)


def _experiment_frame(
    control_n=1000,
    treatment_n=1000,
    control_adds=100,
    treatment_adds=160,
    control_purchases=25,
    treatment_purchases=60,
    allocation=0.5,
):
    n = control_n + treatment_n
    variant = ["control"] * control_n + ["treatment"] * treatment_n
    add_to_cart = (
        [1] * control_adds + [0] * (control_n - control_adds)
        + [1] * treatment_adds + [0] * (treatment_n - treatment_adds)
    )
    purchase = (
        [1] * control_purchases + [0] * (control_n - control_purchases)
        + [1] * treatment_purchases + [0] * (treatment_n - treatment_purchases)
    )
    revenue = [80.0 if value else 0.0 for value in purchase]
    return pd.DataFrame(
        {
            "session_id": [f"session_{i:06d}" for i in range(n)],
            "variant": variant,
            "add_to_cart": add_to_cart,
            "purchase": purchase,
            "revenue_per_session": revenue,
            "allocation_probability": allocation,
            "is_simulated": True,
            "seed": 42,
        }
    )


def test_metric_reconciliation_is_explicit_and_tolerant():
    result = reconcile_metric(source_value=125.0, recomputed_value=125.0 / 5 * 5)
    assert result.within_tolerance
    assert result.difference == 0
    failed = reconcile_metric(source_value=10, recomputed_value=10.2, tolerance=0.01)
    assert not failed.within_tolerance


def test_sample_size_decreases_for_larger_mde_and_matches_documented_case():
    smaller_effect = required_sample_size_two_proportions(0.10, 0.01)
    larger_effect = required_sample_size_two_proportions(0.10, 0.03)
    assert smaller_effect > larger_effect > 0
    assert required_sample_size_two_proportions(0.10, 0.015) == 6687


def test_invalid_sample_size_inputs_are_rejected():
    with pytest.raises(ValueError):
        required_sample_size_two_proportions(0.9, 0.2)
    with pytest.raises(ValueError):
        required_sample_size_two_proportions(0.1, 0.015, alpha=float("nan"))


def test_welch_confidence_interval_contains_observed_mean_difference():
    treatment = np.array([4, 5, 6, 7, 8], dtype=float)
    control = np.array([1, 2, 3, 4, 5], dtype=float)
    low, high = welch_mean_difference_ci(treatment, control)
    assert low <= treatment.mean() - control.mean() <= high


def test_simulation_is_reproducible_and_assigns_each_session_once():
    first = generate_experiment_data(n_sessions=1500, seed=7)
    second = generate_experiment_data(n_sessions=1500, seed=7)
    pd.testing.assert_frame_equal(first, second)
    assert first["session_id"].is_unique
    assert set(first["variant"]) == {"control", "treatment"}
    assert first["is_simulated"].all()
    assert first["variant"].value_counts().sum() == first["session_id"].nunique()


def test_simulated_purchase_conversion_uses_the_configured_mde():
    data = generate_experiment_data(
        n_sessions=100_000,
        baseline_purchase_rate=0.025,
        minimum_detectable_effect=0.01,
        seed=9,
    )
    control = data.loc[data["variant"] == "control", "purchase"].mean()
    treatment = data.loc[data["variant"] == "treatment", "purchase"].mean()
    assert treatment > control
    assert abs((treatment - control) - 0.01) < 0.004


def test_observed_baseline_is_weighted_by_daily_sessions():
    daily = pd.DataFrame(
        {
            "event_date": ["2021-01-01", "2021-01-02"],
            "sessions": [100, 300],
            "purchase_conversion_rate": [0.10, 0.20],
        }
    )
    contract = MetricContract(views={}, columns={})
    rate, provenance = observed_purchase_baseline(daily, contract)
    assert rate == pytest.approx(0.175)
    assert provenance["identified_sessions"] == 400
    assert provenance["first_date"] == "2021-01-01"
    assert provenance["last_date"] == "2021-01-02"


def test_observed_baseline_rejects_missing_rate_on_positive_session_day():
    daily = pd.DataFrame(
        {
            "event_date": ["2021-01-01"],
            "sessions": [100],
            "purchase_conversion_rate": [np.nan],
        }
    )
    with pytest.raises(ValueError, match="finite"):
        observed_purchase_baseline(daily, MetricContract(views={}, columns={}))


def test_experiment_evaluation_uses_purchase_as_primary_and_reports_diagnostics():
    data = generate_experiment_data(
        n_sessions=20_000,
        baseline_purchase_rate=0.025,
        minimum_detectable_effect=0.01,
        seed=12,
    )
    result = evaluate_experiment(
        data,
        baseline_purchase_rate=0.025,
        minimum_detectable_effect=0.01,
    )
    assert result["experiment_label"].startswith("SIMULATED ONLY")
    assert result["is_simulated"] is True
    assert result["scenario"]["assignment_unit"] == "session_id"
    assert result["scenario"]["random_seed"] == 12
    assert result["baseline_purchase_rate"] == 0.025
    assert result["assumed_treatment_purchase_rate"] == pytest.approx(0.035)
    assert "confidence_interval" in result["primary_purchase_conversion"]
    assert "p_value" in result["primary_purchase_conversion"]
    assert "cohens_h" in result["primary_purchase_conversion"]
    assert "flagged" in result["sample_ratio_mismatch"]
    assert "revenue_per_assigned_session_guardrail" in result
    assert "add_to_cart_secondary" in result
    assert result["sample_size"]["required_per_arm"] > 0
    assert 0 <= result["sample_size"]["achieved_power"] <= 1


def test_purchase_primary_result_uses_purchase_not_add_to_cart_counts():
    result = evaluate_experiment(
        _experiment_frame(control_adds=100, treatment_adds=160,
                          control_purchases=25, treatment_purchases=60),
        baseline_purchase_rate=0.025,
        minimum_detectable_effect=0.015,
        practical_effect_threshold=0.015,
    )
    primary = result["primary_purchase_conversion"]
    assert primary["control_rate"] == pytest.approx(0.025)
    assert primary["treatment_rate"] == pytest.approx(0.06)
    assert primary["absolute_effect"] == pytest.approx(0.035)
    assert primary["statistically_significant"] is True
    assert result["add_to_cart_secondary"]["absolute_effect"] == pytest.approx(0.06)
    assert "purchase-conversion uplift" in result["interpretation"]["primary_outcome"]


def test_non_significant_purchase_result_is_not_mislabelled_as_positive():
    result = evaluate_experiment(
        _experiment_frame(
            control_adds=100,
            treatment_adds=160,
            control_purchases=25,
            treatment_purchases=26,
        ),
        baseline_purchase_rate=0.025,
        minimum_detectable_effect=0.005,
    )
    primary = result["primary_purchase_conversion"]
    assert primary["statistically_significant"] is False
    assert primary["confidence_interval"][0] <= 0 <= primary["confidence_interval"][1]
    assert result["interpretation"]["statistical_significance"] == "not statistically significant"
    assert result["interpretation"]["direction"] == "positive"
    assert "does not establish" in result["interpretation"]["primary_outcome"]


def test_sample_ratio_mismatch_is_flagged_for_wrong_arm_split():
    result = evaluate_experiment(
        _experiment_frame(
            control_n=1200,
            treatment_n=800,
            control_adds=120,
            treatment_adds=80,
            control_purchases=30,
            treatment_purchases=20,
            allocation=0.5,
        ),
        baseline_purchase_rate=0.025,
        minimum_detectable_effect=0.005,
    )
    assert result["sample_ratio_mismatch"]["flagged"] is True
    assert result["sample_ratio_mismatch"]["observed_treatment_share"] == pytest.approx(0.4)


def test_zero_purchase_and_zero_revenue_edges_return_finite_readout():
    data = _experiment_frame(
        control_n=100,
        treatment_n=100,
        control_adds=0,
        treatment_adds=0,
        control_purchases=0,
        treatment_purchases=0,
    )
    result = evaluate_experiment(
        data,
        baseline_purchase_rate=0.025,
        minimum_detectable_effect=0.005,
    )
    assert result["primary_purchase_conversion"]["p_value"] == 1.0
    assert result["add_to_cart_secondary"]["p_value"] == 1.0
    revenue = result["revenue_per_assigned_session_guardrail"]
    assert revenue["p_value"] == 1.0
    assert revenue["confidence_interval"] == (0.0, 0.0)


def test_evaluator_rejects_non_simulated_or_duplicate_session_rows():
    data = generate_experiment_data(n_sessions=100, seed=1)
    data.loc[0, "is_simulated"] = False
    with pytest.raises(ValueError, match="simulated"):
        evaluate_experiment(data, baseline_purchase_rate=0.025)

    data = generate_experiment_data(n_sessions=100, seed=1)
    data.loc[1, "session_id"] = data.loc[0, "session_id"]
    with pytest.raises(ValueError, match="exactly once"):
        evaluate_experiment(data, baseline_purchase_rate=0.025)

    data = generate_experiment_data(n_sessions=100, seed=1)
    data["is_simulated"] = 1
    with pytest.raises(ValueError, match="boolean"):
        evaluate_experiment(data, baseline_purchase_rate=0.025)


def test_experiment_report_is_explicitly_labelled_as_simulated():
    data = generate_experiment_data(n_sessions=1000, seed=4)
    result = evaluate_experiment(data, baseline_purchase_rate=0.025)
    report = build_experiment_report(result)
    assert "SIMULATED ONLY" in report
    assert "No live recommendation intervention took place" in report
    assert "Purchase conversion" in report
    assert "not verified GA4 data" in report


def test_sql_funnel_rate_reconciliation_uses_contract_numerators_and_denominators():
    # This explicit test-only reconciliation mirrors the four relationships in
    # docs/data_contract.md. Runtime analyses pass the SQL rates through unchanged.
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    funnel = pd.read_csv(root / "tests/fixtures/funnel_performance.csv")
    checks = [
        ("add_to_cart_sessions", "product_view_sessions", "view_to_cart_rate"),
        ("checkout_sessions", "add_to_cart_sessions", "cart_to_checkout_rate"),
        ("purchase_sessions", "checkout_sessions", "checkout_to_purchase_rate"),
        ("purchase_sessions", "sessions", "session_purchase_conversion_rate"),
    ]
    reconciled = 0
    for numerator, denominator, source_rate in checks:
        for _, row in funnel.iterrows():
            recomputed = row[numerator] / row[denominator]
            result = reconcile_metric(row[source_rate], recomputed, tolerance=0.0002)
            assert result.within_tolerance
            reconciled += 1
    assert reconciled == len(funnel) * len(checks)
