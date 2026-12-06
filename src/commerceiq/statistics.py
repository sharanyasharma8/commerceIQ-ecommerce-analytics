"""Statistical utilities and explicit SQL-metric reconciliation helpers."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy import stats
from statsmodels.stats.power import NormalIndPower
from statsmodels.stats.proportion import proportion_effectsize


@dataclass(frozen=True)
class ReconciliationResult:
    source_value: float
    recomputed_value: float
    difference: float
    within_tolerance: bool


def reconcile_metric(
    source_value: float,
    recomputed_value: float,
    tolerance: float = 1e-8,
) -> ReconciliationResult:
    """Compare a supplied SQL value with a test-only recomputation."""
    values = np.asarray([source_value, recomputed_value, tolerance], dtype=float)
    if not np.isfinite(values).all() or tolerance < 0:
        raise ValueError("Metric values must be finite and tolerance must be non-negative")
    difference = float(recomputed_value - source_value)
    return ReconciliationResult(
        source_value=float(source_value),
        recomputed_value=float(recomputed_value),
        difference=difference,
        within_tolerance=bool(np.isclose(source_value, recomputed_value, atol=tolerance, rtol=0)),
    )


def required_sample_size_two_proportions(
    baseline_rate: float,
    minimum_detectable_effect: float,
    alpha: float = 0.05,
    power: float = 0.8,
) -> int:
    """Per-arm n for a two-sided two-independent-proportions z-test."""
    values = np.asarray(
        [baseline_rate, minimum_detectable_effect, alpha, power], dtype=float
    )
    if not np.isfinite(values).all():
        raise ValueError("Sample-size inputs must be finite")
    if minimum_detectable_effect <= 0:
        raise ValueError("minimum_detectable_effect must be positive")
    treatment_rate = baseline_rate + minimum_detectable_effect
    if not 0 < baseline_rate < 1 or not 0 < treatment_rate < 1:
        raise ValueError("baseline_rate and baseline_rate + MDE must both be between 0 and 1")
    if not 0 < alpha < 1 or not 0 < power < 1:
        raise ValueError("alpha and power must be between 0 and 1")
    effect = abs(proportion_effectsize(baseline_rate, treatment_rate))
    solved = NormalIndPower().solve_power(
        effect_size=effect,
        power=power,
        alpha=alpha,
        ratio=1.0,
        alternative="two-sided",
    )
    if not np.isfinite(solved) or solved <= 0:
        raise ArithmeticError("The requested sample-size calculation did not converge")
    return int(np.ceil(solved))


def welch_mean_difference_ci(
    treatment: np.ndarray,
    control: np.ndarray,
    confidence_level: float = 0.95,
) -> tuple[float, float]:
    """Welch-Satterthwaite interval for treatment minus control mean."""
    treatment = np.asarray(treatment, dtype=float)
    control = np.asarray(control, dtype=float)
    if len(treatment) < 2 or len(control) < 2:
        raise ValueError("At least two observations per group are required")
    if not np.isfinite(treatment).all() or not np.isfinite(control).all():
        raise ValueError("Welch interval inputs must be finite")
    if not np.isfinite(confidence_level) or not 0 < confidence_level < 1:
        raise ValueError("confidence_level must be between 0 and 1")

    treatment_count = len(treatment)
    control_count = len(control)
    treatment_variance = np.var(treatment, ddof=1)
    control_variance = np.var(control, ddof=1)
    standard_error_squared = (
        treatment_variance / treatment_count
        + control_variance / control_count
    )
    difference = float(np.mean(treatment) - np.mean(control))
    if standard_error_squared == 0:
        # Both arms are constant. The interval is the observed difference.
        return difference, difference

    degrees_freedom = standard_error_squared**2 / (
        (treatment_variance / treatment_count) ** 2 / (treatment_count - 1)
        + (control_variance / control_count) ** 2 / (control_count - 1)
    )
    critical = stats.t.ppf(
        1 - (1 - confidence_level) / 2,
        degrees_freedom,
    )
    margin = float(critical * np.sqrt(standard_error_squared))
    return difference - margin, difference + margin
