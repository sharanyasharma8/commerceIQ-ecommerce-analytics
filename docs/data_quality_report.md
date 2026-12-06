# Data quality report

## Runtime acceptance status: 7 December 2026

### Release decision

**Runtime data-quality acceptance: UNAVAILABLE : current BigQuery result values have not been supplied or executed from this session.** No result counts, revenue totals, key-coverage values, mart uniqueness outcomes, or live schema outputs are claimed here. The SQL foundation is statically checked, but the completion criterion requires measured result values.

The 13 model tables were previously reported as materialized successfully in the user's BigQuery Sandbox project on 2026-12-06. Do not rebuild them for this final validation pass. The latest strengthened validation batch must be run against those existing tables.

### One-time execution path: validate existing marts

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

