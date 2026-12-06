# Simulated experiment readout — recommendation placement

**Status: SIMULATED ONLY.** The 20,000 user-level observations in this report were generated with seed 42. They are not GA4 events, actual customer behaviour or historical business performance.

## Design

- Randomisation unit: one assignment per user_id.
- Control cart-conversion baseline: **10.0%**.
- Configured treatment target: **11.5%** (absolute minimum detectable effect: **1.50 percentage points**).
- Allocation: **50% / 50%** expected.
- Primary test: two-sided two-proportion z-test, alpha **5%**.
- Target power: **80%**.

## Assignment and power

| Measure | Result |
|---|---:|
| Total assigned users | 20,000 |
| Control users | 9,938 |
| Treatment users | 10,062 |
| Observed treatment share | 50.31% |
| SRM chi-square | 0.7688 |
| SRM p-value | 0.3806 |
| SRM flagged | No |
| Required sample size | 6,687 per arm (13,374 total) |
| Achieved power at configured MDE | 92.87% |

No evidence of sample-ratio mismatch was detected at the 5% threshold.

## Primary outcome — add to cart

| Measure | Control | Treatment |
|---|---:|---:|
| Add-to-cart conversion | 10.052% | 11.389% |

**Absolute effect:** +1.337 percentage points  
**Relative effect:** +13.30%  
**95% Newcombe confidence interval:** +0.480 to +2.195 percentage points  
**Two-sided p-value:** 0.00225  
**Cohen's h:** 0.0432

**Statistical interpretation:** The uplift is statistically significant at alpha 5%; the confidence interval excludes zero.

**Practical interpretation:** The observed +1.337 percentage-point effect is smaller than the preconfigured +1.50 percentage-point practical threshold. The experiment therefore shows statistical evidence of a positive effect, but does **not** meet the configured practical-effect threshold.

## Guardrails

| Guardrail | Control | Treatment | Difference | 95% confidence interval | p-value |
|---|---:|---:|---:|---:|---:|
| Purchase conversion | 2.395% | 2.336% | -0.059 pp | -0.482 to +0.363 pp | 0.7825 |
| Revenue per assigned user | $1.892 | $1.754 | -$0.137 | -$0.526 to +$0.252 | 0.4895 |

Neither guardrail difference is statistically significant. This is not proof of equivalence or non-inferiority. Revenue is zero-inflated in the simulator; the Welch test is a simple illustrative mean guardrail, not a complete model of skewed revenue.

## Conclusion

The simulated experiment detects a statistically significant positive add-to-cart difference. Its effect is below the configured practical threshold, and neither purchase conversion nor revenue per assigned user shows a statistically significant difference. This readout is a demonstration of the statistical pipeline only. It must not be merged into the weekly report or interpreted as a finding about the GA4 sample.

## Reproduction

\`\`\`bash
python -m commerceiq.experimentation.evaluation --users 20000 --baseline 0.10 --mde 0.015 --seed 42 --output reports/examples/simulated_experiment.json
\`\`\`
