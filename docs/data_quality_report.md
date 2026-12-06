# Data quality report

## Runtime acceptance status: 7 December 2026

### Release decision

**Runtime data-quality acceptance: UNAVAILABLE.** PR #8 and PR #9 have been integrated into `main`, but no current BigQuery result sets or query job IDs are recorded. No source counts, revenue totals, key-coverage values, mart uniqueness outcomes or live schemas are claimed.

The 13 model tables were previously reported as materialized successfully in the user's BigQuery Sandbox project on 2026-12-06. Do not rebuild them for this final validation pass. The latest strengthened validation batch must be run against those existing tables. The additive funnel-segmentation bridge and mart are not part of that historical materialization record and require the focused build before their checks can run.

### Runtime access limitation

The current execution host is Linux. It has no Windows Power BI Desktop, Google Cloud CLI (`gcloud`), BigQuery CLI (`bq`), PowerShell, Google Application Default Credentials files, or installed Python BigQuery/auth client libraries. The provider-native BigQuery integration is not available to this session. No BigQuery job has been submitted from this environment, so no source profile, focused build or validation result can be claimed.

The shortest required external action is to run the documented profile, focused build and validation scripts in BigQuery Studio under project `commerceiq-ecommerce-analytics`, retain the real job IDs and all result sets, then use an authenticated Windows Power BI Desktop session to refresh the seven imported tables, execute the DAX reconciliation queries, capture the four rendered pages and save the genuine PBIX.

### Implementation integration and automated checks

PR #8 merged into `main` at `9e81f0dae5e298da9b8865392915c3c2741c84cd`. PR #9 merged at `1936adbbb7337c6e4f09398aaf8180426ce524f3`.

The merged-main workflows passed:
- [185 SQL source checks](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/actions/runs/47709553646).
- [62 Python tests on Python 3.10, 3.11 and 3.12](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/actions/runs/47709553621).
- [767 Power BI source checks](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/actions/runs/47709553647).

These checks verify source consistency and automated tests. They do not execute BigQuery, produce historical Python findings or refresh Power BI Desktop.

### One-time execution path: validate existing marts

In BigQuery Studio, select GoogleSQL, project `commerceiq-ecommerce-analytics`, and the existing US dataset location:

1. For the existing warehouse, run **`sql/97_profile_all.sql`** once. It now contains six profiler modules. The new funnel-segmentation profiler returns separate metadata and value-coverage result sets, so inspect all seven result sets. The metadata-only inventories remain metadata-only; value queries retain the fixed 2020-11-01 through 2021-01-31 window.
2. For the additive extension, run **`sql/99_build_funnel_segment_performance.sql`** once. It creates only `int_session_funnel_segments` and `mart_funnel_segment_performance`; it does not rebuild the original 13 tables.
3. Run **`sql/98_validate_all.sql`** once. It executes the four fixture assertions and the 25 numbered validation queries against the existing warehouse plus the newly built extension. The validation batch includes source-reconciliation checks and may scan the three-month public source window; review the bytes-processed estimate before running.
4. In BigQuery's **All results** panel, inspect every returned result set. Copy/export the actual rows, and record the query job IDs. Do not rely only on the overall “Query completed” indicator.

Do **not** run `sql/99_build_all.sql` for this pass. That file is the initial/rebuild entry point, not a validation step.

### Current evidence register

