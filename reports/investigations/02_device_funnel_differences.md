# Investigation 2 — Device-level shopping funnel differences

**Status: Awaiting authenticated Python read of the materialised source marts**

**Exact blocker:** Account 1 has materialised all six marts in BigQuery Sandbox project `commerceiq-ecommerce-analytics`. Account 1's latest branch head is `7aa84855de2c907285861c6754ea32293289b88d`; it includes `sql/97_profile_all.sql` for the five source profilers and the strengthened `sql/98_validate_all.sql`. Neither current script has yet been run/reviewed against the already-materialised tables. This Python execution environment has no Google ADC identity, the BigQuery connector is disabled by the account administrator, and no actual mart export is attached. The Python read has not been run here; no numerical GA4 finding is asserted. See `docs/round3_actual_data_execution.md` for the direct BigQuery and PowerShell export routes.

## Business question

At which shopping-funnel stages do session-based rates differ by device, and where should the journey be investigated?

## Initial observation

Pending execution against the curated funnel mart. No synthetic fixture values are represented as GA4 findings.

## Hypothesis

One or more device categories may have weaker conversion at specific funnel transitions, indicating possible journey friction that merits further investigation.

## Data used

Account 1 `mart_funnel_performance`: `event_date`, `device_category`, `operating_system`, `browser`, session and stage counts, plus SQL-defined `view_to_cart_rate`, `cart_to_checkout_rate`, `checkout_to_purchase_rate`, and `session_purchase_conversion_rate`.

## Analytical method

1. Preserve the source funnel rates and stage denominator counts.
2. Pivot the SQL transition rates by device and stage.
3. Compare the median of source-row SQL-provided rates by device as a descriptive summary; do not rebuild a weekly rate from unweighted percentages.
4. Review the source grain of event date, device, operating system and browser when investigating the gap.

## Numerical results

**Pending BigQuery execution.** The executable report produces a device-by-stage comparison and a sample of source rows with denominators.

## Data-quality caveats

- The funnel is session-based. One session can reach multiple stages; counts are not mutually exclusive.
- Sessions missing either component of the `(user_pseudo_id, ga_session_id)` key are not identified sessions.
- Purchases without an identified session can remain in daily/transaction-based marts but cannot be assigned to a device session segment.
- Traffic source, geography, new/returning mix and consent or measurement loss may confound raw device comparisons.
- Medians across source rows are descriptive and not the aggregate rate across the full period.

## Business interpretation

Use the matrix to find the stages and devices with relatively low rates, then verify source date coverage and denominators before interpreting the differences as experience issues.

## Practical recommendation

Investigate the largest like-for-like device-stage gaps first. Confirm event instrumentation and eligible-session counts, then inspect the affected journey before proposing a controlled UX change.