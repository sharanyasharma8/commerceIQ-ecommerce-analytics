# Device-level shopping funnel differences

**Data status:** The analysis method and report generator are implemented. Source-backed numerical results are pending execution against the materialised funnel and device marts. No fixture values are presented as historical sample findings.

## Business question

At which shopping-funnel stages do session-based rates differ by device, and where should the journey be investigated?

## Initial observation

Pending execution against the curated funnel and device marts.

## Hypothesis

One or more device categories may have weaker conversion at specific funnel transitions, indicating possible journey friction that merits further investigation.

## Data used

- `mart_funnel_performance`: `event_date`, `device_category`, `operating_system`, `browser`, session and stage counts, and SQL-defined transition rates.
- `mart_device_performance`: full-window session, user, purchase, transaction, revenue and conversion measures by device dimensions.

## Analytical method

1. Preserve source funnel rates and their stage denominators.
2. Compare SQL transition rates by device and stage.
3. Compare the median of source-row SQL rates by device as a descriptive summary. Do not rebuild a weekly rate from unweighted percentages.
4. Review source date coverage and denominators before interpreting a device gap.

## Numerical results

Pending execution against the actual curated marts. The report generator produces a device-by-stage comparison and denominator context.

## Data-quality caveats

- The funnel is session-based. One session can reach multiple stages, so counts are not mutually exclusive.
- Sessions missing either component of the session key are not identified sessions.
- Purchases without an identified session cannot be assigned to a device segment.
- Traffic source, geography, new/returning mix and measurement loss may confound raw device comparisons.
- Medians across source rows are descriptive and are not aggregate rates across the full period.

## Business interpretation

Use the matrix to find stages and devices with relatively low rates, then verify source date coverage and denominators before interpreting differences as experience issues.

## Practical recommendation

Investigate the largest like-for-like device-stage gaps first. Confirm event instrumentation and eligible-session counts, then inspect the affected journey before proposing a controlled UX change.