| Evidence item | Required evidence | Current status | Actual value |
|---|---|---|---|
| Prior model materialization | Build job ID and 16-statement completion record | Recorded historically; job ID not present | 2026-12-06; 3 dataset declarations + 13 table builds; user-reported SUCCESS |
| Current source profiling | Seven result sets from six profiler modules in `97_profile_all.sql` | UNAVAILABLE | Not executed / results not provided |
| Current 25-check validation | All 25 validation result sets from `98_validate_all.sql` | UNAVAILABLE | Not rerun after latest strengthening |
| Source event rows and event names | Event inventory output | UNAVAILABLE | No count claimed |
| Source item rows and item-field coverage | Nested parameter/item coverage output | UNAVAILABLE | No count claimed |
| Missing user/session/transaction identifiers | Identifier coverage output | UNAVAILABLE | No percentages or counts claimed |
| Canonical transaction counts | Transaction coverage and revenue test | UNAVAILABLE | No count claimed |
| Source → canonical transaction revenue | Validation check 04 | UNAVAILABLE | No totals or difference claimed |
| Canonical transaction → daily mart revenue | Validation check 04 | UNAVAILABLE | No totals or difference claimed |
| Source/model session-key equality | Validation check 11 | UNAVAILABLE | No set-difference counts claimed |
| Source/model transaction-ID equality | Validation check 14 | UNAVAILABLE | No set-difference counts claimed |
| Item parent, offset, and row preservation | Validation checks 05 and 17 | UNAVAILABLE | No runtime status claimed |
| Item-versus-order revenue | Validation check 18 | UNAVAILABLE | Must be REVIEW when available amounts differ; UNAVAILABLE when inputs are missing |
| Six mart logical-key uniqueness | Validation check 09 | UNAVAILABLE | Static SQL reviewed; live duplicate groups not known |
| Six-mart schema and 66 columns/types | Validation check 10 | Static PASS only | 66 expected contract tuples match the checked-in schema test; live BigQuery schema result not available |
| Cohort and RFM cutoff/denominators | Validation checks 07 and 15 | UNAVAILABLE | No cohort/RFM result values claimed |
| Event/item regression fixture | Four ASSERT statements in validation batch | Static PASS only | Fixture code is present; latest runtime assertion completion is not available |

### Static release checks completed on the branch

- Six profiler modules are included in `sql/97_profile_all.sql`. The five original queries retain their methodology, and the new profiler returns two result sets for category/acquisition schema inventory and value coverage.
- All 25 query bodies in `sql/98_validate_all.sql` match their standalone files after substituting `YOUR_GCP_PROJECT` with `commerceiq-ecommerce-analytics`.
- The validation batch contains one event/item fixture with four assertions and exactly 25 numbered tests.
- The frozen v1.0 contract contains 66 mart column/type tuples and matches the schema-contract test without changing any consumer-facing names or types.
- The SQL assets are checked by GitHub Actions. The prior main-branch run passed **125 static checks** against the original 13 model builds, five profilers, 20 tests and six-mart 66-column v1.0 contract: [baseline SQL source validation run](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/actions/runs/47695544949). It predates this extension. The current pull-request SQL workflow passed **185 static source checks** across 15 model builds, six profiler modules, the fixture, 25 validation queries, the original 66-column v1.0 contract and the 14-column v1.1 extension: [PR SQL source validation run](<https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/actions/runs/47700841794>). The job log explicitly states that no BigQuery query was executed. These checks validate source structure and consistency only; they do not establish live data-quality results.

- Cross-layer automated checks passed on source snapshot `7151b5e910ed1edf81f13eb5835d1496997c99cf`. The subsequent commits changed only release-documentation text and evidence links, not SQL, Python or Power BI source files: Python reported **62 tests passed on each of Python 3.10, 3.11 and 3.12**, and Power BI source validation reported **671 checks passed** across six mart schemas, two date dimensions, four relationships, 43 measures, four pages and 36 visuals. See the [Python run](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/actions/runs/47695544907) and [Power BI run](https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/actions/runs/47695544844). These checks validate the code, fixtures and source definitions. They do not execute the BigQuery profiling/validation queries or refresh and render the report in Power BI Desktop.

### Result classification rules

- **PASS:** the specific check returned the expected values under its documented rule. Empty exception-only result sets are PASS only after the query was actually executed.
- **FAIL:** stop release acceptance for the affected output until the cause is corrected and the check rerun.
- **WARN:** preserve and quantify missing identifiers, duplicate IDs, or source-quality limitations; do not silently impute or suppress them.
- **REVIEW:** investigate item/order revenue differences and other ambiguous source semantics; do not force equality without an evidenced business rule.
- **UNAVAILABLE:** the query has not been run or its result set/job evidence is absent. It is not a PASS.




