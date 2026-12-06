"""Statistical evaluation for the simulated recommendation-placement experiment."""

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
from commerceiq.statistics import required_sample_size_two_proportions, welch_mean_difference_ci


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
    p_value: float


def _validate_experiment(data: pd.DataFrame) -> None:
    required = {
        "user_id", "variant", "add_to_cart", "purchase", "revenue_per_user",
        "allocation_probability", "is_simulated",
    }
    missing = required - set(data.columns)
    if missing:
        raise ValueError(f"Experiment data is missing columns: {sorted(missing)}")
    if data.empty:
        raise ValueError("Experiment data cannot be empty")
    if data["user_id"].isna().any() or data["user_id"].duplicated().any():
        raise ValueError("Each non-null user_id must appear exactly once")
    if set(data["variant"].unique()) != {"control", "treatment"}:
        raise ValueError("Both control and treatment variants are required")
    for column in ["add_to_cart", "purchase"]:
        values = set(pd.to_numeric(data[column], errors="coerce").dropna().unique())
        if not values.issubset({0, 1}) or data[column].isna().any():
            raise ValueError(f"{column} must be binary (0 or 1)")
    revenue = pd.to_numeric(data["revenue_per_user"], errors="coerce")
    if revenue.isna().any() or (revenue < 0).any():
        raise ValueError("revenue_per_user must be numeric and non-negative")
    if not data["is_simulated"].map(lambda value: value is True or value == True).all():
        raise ValueError("Only explicitly simulated observations can enter this evaluator")
    probabilities = pd.to_numeric(data["allocation_probability"], errors="coerce").unique()
    if len(probabilities) != 1 or not 0 < float(probabilities[0]) < 1:
        raise ValueError("allocation_probability must be one valid fixed value per experiment")


def _proportion_result(
    control: pd.Series, treatment: pd.Series, alpha: float
) -> ProportionResult:
    control_successes = int(control.sum())
    treatment_successes = int(treatment.sum())
    control_n, treatment_n = int(len(control)), int(len(treatment))
    control_rate = control_successes / control_n
    treatment_rate = treatment_successes / treatment_n
    effect = treatment_rate - control_rate
    statistic, p_value = proportions_ztest(
        [treatment_successes, control_successes], [treatment_n, control_n], alternative="two-sided"
    )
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
    return ProportionResult(
        control_rate=control_rate,
        treatment_rate=treatment_rate,
        absolute_effect=effect,
        relative_effect=relative,
        confidence_interval=(float(ci[0]), float(ci[1])),
        p_value=float(p_value),
        cohens_h=float(proportion_effectsize(treatment_rate, control_rate)),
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
    """Evaluate primary conversion, SRM and purchase/revenue guardrails."""
    if not 0 < alpha < 1 or not 0 < target_power < 1:
        raise ValueError("alpha and target_power must be between 0 and 1")
    if practical_effect_threshold is None:
        practical_effect_threshold = minimum_detectable_effect
    if practical_effect_threshold < 0:
        raise ValueError("practical_effect_threshold cannot be negative")
    _validate_experiment(data)
    groups = {name: data.loc[data["variant"] == name] for name in ["control", "treatment"]}
    control, treatment = groups["control"], groups["treatment"]
    if min(len(control), len(treatment)) < 2:
        raise ValueError("At least two users per experiment arm are required")

    primary = _proportion_result(control["add_to_cart"], treatment["add_to_cart"], alpha)
    purchase_guardrail = _proportion_result(control["purchase"], treatment["purchase"], alpha)

    treatment_share = float(data["allocation_probability"].iloc[0])
    observed = np.array([len(control), len(treatment)], dtype=float)
    expected = np.array([len(data) * (1 - treatment_share), len(data) * treatment_share])
    srm_stat, srm_p = stats.chisquare(observed, f_exp=expected)

    control_revenue = control["revenue_per_user"].to_numpy(dtype=float)
    treatment_revenue = treatment["revenue_per_user"].to_numpy(dtype=float)
    revenue_stat = stats.ttest_ind(treatment_revenue, control_revenue, equal_var=False)
    revenue_ci = welch_mean_difference_ci(treatment_revenue, control_revenue, 1 - alpha)
    revenue_guardrail = MeanGuardrailResult(
        control_mean=float(np.mean(control_revenue)),
        treatment_mean=float(np.mean(treatment_revenue)),
        absolute_effect=float(np.mean(treatment_revenue) - np.mean(control_revenue)),
        confidence_interval=(float(revenue_ci[0]), float(revenue_ci[1])),
        p_value=float(revenue_stat.pvalue),
    )

    per_arm = required_sample_size_two_proportions(
        baseline_conversion_rate, minimum_detectable_effect, alpha, target_power
    )
    achieved_power = NormalIndPower().power(
        effect_size=abs(
            proportion_effectsize(
                baseline_conversion_rate,
                baseline_conversion_rate + minimum_detectable_effect,
            )
        ),
        nobs1=min(len(control), len(treatment)),
        alpha=alpha,
        ratio=1.0,
        alternative="two-sided",
    )

    practical = abs(primary.absolute_effect) >= practical_effect_threshold
    interpretation = {
        "statistical_significance": (
            "statistically significant" if primary.statistically_significant else "not statistically significant"
        ),
        "practical_significance": (
            "meets the configured practical-effect threshold" if practical
            else "does not meet the configured practical-effect threshold"
        ),
        "primary_outcome": (
            "Evidence supports a positive add-to-cart uplift."
            if primary.statistically_significant and primary.absolute_effect > 0 and practical
            else "The observed result does not establish a practically meaningful positive uplift."
        ),
        "guardrail_note": (
            "Purchase and revenue are evaluated as guardrails; absence of significance is not proof of equivalence."
        ),
    }

    return {
        "experiment_label": "SIMULATED — recommendation placement",
        "n_users": int(len(data)),
        "control_users": int(len(control)),
        "treatment_users": int(len(treatment)),
        "sample_ratio_mismatch": {
            "chi_square": float(srm_stat),
            "p_value": float(srm_p),
            "flagged": bool(srm_p < alpha),
            "expected_treatment_share": treatment_share,
        },
        "sample_size": {
            "required_per_arm": int(per_arm),
            "required_total": int(per_arm * 2),
            "observed_minimum_arm": int(min(len(control), len(treatment))),
            "achieved_power_at_configured_mde": float(achieved_power),
            "target_power": target_power,
        },
        "primary_add_to_cart": asdict(primary),
        "purchase_conversion_guardrail": asdict(purchase_guardrail),
        "revenue_per_assigned_user_guardrail": asdict(revenue_guardrail),
        "interpretation": interpretation,
        "alpha": alpha,
        "minimum_detectable_effect": minimum_detectable_effect,
        "practical_effect_threshold": practical_effect_threshold,
        "data_scope": "Synthetic experiment observations only; never historical GA4 performance.",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the simulated recommendation-placement experiment")
    parser.add_argument("--users", type=int, default=20_000)
    parser.add_argument("--baseline", type=float, default=0.10)
    parser.add_argument("--mde", type=float, default=0.015)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=Path, default=Path("reports/examples/simulated_experiment.json"))
    args = parser.parse_args()
    data = generate_experiment_data(
        n_users=args.users,
        baseline_conversion_rate=args.baseline,
        minimum_detectable_effect=args.mde,
        seed=args.seed,
    )
    result = evaluate_experiment(data, args.baseline, args.mde)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"Wrote simulated experiment results to {args.output}")


if __name__ == "__main__":
    main()
