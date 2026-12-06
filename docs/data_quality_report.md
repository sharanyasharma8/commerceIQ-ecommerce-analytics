# Data quality report

## Round 3 final completion status — 2026-12-07

### Release decision

**Runtime data-quality acceptance: UNAVAILABLE — current BigQuery result values have not been supplied or executed from this session.** No result counts, revenue totals, key-coverage values, mart uniqueness outcomes, or live schema outputs are claimed here. The SQL foundation is statically checked, but the completion criterion requires measured result values.

The 13 model tables were previously reported as materialized successfully in the user's BigQuery Sandbox project on 2026-12-06. Do not rebuild them for this final validation pass. The latest strengthened validation batch must be run against those existing tables.

### One-time execution path — no mart rebuild

In BigQuery Studio, select GoogleSQL, project `commerceiq-ecommerce-analytics`, and the existing US dataset location:

1. Run **`sql/97_profile_all.sql`** once. It executes the five existing source profilers and returns five result sets. The metadata-only schema inventory stays metadata-only; the other source queries retain the fixed 2020-11-01 through 2021-01-31 window.
2. Run **`sql/98_validate_all.sql`** once. It executes the four fixture assertions and the 20 numbered validation queries against the already-materialized tables. The validation script includes two source-reconciliation checks and may scan the three-month public source window; review the bytes-processed estimate before running.
3. In BigQuery's **All results** panel, inspect every returned result set. Copy/export the actual rows, and record the query job IDs. Do not rely only on the overall “Query completed” indicator.

Do **not** run `sql/99_build_all.sql` for this pass. That file is the initial/rebuild entry point, not a validation step.

### Current evidence register

| Evidence item | Required evidence | Current status | Actual value |
|---|---|---|---|
| Prior model materialization | Build job ID and 16-statement completion record | Recorded historically; job ID not present | 2026-12-06; 3 dataset declarations + 13 table builds; user-reported SUCCESS |
| Current source profiling | Five result sets from `97_profile_all.sql` | UNAVAILABLE | Not executed / results not provided |
| Current 20-check validation | All result sets from `98_validate_all.sql` | UNAVAILABLE | Not rerun after latest strengthening |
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

- Five profiling queries were included verbatim in `sql/97_profile_all.sql`; all five retain their existing methodology and source-range/cost controls.
- All 20 query bodies in `sql/98_validate_all.sql` match their standalone files after substituting `YOUR_GCP_PROJECT` with `commerceiq-ecommerce-analytics`.
- The validation batch contains one event/item fixture with four assertions and exactly 20 numbered tests.
- The frozen v1.0 contract contains 66 mart column/type tuples and matches the schema-contract test without changing any consumer-facing names or types.
- The prior 42 SQL files were scanned for escaped identifier backticks and unbalanced backticks; the new 43rd SQL file, `sql/97_profile_all.sql`, was separately checked and contains no escaped identifier delimiters.
- No `.github/workflows/` workflow is present on this branch. There is therefore no SQL CI run or Actions job to cite; the checks above are repository-side static checks, not a fabricated CI result.

### Result classification rules

- **PASS:** the specific check returned the expected values under its documented rule. Empty exception-only result sets are PASS only after the query was actually executed.
- **FAIL:** stop release acceptance for the affected output until the cause is corrected and the check rerun.
- **WARN:** preserve and quantify missing identifiers, duplicate IDs, or source-quality limitations; do not silently impute or suppress them.
- **REVIEW:** investigate item/order revenue differences and other ambiguous source semantics; do not force equality without an evidenced business rule.
- **UNAVAILABLE:** the query has not been run or its result set/job evidence is absent. It is not a PASS.


## Status and execution evidence

The source is the obfuscated GA4 sample covering 2020-11-01 through 2021-01-31. The publisher notes placeholder values and limited internal consistency. Missing identifiers and nullable dimensions remain explicit.

**Recorded BigQuery execution — 2026-12-06:** repository commit `44f963104c38dcca6a5796699664c59c522a5a11` records a successful run of `sql/99_build_all.sql` in BigQuery Sandbox (16 statements: three dataset declarations plus thirteen model table builds). It also records successful completion of `sql/98_validate_all.sql`. This is query-execution evidence only; the validation result sets, actual row counts/statuses, and BigQuery job IDs were not provided in the repository evidence.

The validation batch has since been strengthened and rebuilt from the standalone test definitions. Static checks confirm exactly one fixture section plus 20 numbered test sections, no duplicate markers, and exact parity between the 20 test bodies and their modular files. The updated batch must still be rerun, and its individual result sets reviewed, before the SQL foundation is considered data-quality validated. Source profiling scripts are not included in the validation batch and still need separate execution.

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
| Duplicate transaction identifiers | `90_tests/01_duplicate_transaction_ids.sql` | Return transaction IDs present on multiple purchase events. | Prior version executed in recorded batch; outputs not reviewed. | Result set pending review. |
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
| 2026-12-06 | `sql/99_build_all.sql` | SUCCESS recorded; 16 statements (3 dataset declarations + 13 table builds) | `sql/98_validate_all.sql` | Query completed recorded; result sets not reviewed | Not present in repository evidence | Pending review; no PASS/FAIL statuses or source counts claimed |

## Triage rules

- **FAIL:** stop use of the affected mart until resolved or an evidenced source exception is documented.
- **WARN:** quantify and disclose; do not silently drop or impute source data.
- **REVIEW:** investigate the difference and source semantics. In particular, item-level revenue need not equal order-level revenue.
- **PASS:** the specific check passed under its stated rule; it does not prove semantic completeness of all upstream data.
