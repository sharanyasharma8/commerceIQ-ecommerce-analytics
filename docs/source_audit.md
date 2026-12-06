# Source data audit

## Source and scope

The implementation targets the public GA4 export table family:

- Project: \`bigquery-public-data\`
- Dataset: \`ga4_obfuscated_sample_ecommerce\`
- Table pattern: \`events_*\`
- Documented observation window: **2020-11-01 through 2021-01-31** (Google's published sample-dataset documentation)
- Source grain: one exported GA4 event record per row; \`event_params\`, \`items\`, \`user_properties\`, and other nested collections must not be flattened into the event table.

The dataset is an obfuscated sample of the Google Merchandise Store implementation. Google warns that placeholder values such as \`<Other>\`, \`NULL\`, and empty strings occur and that internal consistency is limited. The sample must not be treated as a production benchmark.

## What is verified now

Google's dataset-specific documentation confirms the public dataset, the daily \`events_YYYYMMDD\` table family, the documented date window, and the availability of event-level row counts, distinct \`user_pseudo_id\` counts, and distinct \`event_date\` counts through its published sample query.

Dataset-specific GA4 sample query examples also demonstrate the use of:
- Root event fields \`event_date\`, \`event_name\`, \`event_timestamp\`, and \`user_pseudo_id\`.
- Repeated \`event_params\`, with the \`ga_session_id\` parameter stored under the value's typed fields.
- Repeated \`items\`, including \`item_id\`, \`item_name\`, \`quantity\`, and \`item_revenue_in_usd\`.
- Ecommerce transaction and revenue fields in GA4 exports, including \`ecommerce.transaction_id\` and \`ecommerce.purchase_revenue_in_usd\`.

These published examples are evidence that the named fields are used in queries against this sample dataset; they are not a substitute for inspecting the current table metadata. The first profiling query in this repository reads the actual table's nested field paths from BigQuery \`INFORMATION_SCHEMA.COLUMN_FIELD_PATHS\`. The remaining profiling queries calculate actual event names/counts, identifier coverage, device/acquisition coverage, transaction coverage, financial nulls, duplicate rows, and date coverage.

## Runtime findings: intentionally not fabricated

No BigQuery execution session or authenticated query connection was available while this repository baseline was prepared. Therefore this document does **not** claim measured event counts, parameter coverage percentages, user/session/transaction coverage, missingness, duplicate counts, or observed purchase revenue. Those values must be populated from the supplied profiling SQL after it is run against the public tables.

| Audit item | Evidence / implementation | Current result |
|---|---|---|
| Event names and counts | \`sql/00_profiling/01_event_inventory.sql\` | Pending BigQuery execution |
| Root and nested schema paths | \`sql/00_profiling/00_schema_inventory.sql\` | Pending BigQuery execution |
| Event parameter availability | Schema inventory plus parameter coverage query | Pending BigQuery execution |
| Item field availability | Schema inventory plus item coverage query | Pending BigQuery execution |
| Session identifier coverage | \`ga_session_id\` extracted from \`event_params\`; paired with \`user_pseudo_id\` | Pending BigQuery execution |
| User identifier coverage | \`user_pseudo_id\` and \`user_id\` separately profiled | Pending BigQuery execution |
| Transaction identifier coverage | \`ecommerce.transaction_id\` profiled on purchase events | Pending BigQuery execution |
| Device and acquisition coverage | \`device\` and \`traffic_source\` profiled field-by-field | Pending BigQuery execution |
| Purchase revenue availability | USD and local-currency ecommerce fields profiled separately | Pending BigQuery execution |
| Missing / duplicate / inconsistent records | Profiling and validation SQL under \`sql/90_tests/\` | Pending BigQuery execution |
| Date coverage | \`event_date\` and wildcard table suffix profiled | Published window above; runtime coverage pending |

## Identifiers and modelling decisions

1. **Event identity.** GA4 export records do not expose a universal event primary key in this dataset's published sample examples. Staging creates a deterministic content fingerprint and a duplicate occurrence ordinal. The generated \`event_id\` is an analytical surrogate, not a source-provided identifier. Exact duplicate rows are intrinsically indistinguishable; the occurrence ordinal is only used to preserve their multiplicity within a rebuild.
2. **Session identity.** A session is keyed by the pair \`(user_pseudo_id, ga_session_id)\`. Neither value alone is sufficient. Rows missing either component remain in event staging but cannot form an identified session.
3. **Customer identity.** Customer marts use \`user_id\` when it is present and otherwise use \`user_pseudo_id\`. The key type is retained. This fallback does not guarantee cross-device identity stitching and can split a person when a stable \`user_id\` is first observed after earlier anonymous events.
4. **Transaction identity.** A transaction is counted only when a non-empty transaction identifier is present on a purchase event. Repeated purchase events sharing one transaction identifier are flagged; one canonical (earliest) purchase event is retained for transaction-level financial aggregation to avoid multiplying order revenue.
5. **Revenue.** Event-level purchase revenue is used for transaction and daily revenue. Item-level revenue is used only for product performance. It is not summed after joining to event grain, which would multiply event revenue by the number of items. USD and local currency remain separate.

## Required execution before treating the source audit as complete

Run the profiling scripts in numeric order from a BigQuery project that can query the public dataset. Save the result sets (or paste them into the tables above) and rerun the validation scripts after building the staging models. Do not replace pending results with estimates. BigQuery Sandbox or the documented free usage tier may be sufficient for exploration; query estimates should be reviewed before full scans.

## References

- Google for Developers, *BigQuery sample dataset for Google Analytics ecommerce web implementation*: https://developers.google.com/analytics/bigquery/web-ecommerce-demo-dataset
- Google Analytics Help, *BigQuery Export schema*: https://support.google.com/analytics/answer/7029846
- Google for Developers, *Basic queries for Google Analytics event data export*: https://developers.google.com/analytics/bigquery/basic-queries
