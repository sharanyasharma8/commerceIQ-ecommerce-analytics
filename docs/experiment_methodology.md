# Simulated recommendation-placement experiment

## Purpose and status

This is a hypothetical recommendation-placement experiment. No production recommendation placement, random assignment or intervention took place. All generated arm outcomes are synthetic and must remain separate from historical GA4 reporting.

- **Control:** standard product presentation without recommendation placement.
- **Treatment:** product presentation with a simulated recommendation placement.
- **Primary outcome:** session purchase conversion, defined as sessions with a purchase divided by assigned sessions.
- **Assignment unit:** one eligible session. Each generated session is assigned once.
- **Randomization:** independent Bernoulli assignment with configurable allocation, 50% treatment by default.
- **Reproducibility:** NumPy `default_rng`, fixed seed 42 by default.

## Baseline and simulation assumptions

When no explicit baseline is supplied, the command reads `mart_daily_kpis` through the existing BigQuery reader or local mart loader. It calculates the observed sample session purchase rate by weighting each daily SQL `purchase_conversion_rate` by that date's `sessions`:

`SUM(purchase_conversion_rate * sessions) / SUM(sessions)`

This is consistent with the daily SQL rate definition, which is purchase sessions divided by identified sessions. The report records source rows, date coverage and the session denominator. This observed historical rate is only a planning baseline. It does not provide randomized experiment observations.

The treatment uplift or minimum detectable effect (MDE) is an explicit simulation assumption. The default absolute MDE is 0.5 percentage points. It is not estimated from the GA4 sample. The target treatment rate is baseline plus MDE. The default simulated sample size is 50,000 sessions.

Add-to-cart is generated as a secondary diagnostic at a configurable rate. Revenue per assigned session is generated from a lognormal purchase amount and is zero for sessions without a purchase. The mean purchase amount and lognormal spread are simulation assumptions, not estimates of GA4 revenue.

When no warehouse baseline is available, a baseline can be provided explicitly with `--baseline`. The report labels it as a user-supplied simulation assumption, not a measured GA4 value.

## Power and statistical evaluation

- Two-sided significance level: 5% by default.
- Target power: 80% by default.
- Required sample size: per-arm calculation for two independent proportions using Cohen's h and `NormalIndPower`.
- Achieved power: recalculated using the smaller observed arm and configured MDE.
- Primary test: two-sided two-proportion z-test for purchase conversion.
- Absolute effect: treatment purchase rate minus control purchase rate.
- Relative lift: absolute difference divided by the control rate, when defined.
- Confidence interval: 95% Newcombe interval for the difference in independent proportions.
- Effect size: Cohen's h.
- Randomization check: chi-square sample-ratio-mismatch test against the configured allocation.
- Revenue guardrail: Welch two-sample test and Welch-Satterthwaite confidence interval for revenue per assigned session.
- Add-to-cart: secondary two-proportion diagnostic, not the primary outcome.

Purchase conversion is the primary outcome, so it is not duplicated as a separate purchase guardrail. Add-to-cart provides a secondary funnel diagnostic and revenue is the commercial guardrail. A non-significant result does not establish equivalence or non-inferiority.

## Interpretation limits

The simulation assumes independent session assignments. It does not model multiple sessions from one user, cross-session interference, incomplete exposures, attribution failures, sequential peeking or attrition. A real experiment must pre-register eligibility, exposure logging, attribution windows, randomization, the primary metric, sample size, guardrails and stopping rules. The Welch mean test is an illustrative revenue guardrail for a zero-inflated distribution, not a complete model of skewed ecommerce revenue.

Do not copy simulated outcomes, p-values, confidence intervals or revenue values into the historical GA4 investigations or weekly report.

## Reproduction

Read the historical baseline from the six-mart export folder or the existing BigQuery table reader:

```powershell
$env:BIGQUERY_PROJECT = "commerceiq-ecommerce-analytics"
python -m commerceiq.experimentation.evaluation --source bigquery --contract config\metric_contract.example.json --sessions 50000 --mde 0.005 --alpha 0.05 --power 0.80 --allocation 0.50 --seed 42 --output reports\examples\simulated_experiment.json --report reports\examples\simulated_experiment_readout.md
```

For genuine local exports, use:

```powershell
python -m commerceiq.experimentation.evaluation --source local --input-dir data\curated --contract config\metric_contract.example.json --sessions 50000 --mde 0.005 --seed 42 --output reports\examples\simulated_experiment.json --report reports\examples\simulated_experiment_readout.md
```

For a smoke test or a deliberately assumed baseline, pass it explicitly:

```powershell
python -m commerceiq.experimentation.evaluation --baseline 0.025 --baseline-label "Illustrative assumption only, not GA4 source data" --sessions 30000 --mde 0.005 --seed 42 --output reports\examples\simulated_experiment.json --report reports\examples\simulated_experiment_readout.md
```

The JSON and Markdown outputs are labelled simulated. The Python command never adds them to historical business reporting.
