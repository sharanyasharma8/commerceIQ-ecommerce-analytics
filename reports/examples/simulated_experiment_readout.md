# Simulated recommendation-placement experiment

**Status: SIMULATED ONLY. No live recommendation intervention took place.**

## Scenario and design

- **Control:** Standard product presentation without recommendation placement.
- **Treatment:** Product presentation with a simulated recommendation placement.
- **Primary outcome:** Purchase conversion per assigned session.
- **Assignment unit:** One randomized assignment per session.
- **Random seed:** 42.
- **Allocation:** 50% expected control and 50% expected treatment.

The scenario is hypothetical. Generated observations are not actual GA4 events or historical business results.

## Baseline and assumptions

- **Baseline purchase conversion:** 2.50%.
- **Baseline provenance:** Illustrative simulation assumption only, not an actual GA4 baseline.
- **Assumed treatment uplift:** +0.500 percentage points. This is a simulation input, not an observed effect.
- **Assumed treatment target:** 3.00%.
- **Assumed mean revenue per purchase:** USD 80.00.
- **Assumed revenue lognormal sigma:** 0.60.
- **Significance level:** 5%, two-sided.
- **Target statistical power:** 80%.
- **Required sample size:** 16,759 sessions per arm, 33,518 total.
- **Generated sample:** 40,000 sessions (19,853 control, 20,147 treatment).
- **Achieved power at the configured effect:** 86.44%.

## Randomization check

- Expected treatment share: 50.00%.
- Observed treatment share: 50.37%.
- Chi-square statistic: 2.1609.
- SRM p-value: 0.1416.
- Sample-ratio mismatch flagged at alpha: **No**.

## Primary outcome: purchase conversion

| Measure | Control | Treatment |
|---|---:|---:|
| Sessions | 19,853 | 20,147 |
| Purchase conversion | 2.44% | 2.97% |

- **Absolute difference (treatment minus control):** +0.525 percentage points.
- **Relative lift:** +21.50%.
- **95% Newcombe confidence interval:** +0.207 to +0.844 percentage points.
- **Two-sided two-proportion z-test p-value:** 0.001212.
- **Cohen's h:** 0.0324.
- **Statistically significant at alpha:** **Yes**.

The simulated result is a statistically significant positive purchase-conversion uplift and reaches the configured practical-effect threshold.

## Secondary funnel diagnostic: add-to-cart

- Control rate: 9.88%.
- Treatment rate: 10.36%.
- Difference: +0.481 percentage points.
- 95% Newcombe confidence interval: -0.110 to +1.072 percentage points.
- Two-sided p-value: 0.110558.

## Revenue guardrail

- Mean revenue per assigned session, control: USD 1.95.
- Mean revenue per assigned session, treatment: USD 2.33.
- Difference: USD +0.38.
- 95% Welch confidence interval: USD +0.08 to USD +0.67.
- Welch two-sample p-value: 0.013349.
- Test status: Welch two-sample t-test evaluated.

Purchase conversion is the primary outcome and is not duplicated as a guardrail. Add-to-cart is a secondary funnel diagnostic. A non-significant revenue result is not proof of equivalence or non-inferiority. Here the simulated revenue guardrail is statistically different, which is expected to vary across generated seeds and assumptions.

## Interpretation and limitations

- The simulated primary outcome is statistically significant and the absolute effect meets the configured threshold.
- Treatment uplift, allocation, revenue distribution and seed are simulation settings.
- The baseline above is an illustrative assumption. It was not read from the GA4 mart and must not be represented as an observed sample rate.
- The simulator assumes independent session assignments. Real deployments may have repeated sessions per user, interference, exposure failures and eligibility effects.
- The revenue test is a Welch mean comparison on a zero-inflated distribution. It is an illustrative guardrail, not a complete model of skewed ecommerce revenue.
- A real test requires pre-registered eligibility, exposure logging, attribution windows, sample size, stopping rules and a production randomization mechanism.

**No causal claim about recommendation placement is supported by this simulation.**

## Reproduction

```powershell
python -m commerceiq.experimentation.evaluation --baseline 0.025 --baseline-label "Illustrative simulation assumption only, not an actual GA4 baseline" --sessions 40000 --mde 0.005 --alpha 0.05 --power 0.80 --allocation 0.50 --seed 42 --output reports\examples\simulated_experiment.json --report reports\examples\simulated_experiment_readout.md
```
