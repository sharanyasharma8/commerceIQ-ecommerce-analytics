# Simulated experiment method

## Learning goal

This exercise practises how to plan and evaluate a two group experiment. It uses generated observations and does not measure real users or source performance.

Example hypothesis. A different recommendation placement may increase the share of assigned users who add an item to the cart.

## Design

- Randomisation unit. One user is assigned to one variant.
- Allocation. The treatment share is configurable and defaults to 50 percent.
- Reproducibility. A fixed random seed makes each simulation repeatable.
- Primary measure. Whether a user adds at least one item to the cart.
- Baseline. The control rate defaults to 10 percent.
- Minimum detectable effect. The default treatment difference is 1.5 percentage points.
- Guardrails. Purchase conversion and revenue per assigned user.
- The simulator keeps the purchase guardrail independent of treatment assignment.

The observations are synthetic. They are never loaded into the warehouse models.

## Sample size and power

The sample size calculation uses Cohen's h for two independent proportions. The default settings are a two sided alpha of 5 percent and target power of 80 percent.

The calculation assumes independent user outcomes and a fixed sample size. It does not model repeated exposures, clustering, sequential checks or user loss.

## Evaluation

- Sample ratio check. Compare the observed allocation with the configured split.
- Primary measure. Run a two proportion test and calculate a confidence interval.
- Effect size. Report the absolute difference, relative difference and Cohen's h.
- Revenue guardrail. Compare revenue per assigned user with a Welch test and confidence interval.
- Purchase guardrail. Compare purchase conversion with a two proportion test.
- Statistical significance and practical significance are reported separately.

## Interpretation

A non significant guardrail result does not prove equivalence. Revenue values are generated with many zeros, so the Welch test is an illustrative check rather than a complete model of the distribution.

A real experiment would need clear eligibility rules, exposure logging, a fixed analysis window, a primary measure, guardrail limits and stopping rules.

Do not use simulated rates, p values or revenue values as source results. The evaluator requires the `is_simulated` flag to keep generated data separate from the actual event sample.
