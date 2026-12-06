"""Evaluation and reporting for a simulated recommendation-placement experiment."""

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

from commerceiq.contracts import MetricContract
from commerceiq.data_loading import load_views
from commerceiq.quality import (
    require_columns,
    require_nonempty,
    require_unique,
    validate_date_column,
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


def observed_purchase_baseline(
    daily_kpis: pd.DataFrame,
    contract: MetricContract,
) -> tuple[float, dict[str, object]]:
    """Return the session-weighted observed purchase rate from the daily SQL mart."""
    require_nonempty(daily_kpis, "mart_daily_kpis")
    date_col = contract.columns.get("event_date", "event_date")
    sessions_col = contract.columns.get("sessions", "sessions")
    rate_col = contract.columns.get("purchase_conversion_rate", "purchase_conversion_rate")
    require_columns(daily_kpis, [date_col, sessions_col, rate_col], "mart_daily_kpis")
    validate_date_column(daily_kpis, date_col, "mart_daily_kpis")
    require_unique(daily_kpis, [date_col], "mart_daily_kpis")

    dates = pd.to_datetime(daily_kpis[date_col], errors="raise").dt.normalize()
    sessions = pd.to_numeric(daily_kpis[sessions_col], errors="coerce")
    rates = pd.to_numeric(daily_kpis[rate_col], errors="coerce")
    if sessions.isna().any() or not np.isfinite(sessions).all() or (sessions < 0).any():
        raise ValueError("mart_daily_kpis sessions must be finite and non-negative")
    if ((sessions % 1) != 0).any():
        raise ValueError("mart_daily_kpis sessions must be whole numbers")
    positive = sessions > 0
    if not positive.any():
        raise ValueError("No identified sessions are available for the purchase baseline")
    if rates.loc[positive].isna().any() or not np.isfinite(rates.loc[positive]).all():
        raise ValueError("purchase_conversion_rate must be finite when sessions are positive")
    if ((rates.loc[positive] < 0) | (rates.loc[positive] > 1)).any():
        raise ValueError("purchase_conversion_rate must be between 0 and 1")

    session_total = int(sessions.loc[positive].sum())
    rate = float(
        (rates.loc[positive] * sessions.loc[positive]).sum() / session_total
    )
    details = {
        "source": "Observed GA4 sample, weighted daily SQL session purchase rate",
        "source_mart": "mart_daily_kpis",
        "date_rows": int(len(daily_kpis)),
        "dates_with_sessions": int(positive.sum()),
        "first_date": dates.min().date().isoformat(),
        "last_date": dates.max().date().isoformat(),
        "identified_sessions": session_total,
        "weighting": "SUM(purchase_conversion_rate * sessions) / SUM(sessions)",
    }
    return rate, details


def _validate_experiment(data: pd.DataFrame) -> pd.DataFrame:
    required = {
        "session_id",
        "variant",
        "add_to_cart",
        "purchase",
        "revenue_per_session",
        "allocation_probability",
        "is_simulated",
    }
    missing = required - set(data.columns)
    if missing:
        raise ValueError(f"Experiment data is missing columns: {sorted(missing)}")
    if data.empty:
        raise ValueError("Experiment data cannot be empty")
    if data["session_id"].isna().any() or data["session_id"].astype(str).str.strip().eq("").any():
        raise ValueError("session_id must be present and non-empty")
    if data["session_id"].duplicated().any():
        raise ValueError("Each session_id must appear exactly once")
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

    revenue = pd.to_numeric(clean["revenue_per_session"], errors="coerce")
    if revenue.isna().any() or not np.isfinite(revenue).all() or (revenue < 0).any():
        raise ValueError("revenue_per_session must be finite and non-negative")
    clean["revenue_per_session"] = revenue.astype(float)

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
    baseline_purchase_rate: float,
    minimum_detectable_effect: float = 0.005,
    alpha: float = 0.05,
    target_power: float = 0.80,
    practical_effect_threshold: float | None = None,
    baseline_source: dict[str, object] | None = None,
) -> dict[str, object]:
    """Evaluate purchase conversion as primary, with cart and revenue diagnostics."""
    if practical_effect_threshold is None:
        practical_effect_threshold = minimum_detectable_effect
    config = np.asarray(
        [
            baseline_purchase_rate,
            minimum_detectable_effect,
            alpha,
            target_power,
            practical_effect_threshold,
        ],
        dtype=float,
    )
    if not np.isfinite(config).all():
        raise ValueError("Experiment evaluation parameters must be finite")
    if not 0 <= practical_effect_threshold:
        raise ValueError("practical_effect_threshold cannot be negative")

    required_per_arm = required_sample_size_two_proportions(
        baseline_purchase_rate, minimum_detectable_effect, alpha, target_power
    )
    clean = _validate_experiment(data)
    control = clean.loc[clean["variant"] == "control"]
    treatment = clean.loc[clean["variant"] == "treatment"]
    if min(len(control), len(treatment)) < 2:
        raise ValueError("At least two sessions per experiment arm are required")

    primary = _proportion_result(control["purchase"], treatment["purchase"], alpha)
    cart_secondary = _proportion_result(
        control["add_to_cart"], treatment["add_to_cart"], alpha
    )

    allocation = float(clean["allocation_probability"].iloc[0])
    observed = np.array([len(control), len(treatment)], dtype=float)
    expected = np.array(
        [len(clean) * (1 - allocation), len(clean) * allocation],
        dtype=float,
    )
    srm_stat, srm_p = stats.chisquare(observed, f_exp=expected)

    control_revenue = control["revenue_per_session"].to_numpy(dtype=float)
    treatment_revenue = treatment["revenue_per_session"].to_numpy(dtype=float)
    revenue_difference = float(np.mean(treatment_revenue) - np.mean(control_revenue))
    revenue_ci = welch_mean_difference_ci(
        treatment_revenue, control_revenue, confidence_level=1 - alpha
    )
    control_variance = float(np.var(control_revenue, ddof=1))
    treatment_variance = float(np.var(treatment_revenue, ddof=1))
    if control_variance == 0 and treatment_variance == 0:
        revenue_p_value: float | None = 1.0 if revenue_difference == 0 else None
        revenue_test_status = (
            "zero variance and equal arm means"
            if revenue_difference == 0
            else "undefined: both arms have zero within-arm variance"
        )
    else:
        revenue_test = stats.ttest_ind(
            treatment_revenue, control_revenue, equal_var=False
        )
        revenue_p_value = (
            float(revenue_test.pvalue) if np.isfinite(revenue_test.pvalue) else None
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

    target_rate = baseline_purchase_rate + minimum_detectable_effect
    effect_for_power = abs(proportion_effectsize(baseline_purchase_rate, target_rate))
    achieved_power = NormalIndPower().power(
        effect_size=effect_for_power,
        nobs1=len(control),
        alpha=alpha,
        ratio=len(treatment) / len(control),
        alternative="two-sided",
    )
    meets_practical = abs(primary.absolute_effect) >= practical_effect_threshold

    if primary.statistically_significant and primary.absolute_effect > 0 and meets_practical:
        readout = (
            "The simulated result is a statistically significant positive purchase-conversion "
            "uplift and reaches the configured practical-effect threshold."
        )
    elif primary.statistically_significant and primary.absolute_effect > 0:
        readout = (
            "The simulated result is statistically significant and positive, but its observed "
            "purchase-conversion effect is below the configured practical-effect threshold."
        )
    elif primary.statistically_significant and primary.absolute_effect < 0:
        readout = "The simulated result is a statistically significant decrease in purchase conversion."
    elif meets_practical:
        readout = (
            "The simulated effect magnitude reaches the practical threshold, but is not "
            "statistically significant; its direction remains uncertain."
        )
    else:
        readout = (
            "The simulation does not establish a statistically significant or practically "
            "meaningful purchase-conversion effect."
        )

    seeds = clean["seed"].dropna().unique().tolist() if "seed" in clean.columns else []
    if len(seeds) > 1:
        raise ValueError("A single fixed random seed is required for one simulation")
    seed = int(seeds[0]) if seeds else None

    return {
        "experiment_label": "SIMULATED ONLY: recommendation placement",
        "is_simulated": True,
        "scenario": {
            "control": "Standard product presentation without recommendation placement",
            "treatment": "Product presentation with a simulated recommendation placement",
            "primary_outcome": "Purchase conversion per assigned session",
            "assignment_unit": "session_id",
            "random_seed": seed,
            "baseline_source": baseline_source or {
                "source": "Explicit simulation assumption",
                "note": "This value was supplied directly and is not verified GA4 data.",
            },
        },
        "n_sessions": int(len(clean)),
        "control_sessions": int(len(control)),
        "treatment_sessions": int(len(treatment)),
        "baseline_purchase_rate": float(baseline_purchase_rate),
        "assumed_treatment_purchase_rate": float(target_rate),
        "treatment_uplift_assumption": float(minimum_detectable_effect),
        "sample_ratio_mismatch": {
            "chi_square": float(srm_stat),
            "p_value": float(srm_p),
            "flagged": bool(srm_p < alpha),
            "expected_treatment_share": allocation,
            "observed_treatment_share": float(len(treatment) / len(clean)),
        },
        "sample_size": {
            "required_per_arm": int(required_per_arm),
            "required_total": int(required_per_arm * 2),
            "observed_minimum_arm": int(min(len(control), len(treatment))),
            "achieved_power": float(achieved_power),
            "target_power": float(target_power),
            "alpha": float(alpha),
        },
        "primary_purchase_conversion": asdict(primary),
        "add_to_cart_secondary": asdict(cart_secondary),
        "revenue_per_assigned_session_guardrail": asdict(revenue_guardrail),
        "interpretation": {
            "statistical_significance": (
                "statistically significant"
                if primary.statistically_significant
                else "not statistically significant"
            ),
            "practical_significance": (
                "absolute effect meets the configured threshold"
                if meets_practical
                else "absolute effect is below the configured threshold"
            ),
            "direction": (
                "positive" if primary.absolute_effect > 0
                else "negative" if primary.absolute_effect < 0
                else "no observed difference"
            ),
            "primary_outcome": readout,
            "guardrail_note": (
                "Purchase conversion is the primary outcome, not a separate guardrail. "
                "Add-to-cart is a secondary funnel diagnostic and revenue per assigned "
                "session is the commercial guardrail. Non-significant results do not "
                "establish equivalence or non-inferiority."
            ),
        },
        "assumptions": {
            "minimum_detectable_effect": float(minimum_detectable_effect),
            "practical_effect_threshold": float(practical_effect_threshold),
            "treatment_allocation": float(allocation),
            "add_to_cart_rate": float(clean["add_to_cart"].mean()),
            "revenue_distribution": "Lognormal purchase amount; zero for sessions without purchase",
            "mean_revenue_per_purchase_assumption": None,
            "revenue_sigma_assumption": None,
        },
        "data_scope": (
            "Synthetic randomized session outcomes only. No recommendation intervention took "
            "place. GA4 is used only as an optional baseline planning input and is not included "
            "in the simulated treatment results."
        ),
    }


def build_experiment_report(result: dict[str, object]) -> str:
    """Render a complete Markdown report while retaining the simulated-data label."""
    scenario = result["scenario"]
    primary = result["primary_purchase_conversion"]
    cart = result["add_to_cart_secondary"]
    revenue = result["revenue_per_assigned_session_guardrail"]
    sample = result["sample_size"]
    srm = result["sample_ratio_mismatch"]
    baseline_source = scenario["baseline_source"]
    if baseline_source.get("source") == "Explicit simulation assumption":
        baseline_provenance = baseline_source.get("note", baseline_source["source"])
    else:
        baseline_provenance = (
            f"{baseline_source.get('source')} from {baseline_source.get('source_mart')} "
            f"({baseline_source.get('first_date')} to {baseline_source.get('last_date')}; "
            f"{baseline_source.get('identified_sessions'):,} identified sessions across "
            f"{baseline_source.get('date_rows')} daily rows). "
            f"Weighting: {baseline_source.get('weighting')}."
        )

    def percent(value: float) -> str:
        return f"{value:.2%}"

    def pp(value: float) -> str:
        return f"{value * 100:+.3f} percentage points"

    relative = (
        "Not defined because the control rate is zero."
        if primary["relative_effect"] is None
        else f"{primary['relative_effect']:+.2%}"
    )
    ci = primary["confidence_interval"]
    revenue_ci = revenue["confidence_interval"]
    mean_revenue = result["assumptions"].get("mean_revenue_per_purchase_assumption")
    revenue_sigma = result["assumptions"].get("revenue_sigma_assumption")
    revenue_assumptions = (
        f"- **Assumed mean revenue per purchase:** USD {mean_revenue:.2f}.\\n"
        f"- **Assumed revenue lognormal sigma:** {revenue_sigma:.2f}."
        if mean_revenue is not None and revenue_sigma is not None
        else "- Revenue generation settings were not recorded in this direct evaluator call."
    )
    return f"""# Simulated recommendation-placement experiment

**Status: SIMULATED ONLY. No live recommendation intervention took place.**

## Scenario and design

- **Control:** {scenario['control']}.
- **Treatment:** {scenario['treatment']}.
- **Primary outcome:** {scenario['primary_outcome']}.
- **Assignment unit:** one randomized assignment per session.
- **Random seed:** {scenario['random_seed']}.
- **Allocation:** {(1 - srm['expected_treatment_share']):.0%} expected control and {srm['expected_treatment_share']:.0%} expected treatment.

The scenario is hypothetical. Generated observations are not actual GA4 events or historical business results.

## Baseline and assumptions

- **Baseline purchase conversion:** {percent(result['baseline_purchase_rate'])}.
- **Baseline provenance:** {baseline_provenance}.
- **Assumed treatment uplift:** {pp(result['treatment_uplift_assumption'])}. This is a simulation input, not an observed effect.
- **Assumed treatment target:** {percent(result['assumed_treatment_purchase_rate'])}.
{revenue_assumptions}
- **Significance level:** {sample['alpha']:.1%}, two-sided.
- **Target statistical power:** {sample['target_power']:.0%}.
- **Required sample size:** {sample['required_per_arm']:,} sessions per arm, {sample['required_total']:,} total.
- **Generated sample:** {result['n_sessions']:,} sessions ({result['control_sessions']:,} control, {result['treatment_sessions']:,} treatment).
- **Achieved power at the configured effect:** {sample['achieved_power']:.2%}.

## Randomization check

- Expected treatment share: {srm['expected_treatment_share']:.2%}.
- Observed treatment share: {srm['observed_treatment_share']:.2%}.
- Chi-square statistic: {srm['chi_square']:.4f}.
- SRM p-value: {srm['p_value']:.4g}.
- Sample-ratio mismatch flagged at alpha: **{'Yes' if srm['flagged'] else 'No'}**.

## Primary outcome: purchase conversion

| Measure | Control | Treatment |
|---|---:|---:|
| Sessions | {result['control_sessions']:,} | {result['treatment_sessions']:,} |
| Purchase conversion | {percent(primary['control_rate'])} | {percent(primary['treatment_rate'])} |

- **Absolute difference (treatment minus control):** {pp(primary['absolute_effect'])}.
- **Relative lift:** {relative}.
- **95% Newcombe confidence interval:** {pp(ci[0])} to {pp(ci[1])}.
- **Two-sided two-proportion z-test p-value:** {primary['p_value']:.6g}.
- **Cohen's h:** {primary['cohens_h']:.4f}.
- **Statistically significant at alpha:** **{'Yes' if primary['statistically_significant'] else 'No'}**.

{result['interpretation']['primary_outcome']}

## Secondary funnel diagnostic: add-to-cart

- Control rate: {percent(cart['control_rate'])}.
- Treatment rate: {percent(cart['treatment_rate'])}.
- Difference: {pp(cart['absolute_effect'])}.
- 95% Newcombe confidence interval: {pp(cart['confidence_interval'][0])} to {pp(cart['confidence_interval'][1])}.
- Two-sided p-value: {cart['p_value']:.6g}.

## Revenue guardrail

- Mean revenue per assigned session, control: USD {revenue['control_mean']:.2f}.
- Mean revenue per assigned session, treatment: USD {revenue['treatment_mean']:.2f}.
- Difference: USD {revenue['absolute_effect']:+.2f}.
- 95% Welch confidence interval: USD {revenue_ci[0]:+.2f} to USD {revenue_ci[1]:+.2f}.
- Welch two-sample p-value: {'Not defined' if revenue['p_value'] is None else f"{revenue['p_value']:.6g}"}.
- Test status: {revenue['test_status']}.

Purchase conversion is the primary outcome and is not duplicated as a guardrail. Add-to-cart is a secondary funnel diagnostic. A non-significant revenue result is not proof of equivalence or non-inferiority.

## Interpretation and limitations

- {result['interpretation']['statistical_significance']}; {result['interpretation']['practical_significance']}.
- Treatment uplift, allocation, revenue distribution and seed are simulation settings.
- The observed GA4 rate, when used, is a planning baseline only. It does not supply randomized control/treatment observations.
- The simulator assumes independent session assignments. Real deployments may have repeated sessions per user, interference, exposure failures and eligibility effects.
- The revenue test is a Welch mean comparison on a zero-inflated distribution. It is an illustrative guardrail, not a complete model of skewed ecommerce revenue.
- A real test requires pre-registered eligibility, exposure logging, attribution windows, sample size, stopping rules and a production randomization mechanism.

**No causal claim about recommendation placement is supported by this simulation.**
"""


def _resolve_baseline(args: argparse.Namespace) -> tuple[float, dict[str, object]]:
    if args.baseline is not None:
        return float(args.baseline), {
            "source": "Explicit simulation assumption",
            "note": args.baseline_label or "Manually supplied; not verified against the GA4 mart.",
        }

    contract = MetricContract.from_file(args.contract)
    frames = load_views(
        args.source,
        contract,
        input_dir=args.input_dir,
        required=["daily_kpis"],
    )
    rate, details = observed_purchase_baseline(frames["daily_kpis"], contract)
    details["source_mode"] = args.source
    return rate, details


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run a simulated recommendation-placement experiment"
    )
    parser.add_argument("--sessions", type=int, default=50_000)
    parser.add_argument("--source", choices=["bigquery", "local"], default="bigquery")
    parser.add_argument("--input-dir", type=Path, default=None)
    parser.add_argument(
        "--contract", type=Path, default=Path("config/metric_contract.example.json")
    )
    parser.add_argument(
        "--baseline",
        type=float,
        default=None,
        help="Explicit simulation baseline. Omit to read the observed GA4 session rate from mart_daily_kpis.",
    )
    parser.add_argument(
        "--baseline-label",
        default=None,
        help="Provenance note for an explicit simulation baseline.",
    )
    parser.add_argument("--mde", type=float, default=0.005)
    parser.add_argument("--alpha", type=float, default=0.05)
    parser.add_argument("--power", type=float, default=0.80)
    parser.add_argument("--allocation", type=float, default=0.50)
    parser.add_argument("--add-to-cart-rate", type=float, default=0.10)
    parser.add_argument("--mean-revenue-per-purchase", type=float, default=80.0)
    parser.add_argument("--revenue-sigma", type=float, default=0.60)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("reports/examples/simulated_experiment.json"),
    )
    parser.add_argument(
        "--report",
        type=Path,
        default=Path("reports/examples/simulated_experiment_readout.md"),
    )
    args = parser.parse_args()

    baseline, provenance = _resolve_baseline(args)
    data = generate_experiment_data(
        n_sessions=args.sessions,
        baseline_purchase_rate=baseline,
        minimum_detectable_effect=args.mde,
        add_to_cart_rate=args.add_to_cart_rate,
        treatment_allocation=args.allocation,
        mean_revenue_per_purchase=args.mean_revenue_per_purchase,
        revenue_sigma=args.revenue_sigma,
        seed=args.seed,
    )
    result = evaluate_experiment(
        data,
        baseline_purchase_rate=baseline,
        minimum_detectable_effect=args.mde,
        alpha=args.alpha,
        target_power=args.power,
        baseline_source=provenance,
    )
    result["assumptions"]["mean_revenue_per_purchase_assumption"] = args.mean_revenue_per_purchase
    result["assumptions"]["revenue_sigma_assumption"] = args.revenue_sigma

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(result, indent=2, allow_nan=False), encoding="utf-8"
    )
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(build_experiment_report(result), encoding="utf-8")
    print(f"Wrote simulated experiment JSON to {args.output}")
    print(f"Wrote simulated experiment report to {args.report}")


if __name__ == "__main__":
    main()
