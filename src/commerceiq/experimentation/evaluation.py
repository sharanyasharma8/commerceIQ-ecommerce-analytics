"""Statistical evaluation for the clearly-labelled simulated A/B experiment."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.stats.power import NormalIndPower
from statsmodels.stats.proportion import (
    confint_proportions_2indep,
    proportion_effectsize,
    proportions_ztest,
)

from commerceiq.experimentation.simulation import generate_experiment_data
from commerceiq.statistics import (
    required_sample_size_two_proportions,
    welch_mean_difference_ci,
)


@dataclass(frozen=True)
class ProportionResult:
    control_rate: float
    treatment_rate: float
    absolute_effect: float
    relative_effect: float | None
    confidence_interval: tuple[float, float]
    p_value: float
    cohens_h: float
    statistically_significant: bool


@dataclass(frozen=True)
class MeanGuardrailResult:
    control_mean: float
    treatment_mean: float
    absolute_effect: float
    confidence_interval: tuple[float, float]
    p_value: float | None
    test_status: str


def _validate_experiment(data: pd.DataFrame) -> pd.DataFrame:
    required = {
        "user_id", "variant", "add_to_cart", "purchase", "revenue_per_user",
        "allocation_probability", "is_simulated",
    }
    missing = required - set(data.columns)
    if missing:
        raise ValueError(f"Experiment data is missing columns: {sorted(missing)}")
    if data.empty:
        raise ValueError("Experiment data cannot be empty")
    if data["user_id"].isna().any() or data["user_id"].astype(str).str.strip().eq("").any():
        raise ValueError("user_id must be present and non-empty")
    if data["user_id"].duplicated().any():
        raise ValueError("Each user_id must appear exactly once")
    if data["variant"].isna().any() or set(data["variant"].unique()) != {"control", "treatment"}:
        raise ValueError("Both control and treatment variants are required; no other labels are allowed")

    clean = data.copy()
    for column in ["add_to_cart", "purchase"]:
        values = pd.to_numeric(clean[column], errors="coerce")
        if values.isna().any() or not np.isfinite(values).all():
            raise ValueError(f"{column} must contain finite binary values (0 or 1)")
        if not set(values.unique()).issubset({0, 1}):
            raise ValueError(f"{column} must be binary (0 or 1)")
        clean[column] = values.astype(int)

    revenue = pd.to_numeric(clean["revenue_per_user"], errors="coerce")
    if revenue.isna().any() or not np.isfinite(revenue).all() or (revenue < 0).any():
        raise ValueError("revenue_per_user must be finite and non-negative")
    clean["revenue_per_user"] = revenue.astype(float)

    if not pd.api.types.is_bool_dtype(clean["is_simulated"]):
        raise ValueError("is_simulated must be a boolean column")
    if not clean["is_simulated"].all():
        raise ValueError("Only explicitly simulated observations can enter this evaluator")

    probabilities = pd.to_numeric(clean["allocation_probability"], errors="coerce")
    if probabilities.isna().any() or not np.isfinite(probabilities).all():
        raise ValueError("allocation_probability must contain one finite allocation probability")
    unique_probabilities = probabilities.unique()
    if len(unique_probabilities) != 1 or not 0 < float(unique_probabilities[0]) < 1:
        raise ValueError("allocation_probability must be one valid fixed value per experiment")
    clean["allocation_probability"] = float(unique_probabilities[0])
    return clean


def _proportion_result(
    control: pd.Series,
    treatment: pd.Series,
    alpha: float,
) -> ProportionResult:
    control_successes = int(control.sum())
    treatment_successes = int(treatment.sum())
    control_n, treatment_n = int(len(control)), int(len(treatment))
    control_rate = control_successes / control_n
    treatment_rate = treatment_successes / treatment_n
    effect = treatment_rate - control_rate

    # statsmodels' pooled z statistic is undefined when both observed rates
    # are at the same boundary (all zeros or all ones); the observed difference
    # is exactly zero in that case, so report p=1 rather than NaN.
    if control_rate == treatment_rate and control_rate in {0.0, 1.0}:
        p_value = 1.0
    else:
        _, p_value = proportions_ztest(
            [treatment_successes, control_successes],
            [treatment_n, control_n],
            alternative="two-sided",
        )
        if not np.isfinite(p_value):
            raise ArithmeticError("Two-proportion test returned a non-finite p-value")

    ci = confint_proportions_2indep(
        treatment_successes,
        treatment_n,
        control_successes,
        control_n,
        method="newcomb",
        compare="diff",
        alpha=alpha,
    )
    relative = effect / control_rate if control_rate > 0 else None
    cohens_h = float(proportion_effectsize(treatment_rate, control_rate))
    return ProportionResult(
        control_rate=control_rate,
        treatment_rate=treatment_rate,
        absolute_effect=effect,
        relative_effect=relative,
        confidence_interval=(float(ci[0]), float(ci[1])),
        p_value=float(p_value),
        cohens_h=cohens_h,
        statistically_significant=bool(p_value < alpha),
    )


def evaluate_experiment(
    data: pd.DataFrame,
    baseline_conversion_rate: float = 0.10,
    minimum_detectable_effect: float = 0.015,
    alpha: float = 0.05,
    target_power: float = 0.80,
    practical_effect_threshold: float | None = None,
) -> dict[str, object]:
    """Evaluate primary add-to-cart conversion and purchase/revenue guardrails."""
    if practical_effect_threshold is None:
        practical_effect_threshold = minimum_detectable_effect
    config = np.asarray(
        [
            baseline_conversion_rate, minimum_detectable_effect, alpha,
            target_power, practical_effect_threshold,
        ],
        dtype=float,
    )
    if not np.isfinite(config).all():
        raise ValueError("Experiment evaluation parameters must be finite")
    if not 0 <= practical_effect_threshold:
        raise ValueError("practical_effect_threshold cannot be negative")
    # Validates baseline, MDE, alpha and target power before evaluating outcomes.
    per_arm = required_sample_size_two_proportions(
        baseline_conversion_rate, minimum_detectable_effect, alpha, target_power
    )
    clean = _validate_experiment(data)
    groups = {
        name: clean.loc[clean["variant"] == name]
        for name in ["control", "treatment"]
    }
    control, treatment = groups["control"], groups["treatment"]
    if min(len(control), len(treatment)) < 2:
        raise ValueError("At least two users per experiment arm are required")

    primary = _proportion_result(control["add_to_cart"], treatment["add_to_cart"], alpha)
    purchase_guardrail = _proportion_result(
        control["purchase"], treatment["purchase"], alpha
    )

    treatment_share = float(clean["allocation_probability"].iloc[0])
    observed = np.array([len(control), len(treatment)], dtype=float)
    expected = np.array(
        [len(clean) * (1 - treatment_share), len(clean) * treatment_share],
        dtype=float,
    )
    srm_stat, srm_p = stats.chisquare(observed, f_exp=expected)

    control_revenue = control["revenue_per_user"].to_numpy(dtype=float)
    treatment_revenue = treatment["revenue_per_user"].to_numpy(dtype=float)
    revenue_difference = float(np.mean(treatment_revenue) - np.mean(control_revenue))
    revenue_ci = welch_mean_difference_ci(
        treatment_revenue, control_revenue, confidence_level=1 - alpha
    )
    if np.var(control_revenue, ddof=1) == 0 and np.var(treatment_revenue, ddof=1) == 0:
        revenue_p_value: float | None = (
            1.0 if revenue_difference == 0 else None
        )
        revenue_test_status = (
            "zero variance and equal arm means; no difference detected"
            if revenue_difference == 0
            else "undefined: both arms have zero within-arm variance"
        )
    else:
        revenue_test = stats.ttest_ind(
            treatment_revenue, control_revenue, equal_var=False
        )
        revenue_p_value = (
            float(revenue_test.pvalue)
            if np.isfinite(revenue_test.pvalue)
            else None
        )
        revenue_test_status = (
            "Welch two-sample t-test evaluated"
            if revenue_p_value is not None
            else "undefined: Welch test returned a non-finite p-value"
        )

    revenue_guardrail = MeanGuardrailResult(
        control_mean=float(np.mean(control_revenue)),
        treatment_mean=float(np.mean(treatment_revenue)),
        absolute_effect=revenue_difference,
        confidence_interval=(float(revenue_ci[0]), float(revenue_ci[1])),
        p_value=revenue_p_value,
        test_status=revenue_test_status,
    )

    target_treatment_rate = baseline_conversion_rate + minimum_detectable_effect
    effect_for_power = abs(
        proportion_effectsize(baseline_conversion_rate, target_treatment_rate)
    )
    achieved_power = NormalIndPower().power(
        effect_size=effect_for_power,
        nobs1=len(control),
        alpha=alpha,
        ratio=len(treatment) / len(control),
        alternative="two-sided",
    )

    practical = abs(primary.absolute_effect) >= practical_effect_threshold
    statistically_significant = primary.statistically_significant
    if statistically_significant and primary.absolute_effect > 0 and practical:
        primary_readout = (
            "The simulated result is a statistically significant positive uplift "
            "and reaches the configured practical-effect threshold."
        )
    elif statistically_significant and primary.absolute_effect > 0:
        primary_readout = (
            "The simulated result is statistically significant and positive, but "
            "the observed effect is below the configured practical-effect threshold."
        )
    elif statistically_significant and primary.absolute_effect < 0:
        primary_readout = (
            "The simulated result is a statistically significant decrease in add-to-cart conversion."
        )
    elif practical:
        primary_readout = (
            "The observed effect magnitude reaches the practical threshold, but the "
            "result is not statistically significant; the direction remains uncertain."
        )
    else:
        primary_readout = (
            "The experiment does not establish a statistically significant or "
            "practically meaningful add-to-cart effect."
        )

    interpretation = {
        "statistical_significance": (
            "statistically significant" if statistically_significant
            else "not statistically significant"
        ),
        "practical_significance": (
            "absolute effect meets the configured threshold" if practical
            else "absolute effect is below the configured threshold"
        ),
        "direction": (
            "positive" if primary.absolute_effect > 0
            else "negative" if primary.absolute_effect < 0
            else "no observed difference"
        ),
        "primary_outcome": primary_readout,
        "guardrail_note": (
            "Purchase and revenue are evaluated as guardrails; lack of statistical "
            "significance is not proof of equivalence or non-inferiority."
        ),
    }

    return {
        "experiment_label": "SIMULATED  -  recommendation placement",
        "is_simulated": True,
        "randomisation_unit": "user_id",
        "n_users": int(len(clean)),
        "control_users": int(len(control)),
        "treatment_users": int(len(treatment)),
        "configured_baseline_conversion_rate": float(baseline_conversion_rate),
        "configured_treatment_target_rate": float(target_treatment_rate),
        "sample_ratio_mismatch": {
            "chi_square": float(srm_stat),
            "p_value": float(srm_p),
            "flagged": bool(srm_p < alpha),
            "expected_treatment_share": treatment_share,
            "observed_treatment_share": float(len(treatment) / len(clean)),
        },
        "sample_size": {
            "required_per_arm": int(per_arm),
            "required_total": int(per_arm * 2),
            "observed_minimum_arm": int(min(len(control), len(treatment))),
            "achieved_power_at_configured_mde": float(achieved_power),
            "target_power": target_power,
            "arm_allocation_ratio": float(len(treatment) / len(control)),
        },
        "primary_add_to_cart": asdict(primary),
        "purchase_conversion_guardrail": asdict(purchase_guardrail),
        "revenue_per_assigned_user_guardrail": asdict(revenue_guardrail),
        "interpretation": interpretation,
        "alpha": alpha,
        "minimum_detectable_effect": minimum_detectable_effect,
        "practical_effect_threshold": practical_effect_threshold,
        "data_scope": "Synthetic observations only; excluded from all historical GA4 business reporting.",
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run the simulated recommendation-placement experiment"
    )
    parser.add_argument("--users", type=int, default=20_000)
    parser.add_argument("--baseline", type=float, default=0.10)
    parser.add_argument("--mde", type=float, default=0.015)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--output", type=Path,
        default=Path("reports/examples/simulated_experiment.json"),
    )
    args = parser.parse_args()
    data = generate_experiment_data(
        n_users=args.users,
        baseline_conversion_rate=args.baseline,
        minimum_detectable_effect=args.mde,
        seed=args.seed,
    )
    result = evaluate_experiment(data, args.baseline, args.mde)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False), encoding="utf-8")
    print(f"Wrote explicitly simulated experiment results to {args.output}")


if __name__ == "__main__":
    main()
