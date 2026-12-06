# Investigation 2 — Device-level shopping funnel differences

**Status: Awaiting authoritative SQL output**

**Execution status:** Not run against historical business data. No Account 1 device-funnel output or SQL contract was present in the target repository. No numerical finding is asserted here.

## Business question

At which supplied funnel stages do shopping journeys differ by device, and where should the experience be investigated?

## Initial observation

Pending execution against the curated `device_funnel` output.

## Hypothesis

One or more devices may have weaker conversion at specific funnel stages, indicating potential journey friction that merits investigation.

## Data required

The authoritative output must provide device category, funnel stage, stage user count and SQL-defined stage conversion rate.

## Analytical method

1. Preserve the SQL stage rates and denominators.
2. Pivot rates by device and stage to make like-for-like differences visible.
3. Report descriptive comparisons only; no adjusted causal device effect is inferred.

## Numerical results

**Not available.** The required historical device-funnel output was not present. Results will be populated by `scripts/run_investigations.py` when authoritative outputs are supplied.

## Appropriate tables

The executable report will include a device-by-stage rate matrix and the source rows with user counts.

## Data-quality caveats

Confirm that stage definitions, eligibility populations, date windows and denominators match across devices. Traffic source, geography, new/returning mix and consent or measurement loss can confound comparisons.

## Business interpretation and practical recommendation

Pending source-backed results. Once executed, investigate the largest like-for-like stage gaps, validate instrumentation and denominator rules, and inspect the affected device journey before proposing a controlled UX change.
