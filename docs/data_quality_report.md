# Data quality and runtime status

## Current status

The original 13 table warehouse build was reported successful on 6 December 2026. It completed 16 statements, including three dataset declarations and 13 table builds.

The two version 1.1 funnel segment tables were added later. They still need a focused build and live checks.

The repository contains 25 SQL checks and an event item grain fixture. Automated validation checks the SQL source and the test structure. It does not run the warehouse queries.

No live counts, revenue totals, coverage rates, duplicate counts or parity results are recorded here until the queries have been run and their outputs reviewed.

## Run the checks

Use the project `commerceiq-ecommerce-analytics` and the US location.

1. Run `sql/97_profile_all.sql` to inspect the source tables and values.
2. Run `sql/99_build_funnel_segment_performance.sql` to create the two version 1.1 tables.
3. Run `sql/98_validate_all.sql` to execute the event item fixture and all 25 checks.
4. Review every result set. Save the job IDs and the returned values.

Do not rerun `sql/99_build_all.sql` for this validation pass. It rebuilds all 15 models.

## Data quality checks

| Check | Purpose |
|---|---|
| 01 | Find transaction IDs used by more than one purchase event. Review these as warnings. |
| 02 | Measure missing user, session and transaction identifiers. |
| 03 | Find invalid product identifiers and quantities. |
| 04 | Compare source purchase revenue with canonical transactions and daily totals. |
| 05 | Check event and item row counts and revenue grain. |
| 06 | Check identified session reach across funnel stages. |
| 07 | Check cohort months, retention values and denominators. |
| 08 | Find invalid financial values and missing amounts. |
| 09 | Check the logical key for each original mart. |
| 10 | Check the 66 column version 1.0 mart contract. |
| 11 | Compare the exact user and session key sets. |
| 12 | Report timestamp ties and funnel stage order issues. |
| 13 | Report conflicting product names, brands and categories. |
| 14 | Compare source and model transaction identifiers. |
| 15 | Check cohort and observed window RFM calculations. |
| 16 | Check event dates and the source date window. |
| 17 | Check item parent keys and item offsets. |
| 18 | Compare item revenue with order revenue. A difference needs review. |
| 19 | Check that every source field used by the models exists. |
| 20 | Report repeated event parameter keys. |
| 21 | Check the 14 column version 1.1 mart contract. |
| 22 | Check the session category pair and segment mart grain. |
| 23 | Check category attribution and missing categories. |
| 24 | Check segment counts and rate calculations. |
| 25 | Reconcile distinct sessions and funnel stages to the original funnel. |

The event item fixture shows why event revenue must not be summed after item rows are expanded. It uses a small controlled example and is not a source data result.

## Result rules

- PASS means the query returned the expected result.
- FAIL means the affected model or metric needs to be corrected.
- WARN means the source contains a condition that should be measured and disclosed.
- REVIEW means the values need an explanation before they can be used.
- UNAVAILABLE means the query has not run or the result was not saved.

A successful query job does not mean every data quality check passed. Empty exception result sets count as a pass only when the query ran successfully.

## Modelling rules

Event revenue stays at event or transaction grain. Item revenue stays at item grain. Refunds are checked but are not subtracted from gross purchase revenue.

A session uses both `user_pseudo_id` and `ga_session_id`. A transaction needs a non empty transaction ID.

Funnel measures describe stage reach. They do not prove event order. A session can appear in more than one product category, so category totals are session category pairs rather than unique sessions.

First user source and medium describe how the user was first acquired. They are not session attribution.

Cohorts use the first purchase observed in the sample window. RFM values describe the same observed window and are not lifetime values.

## Automated source checks

The latest completed branch checks report 83 Python tests passed on Python 3.10, 3.11 and 3.12. The SQL source validator passed 216 checks. The dashboard source validator passed 767 checks.

These checks confirm the source code, SQL definitions, data contracts and report definitions. They do not represent live query results. The 25 data quality queries and cloud benchmark still need to run against the actual project.

## Evidence record

| Item | Current status |
|---|---|
| Original 13 table build | Reported successful on 6 December 2026 |
| Six version 1.0 marts | Included in the original build record |
| Version 1.1 bridge and mart | Focused live build required |
| Source profiling | Run and review required |
| 25 SQL checks | Run and review required |
| GCS snapshot export | Run and inspect the manifest |
| Staging parity | Run after baseline and optimised staging builds |
| SQL performance metrics | Capture from actual query jobs |
| Dashboard refresh | Complete in the desktop report tool |
| SQL and DAX reconciliation | Run and record actual differences |
| Screenshots and PBIX | Create after the report is refreshed and reviewed |

Record the date, job ID, source mode, date window and actual result for every runtime check. Keep the output files with the release notes. Do not replace missing results with sample values.