## Funnel-segmentation extension v1.1

**Implementation status:** SQL and documentation are added on the focused branch.  
**Runtime status:** **UNAVAILABLE** in this session. No live source schema result, category coverage, acquisition coverage, segment table, validation result, reconciliation value, or BigQuery job ID is claimed.

### Attribution and source-field scope

The existing staging model maps GA4 `traffic_source.source` and `traffic_source.medium` to `first_user_source` and `first_user_medium`. Google documents `traffic_source` as the source that first acquired the user. It does not change when the user later arrives from another campaign, so these new mart dimensions are explicitly first-user dimensions, not session attribution. See the [GA4 BigQuery export schema](https://support.google.com/analytics/answer/7029846).

The added source profiler inventories primary and optional item category paths, device paths, first-user traffic-source paths, and optional collected-event/session-last-click paths across the exact 2020-11-01 through 2021-01-31 daily tables. It also measures actual value coverage for `items.item_category`, device category, first-user source/medium, and event-parameter source/medium candidates. Optional paths are reported from metadata rather than referenced directly by the model. The mart uses only the existing staged primary category, device category and first-user source/medium fields.

### New static test scope

The extension adds five numbered checks after the original 20:

| Check | Purpose | Runtime status |
|---|---|---|
| `21_funnel_segment_schema_contract.sql` | Verify all 14 extension columns and BigQuery types. | UNAVAILABLE |
| `22_funnel_segment_grain.sql` | Check the mart segment key and session-category bridge key for duplicates. | UNAVAILABLE |
| `23_funnel_segment_category_nulls.sql` | Check source category attribution and preservation of NULL-category segment rows. | UNAVAILABLE |
| `24_funnel_segment_metric_checks.sql` | Check stage counts, rate calculations, and observed first-user source/medium coverage. | UNAVAILABLE |
| `25_funnel_segment_reconciliation.sql` | Reconcile distinct sessions and each stage across categories to the original general funnel at event-date/device-category grain. | UNAVAILABLE |

The original six-mart v1.0 contract remains 66 columns and is unchanged. The extension is a separate 14-column v1.1 contract. Category counts are not additive because a session may be associated with more than one primary category. The reconciliation test therefore uses distinct session keys across the category bridge, not a sum of category-level counts.

### Single required runtime action

No authenticated BigQuery query execution is recorded for this release pass. Do not rerun the full warehouse build. In BigQuery Studio, select GoogleSQL, project `commerceiq-ecommerce-analytics`, and the existing US dataset location. Run the profile batch first, then the focused extension build, then the validation batch. Preserve the job ID for each script and all seven profile result sets, four fixture assertion outcomes, and 25 validation result sets. Attach or export those actual results for review.

### Extension evidence register

| Evidence item | Required evidence | Current status | Actual value |
|---|---|---|---|
| Source schema paths | Metadata result for item categories, devices, first-user, collected-event and session-last-click fields | UNAVAILABLE | Not executed |
| Category/device/acquisition coverage | Value-coverage result from the new profiler | UNAVAILABLE | No counts or rates claimed |
| Focused model build | BigQuery job ID and successful creation of the two extension tables | UNAVAILABLE | Not executed; SQL CI validates source text only |
| Extension schema | 14-column INFORMATION_SCHEMA test | Static PASS only | 14 expected column/type tuples checked in source validation; live table schema remains UNAVAILABLE |
| Segment logical grain | Unique mart dimension key and unique session-category pair | UNAVAILABLE | Not executed |
| Category attribution and NULLs | Source-category anti-join and NULL-category segment count comparison | UNAVAILABLE | Not executed |
| Stage counts and rates | Non-negative counts, stage reach bounded by sessions, exact SAFE_DIVIDE rate results | UNAVAILABLE | Not executed |
| First-user acquisition coverage | Non-null source and medium counts over identified sessions | UNAVAILABLE | No coverage values claimed |
| General funnel reconciliation | Distinct session and stage counts matched by date/device category | UNAVAILABLE | No comparison values claimed |

## Validation matrix

| Check | Script | Expected behaviour / failure criteria | Execution evidence | Actual result / status |
|---|---|---|---|---|
| Live source schema inventory | `00_profiling/00_schema_inventory.sql` | Report nested field paths and coverage across daily event tables. | Not included in recorded validation batch. | Pending execution. |
| Required source schema gate | `90_tests/19_required_source_field_schema.sql` | Every referenced source field path must exist across the daily source tables. | Prior version ran in the recorded batch; current version now includes float/double event-param fields and requires rerun. | Prior result set not reviewed; current result pending. |
| Event names, counts, dates | `00_profiling/01_event_inventory.sql` | Actual event names, counts, users, and first/last dates within the source window. | Not included in recorded validation batch. | Pending execution; no event counts claimed. |
| User/session/transaction/device/acquisition/revenue field coverage | `00_profiling/02_identifier_coverage.sql` | Return observed non-null counts by field family. | Not included in recorded validation batch. | Pending execution. |
| Parameter and all item-field value coverage | `00_profiling/03_nested_parameter_item_coverage.sql` | Return actual typed parameter values and completeness for all item attributes used by SQL. | Expanded after recorded batch; profiling script not run. | Pending execution. |
| Exact duplicate source rows | `00_profiling/04_source_duplicate_rows.sql` | Identify identical source records by date table. | Not included in recorded validation batch. | Pending execution. |
| Duplicate event parameters | `90_tests/20_duplicate_event_parameter_keys.sql` | Report repeated keys within an event; ambiguous values are WARN for review. | Prior version executed in recorded batch; outputs not reviewed. | Result set pending review. |
| Duplicate transaction identifiers | `90_tests/01_duplicate_transaction_ids.sql` | Report transaction IDs present on multiple purchase events as WARN for investigation; this does not prove duplicate delivery. | Current result set not available. | Pending execution and review; do not classify as FAIL by count alone. |
| Missing user/session IDs | `90_tests/02_missing_identifiers.sql`, `11_session_key_coverage.sql` | Quantify missing IDs; session model must match the exact complete pair set. | Prior version executed; exact set test strengthened and batch updated. | Current validation pending rerun. |
| Transaction identifier coverage | `90_tests/14_transaction_identifier_coverage.sql` | Source/model transaction ID sets must match; model key must be unique. Missing/duplicate source IDs WARN. | Prior version executed; exact set test strengthened and batch updated. | Current validation pending rerun. |
| Product IDs and quantities | `90_tests/03_invalid_product_identifiers.sql` | Negative item quantity FAIL; missing product ID/quantity WARN. | Prior version executed in recorded batch; output not reviewed. | Result set pending review. |
| Product catalogue consistency | `90_tests/13_product_catalog_consistency.sql` | Report IDs with multiple observed names, brands, or primary categories. | Prior version executed in recorded batch; output not reviewed. | Result set pending review. |
| Source/model/daily gross revenue reconciliation | `90_tests/04_purchase_revenue_reconciliation.sql` | Source, transaction, and daily mart totals must agree within USD 0.01 under the same canonical event rule. | Prior version executed in recorded batch; output not reviewed. | Actual amounts/delta/status pending. |
| Item/order revenue diagnostic | `90_tests/18_item_vs_order_revenue_diagnostic.sql` | MATCH within USD 0.01, REVIEW when amounts differ, UNAVAILABLE for null inputs. | Prior version executed in recorded batch; output not reviewed. | Review outcomes pending. |
| Event/item row preservation | `90_tests/05_event_item_multiplication.sql`, `17_item_grain_integrity.sql` | Event rows/revenue and item-position count must be preserved; each item must have a valid parent and offset. | Prior version executed; item linkage/offset validation strengthened and batch updated. | Current validation pending rerun. |
| Funnel event reach | `90_tests/06_funnel_event_coverage.sql` | Identified session reach cannot exceed event rows; zero-stage coverage is WARN. | Prior version executed in recorded batch; output not reviewed. | Result set pending review. |
| Funnel timestamp diagnostics | `90_tests/12_funnel_event_sequence_diagnostics.sql` | Report inversions/ties as WARN; never assert exact device-side order from timestamp ties. | Prior version executed in recorded batch; output not reviewed. | Result set pending review. |
| Cohort calculations | `90_tests/07_invalid_cohort_calculations.sql`, `15_customer_rfm_cohort_quality.sql` | Cohort rates/denominators/month offsets must reconcile; month-zero retention must be 100%; RFM snapshot/keys/recency/frequency valid. | Prior version executed; cutoff and denominator checks strengthened and batch updated. | Current validation pending rerun. |
| Financial null/negative checks | `90_tests/08_financial_value_checks.sql` | Negative purchase/refund/item prices or revenue FAIL; null purchase/refund amounts, item revenue, and item prices WARN. USD and local refund nulls are reported separately; refund amounts are diagnostic only. | Prior version executed in recorded batch; output not reviewed. | Result set pending review. |
| Event-date validity | `90_tests/16_event_date_validity.sql` | Null, unparsable, or out-of-window event dates FAIL. | Prior version executed in recorded batch; output not reviewed. | Result set pending review. |
| Mart logical grain | `90_tests/09_mart_grain_checks.sql` | All six mart primary logical keys must be unique. | Prior version executed in recorded batch; output not reviewed. | Result set pending review. |
| Mart schema contract | `90_tests/10_mart_schema_contract.sql` | All 66 expected columns/types exist with no extras. No rows means schema PASS. | Prior version executed in recorded batch; output not reviewed. | Result set pending review. |
| Event/item revenue multiplication fixture | `95_fixtures/fixture_event_item_grain.sql` | Demonstrate event revenue stays 125 before and after a safe event-grain sum; naïve post-UNNEST sum is 225. | Prior version executed in recorded batch. | Script execution recorded; assertion outcomes not separately retained. |

## Financial and funnel safeguards

1. Event-level purchase revenue remains in `stg_events` and canonical transaction rows. Item-level revenue remains in the event-item and canonical transaction-item models. Never sum event revenue after item unnesting.
2. Purchase events without transaction IDs remain in event counts and session purchase reach where session IDs exist; they do not create transaction rows or transaction revenue.
3. Refund value is staged and checked but is not deducted from gross purchase revenue. No net-revenue mart KPI is published.
4. Sessions use the pair `(user_pseudo_id, ga_session_id)`. Incomplete pairs remain in staging and are not assigned fabricated session keys.
5. Funnel metrics are overlapping session-stage reach ratios. Timestamp ties and missing batch-order fields prevent exact device-side sequencing.
6. Cohorts are based on first purchase observed within the short sample window, not lifetime-first; later cohorts are immature/censored.
7. Product attributes may conflict. The dimension selects the latest non-null values with deterministic tie-breaking; the conflict query reports differences.
8. RFM is raw observed-window recency, frequency, and monetary value, with no invented score bands.

## Runtime evidence log

| Date | Build script | Build result | Validation script | Validation result | Job IDs | Data-quality outputs |
|---|---|---|---|---|---|---|
| 2026-12-06 | `sql/99_build_all.sql` | User-reported SUCCESS; 3 dataset declarations + 13 original table builds | `sql/98_validate_all.sql` | Query completion reported; results not reviewed | Historical job IDs not present | No data-quality PASS/FAIL outcomes accepted |

## Triage rules

- **FAIL:** stop use of the affected mart until resolved or an evidenced source exception is documented.
- **WARN:** quantify and disclose; do not silently drop or impute source data.
- **REVIEW:** investigate the difference and source semantics. In particular, item-level revenue need not equal order-level revenue.
- **PASS:** the specific check passed under its stated rule; it does not prove semantic completeness of all upstream data.
