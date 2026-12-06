# Round 2 defect-resolution and release-readiness report

**Branch:** work/account-1-sql-foundation  
**Contract:** frozen v1.0 — no consumer-facing mart column names or types changed  
**Scope:** SQL implementation reliability, validation, reconciliation, and downstream contract handoff only

## Audit checklist

| Area | Audit outcome | Resolution / current state |
|---|---|---|
| Staging models | stg_events and stg_item_events existed. Event-grain revenue was not copied into item rows. | Preserved separate grains. Added safe event-date parsing, structured session-pair serialization, and explicit item-position key documentation. |
| Intermediate models | Sessions, transactions, transaction items, customer purchases, and products existed. | Preserved architecture. Added stage timestamps and documented tie ambiguity; deterministic product-attribute tie-break; sample-window first-purchase semantics. |
| Six analytical marts | All six mart SQL files existed. | Preserved output columns and exact types from the v1.0 contract. Daily event counts, session reach, transaction revenue, product item rows, cohort retention, RFM snapshots, and device attribution remain separate measures. |
| Revenue | Event-level revenue could be multiplied by item UNNEST; refund treatment was not explicit. | Revenue stays at transaction/event grain; item revenue is isolated at item grain; refund amounts are retained for QA but are not netted from gross revenue. Added order-vs-item diagnostic. |
| Transaction IDs | Purchase events and transaction IDs could be conflated. | A transaction requires a non-empty ID. Duplicate purchase events are reported; one earliest received event is selected deterministically. |
| Sessions and funnel | Session-key coverage was count-only; event ordering could be overstated. | Session key pair is authoritative; validation now compares exact key sets. First-stage timestamps are diagnostic only; session funnel ratios remain reach ratios rather than sequential conversions. |
| Customer cohorts/RFM | Cohort cut-off and RFM snapshot needed stronger validation. | Documented first purchase observed within the sample (not lifetime-first), immature late cohorts, raw R/F/M only, and maximum observed event-date cutoff. Strengthened snapshot and cohort checks. |
| Product catalogue | Names/categories may vary over time. | Latest non-null attributes now use deterministic tie-breaking; catalog inconsistency diagnostic added. Product-level action measures are explicitly item-row counts. |
| Source profiling | Item field-value coverage was incomplete. | Expanded the item profiler to all item attributes used by staging and added float/double event-parameter value coverage. Profiling still requires execution. |
| Mart contract | Contract had ambiguity in date, refund, event/item, and RFM/funnel semantics. | Frozen v1.0 contract retains the same 66 columns, types, and six table names; added the upstream data dictionary. |
| Runtime evidence | Initial round had no direct BigQuery session. | A subsequent repository commit records a successful 16-statement BigQuery build and successful execution of the validation batch on 2026-12-06. Actual result sets, job IDs, and profiling outputs are still not recorded. |
| Downstream integration | Python product fixture/mapping still uses event-like names; Power BI ratio label implies probability. | Contract notices posted to PR #1 and PR #3. No SQL schema changes made to accommodate those mismatches. Consumer-side corrections remain outstanding. |

## Completed implementation work

1. **Canonical model inventory:** all 13 required models exist (2 staging, 5 intermediate, 6 marts). No new analytical module was introduced.
2. **One-run build:** sql/99_build_all.sql creates three output datasets and runs all 13 table builds for the configured project. Static comparison confirms each build section contains its modular SQL definition after project-ID substitution.
3. **One-run validation:** sql/98_validate_all.sql contains the event/item fixture and all 20 modular SQL validation queries. It returns individual result sets.
4. **Validation strengthening:** session and transaction key tests now compare exact source/model key sets; RFM/cohort checks validate the snapshot cutoff, cohort month boundaries, denominator consistency, and rate math; item integrity checks validate parent linkage and item offsets; source schema gate includes the numeric event-parameter value fields.
5. **Source profiling completeness:** item profiling now includes item ID, name, brand, primary category, variant, local/USD price, quantity, and USD item revenue.
6. **Documentation:** frozen data contract, metric dictionary, source/data dictionary, source audit, data-quality report, SQL execution guide, and this defect-resolution report.

## Execution evidence and boundaries

Repository commit `44f963104c38dcca6a5796699664c59c522a5a11` records that the user ran sql/99_build_all.sql in BigQuery Sandbox on 2026-12-06. The recorded outcome is SUCCESS with 16 statements processed: three dataset declarations and thirteen table builds. The same commit records that sql/98_validate_all.sql completed without query-statement errors.

This proves query execution, not that every validation result returned PASS. The result sets and BigQuery job IDs were not included in the repository evidence. The validation batch was strengthened after that run (session/transaction key set checks, RFM/cohort cutoff checks, item linkage checks, and expanded source schema fields). **The current sql/98_validate_all.sql therefore needs to be rerun and its result sets reviewed before SQL data-quality acceptance.**

