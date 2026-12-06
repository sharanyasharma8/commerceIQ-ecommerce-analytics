# Simulated A/B experiment methodology

## Scope

**Hypothesis:** A revised product recommendation placement increases the probability that an assigned user adds at least one product to the cart.

This is a synthetic experiment exercise. It is not connected to GA4 data, historical commercial performance, or the business reporting pipeline. The generated observations are never loaded by the curated SQL analytics functions.

## Design and generation

- Randomisation unit: user. Each generated `user_id` occurs once and is assigned to exactly one variant.
- Allocation: configurable Bernoulli allocation probability; default 50% treatment.
- Reproducibility: NumPy `default_rng` and a fixed seed (default 42).
- Primary outcome: binary `add_to_cart` indicator at user level.
- Baseline: configurable control conversion rate (default 10%).
- Treatment response: control baseline plus the configured absolute MDE (default +1.5 percentage points).
- Guardrails: binary purchase conversion and revenue per assigned user.
- The simulator intentionally generates purchase conversion independently of the treatment assignment. It does not assume a cart uplift necessarily causes sales uplift.

## Sample size and power

Per-arm sample size uses `statsmodels.stats.power.NormalIndPower` and Cohen's h for two independent proportions, with a two-sided alpha of 5% and target power of 80% by default. Achieved power is also computed at the smaller observed arm size for the configured baseline/MDE. This calculation assumes independent user outcomes and a fixed sample size; it does not account for clustering, repeated exposures, sequential peeking or attrition.

## Evaluation

- Sample-ratio mismatch: chi-square goodness-of-fit against the configured allocation split.
- Primary outcome: two-sided two-proportion z-test; the effect is treatment minus control.
- Confidence interval: Newcombe interval for the difference between independent proportions.
- Effect size: absolute percentage-point difference, relative difference where defined, and Cohen's h.
- Revenue guardrail: Welch two-sample t-test and Welch-Satterthwaite confidence interval for revenue per assigned user.
- Purchase guardrail: two-proportion z-test and Newcombe confidence interval.
- Statistical significance: p-value below configured alpha.
- Practical significance: absolute primary effect reaches the configured practical threshold (defaults to the MDE). Both conditions are reported separately.

## Interpretation and caveats

A non-significant guardrail result is not evidence of equivalence or non-inferiority. Revenue is zero-inflated in the generator, so the Welch mean test is a simple illustrative guardrail, not a complete model of revenue distributions. A real experiment should pre-register the analysis window, eligibility rules, exposure logging, sample size, primary metric, guardrail thresholds and stopping rules. Consider robust/randomisation-based inference for highly skewed revenue.

Do not transfer synthetic p-values, conversion rates or revenue metrics into the weekly commercial report. The `is_simulated` flag is required by the evaluator as an additional separation check.
