# CommerceIQ Data Product Management

This folder contains the business-facing product definitions and release acceptance framework for the six published CommerceIQ analytical marts.

The documents complement the existing technical contract, data dictionary, metric dictionary, SQL checks and Power BI documentation. They do not modify the warehouse, Python analytics, semantic model or report.

## Artefacts

### DATA_PRODUCT_SPECIFICATION.md

The main product specification. It defines each released v1.0 data product separately: business purpose, consumers, supported decisions, requirements, source-to-target lineage, row grain, logical key, ownership roles, quality expectations and objective acceptance criteria.

**Intended consumers:** ecommerce/product leadership, merchandising, digital and customer analysts, finance/commercial analysts, analytics engineering, data stewardship and Power BI report consumers.

The document also contains a separate additive v1.1 section for mart_funnel_segment_performance. Its SQL and Power BI implementation have both merged to main (PR #8 and PR #9), but focused BigQuery build/validation and Power BI Desktop runtime acceptance remain pending. The extension is not part of the frozen six-mart, 66-column v1.0 contract.

### UAT_RELEASE_ACCEPTANCE_MATRIX.md

A traceable requirements-to-validation matrix connecting business requirements to the relevant mart, SQL validation, Python control, Power BI measure, expected result, observed evidence, difference, defect, remediation and acceptance status.

**Intended consumers:** business owners, product managers, QA/UAT participants, analytics engineers, data stewards, BI developers and release approvers.

It distinguishes static CI/source checks from live BigQuery validation, numerical SQL/Python and SQL/DAX reconciliation, Power BI Desktop visual review and genuine business UAT. An absent result is labelled UNAVAILABLE or PENDING, not PASS.

## Relationship to existing technical documentation

- docs/data_contract.md remains the authoritative six-mart v1.0 schema, type, grain and metric interface.
- docs/data_dictionary.md describes GA4 source fields and staging/intermediate transformations.
- docs/metric_dictionary.md defines the existing metric formulas and semantic safeguards.
- docs/data_quality_report.md records SQL execution evidence and runtime quality status.
- docs/source_audit.md and docs/sql_execution.md document source limitations and warehouse execution.
- powerbi/model_documentation.md and the Power BI usage/refresh guides define semantic model measures, filter behaviour, report interpretation and runtime steps.
- powerbi/validation/ contains static project validation and the paired SQL/DAX reconciliation queries.

The product specification translates these technical assets into business requirements and acceptance conditions; it does not redefine the metrics. The UAT matrix traces those conditions back to the existing technical controls and leaves observed values blank/unavailable until the correct runtime owner records them.

## Current evidence boundary

The latest main snapshot (1936adbbb7337c6e4f09398aaf8180426ce524f3) records 185 SQL static source checks, 767 Power BI static source checks and 62 Python tests on each of Python 3.10, 3.11 and 3.12. These checks do not prove current BigQuery result values, live mart uniqueness or completeness, SQL-to-Python agreement, Desktop refresh, DAX numerical equality, rendered visual correctness or genuine UAT.

The current runtime data-quality report explicitly records six profiler modules (seven result sets), the focused v1.1 build and all 25 SQL validation result sets as unavailable. Power BI Desktop refresh, DAX execution, numerical reconciliation, visual screenshots and PBIX export are also not recorded. PR #9 is merged; the 767-check Power BI validator is now a main-branch source-only result, not Desktop runtime acceptance. The matrix therefore keeps these release gates open.

## Scope and change control

These documents are documentation-only. The six published marts on main remain the released baseline. No proposed field is added to v1.0. Product acceptance requires actual evidence at the specified grain and a documented business owner-role decision; code presence or a green static workflow is not a substitute for runtime and UAT acceptance.