The source profiling suite (event inventory, identifier coverage, full item/parameter value coverage, duplicate source rows, and schema inventory) is not part of sql/98_validate_all.sql and still needs to be executed and recorded.

## Outstanding blockers

1. Review the result sets from the current sql/98_validate_all.sql and record actual values, statuses, and query job IDs.
2. Run sql/00_profiling/00_schema_inventory.sql and sql/00_profiling/01_event_inventory.sql through 04_source_duplicate_rows.sql, then record actual event names/counts, date coverage, identifier coverage, item/parameter availability, and duplicate source rows.
3. Reconcile source purchase revenue to transaction and daily marts, then inspect the item-vs-order diagnostic. An item/order difference is REVIEW unless a source-specific business reconciliation rule is established.
4. Complete downstream consumer fixes requested in PR #1 (Python product item-row column mappings/fixture) and PR #3 (rename buyer-user/viewer-user ratio so it is not presented as a guaranteed conversion probability).
5. Keep PR #2 draft until result sets have been reviewed and all FAIL outcomes are resolved or explicitly accepted with evidence.

## Round 3 final completion and release-readiness update

**Active PR branch:** `work/account-1-sql-foundation` (PR #2). The short branch label `work/sql-foundation` in the Round 3 request is not present in the repository; this is the existing branch attached to PR #2.

### Completed in Round 3

1. Added `sql/97_profile_all.sql` as a wrapper around the five existing profiler queries. Their SQL bodies are included unchanged, retaining the three-month table-suffix predicates and the metadata-only source schema inventory.
2. Rechecked the current `sql/98_validate_all.sql` against all 20 standalone SQL test files. Every test body matches after substituting the configured project ID for `YOUR_GCP_PROJECT`. The fixture contains four assertions.
3. Confirmed the checked-in v1.0 schema contract remains 66 column/type tuples with no planned contract changes.
4. Identified the only main-branch divergence as a root README addition. The README is now consolidated as a project overview while preserving the Python and Power BI workstream references. The branch was synchronized with a two-parent merge commit (`fe5ec1b1dc1d3d2c30c6448d04120d0516b4bc23`) containing both the current SQL branch and `main` as parents. The update used a non-forced, expected-head check; `main` is no longer behind, and GitHub reports the PR merge state as clean.
5. Added explicit no-rebuild instructions and an evidence register to the data-quality report and SQL runbook.

### Runtime and CI blockers (not represented as completed)

- The user-reported 2026-12-06 build remains the available evidence that the 13 model tables were materialized. Its BigQuery job ID and detailed outputs are not present in repository evidence.
- The current strengthened validation batch has not been executed with result sets available in this session. The five profilers have not been executed with result sets available in this session.
- Source event/item counts, missing identifier rates, transaction counts, source/model session and transaction set differences, revenue totals/deltas, live mart-key uniqueness, live 66-column schema results, and cohort/RFM output values remain UNAVAILABLE.
- No `.github/workflows/` directory exists on the SQL branch, so there is no configured SQL CI workflow or workflow run to cite. Repository-side static checks are recorded as static checks, not Actions/BigQuery runtime evidence.
- PR #1 (Python) is open and non-draft; PR #3 (Power BI) is open and draft. Those consumer PRs are separate ownership areas and were not edited here.

### Release decision

The SQL files are statically consistent and the root README/main divergence is resolved on the branch. **Runtime data-quality acceptance is not granted** until the user runs `sql/97_profile_all.sql` and the current `sql/98_validate_all.sql`, reviews every result set, and records actual job IDs and result values. Keep PR #2 draft until all FAILs are resolved and WARN/REVIEW outcomes are explicitly assessed.

## No-change guarantees

- No shared mart columns were renamed or removed.
- The six mart table names and v1.0 schema remain unchanged.
- No source dataset was added.
- No raw source rows or credentials were committed.
- No ML models, API, website, scheduler, or infrastructure was added.


## Final static consistency verification

After the last SQL edits, the following repository-side checks were completed:

- All 13 model definitions are present in `sql/99_build_all.sql`; each build section contains its modular model SQL after replacing the project identifier.
- `sql/98_validate_all.sql` contains exactly one fixture section and exactly 20 numbered test sections. All 20 test bodies match their modular SQL files after project-ID substitution. No duplicate section markers remain.
- `docs/data_contract.md` contains 66 unique mart columns. The exact 66 table/column/type tuples match `sql/90_tests/10_mart_schema_contract.sql`; no missing or unexpected schema tuples were found.
- All 42 SQL files were checked for escaped identifier delimiters and unmatched backticks. None were found in the checked branch.
- The combined validation batch was rebuilt from the standalone test definitions after repairing its final section. This is static repository verification only; the rebuilt batch has not yet been re-executed in BigQuery.

The current branch is ready for the final BigQuery result review, not for an unconditional data-quality sign-off.
