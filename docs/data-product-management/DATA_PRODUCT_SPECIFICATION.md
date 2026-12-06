# CommerceIQ Data Product Specification

**Document status:** Proposed product-management specification for the six published analytical marts  
**Baseline:** main at 1936adbbb7337c6e4f09398aaf8180426ce524f3  
**Warehouse contract:** v1.0, 66 columns across six marts  
**Source window:** 1 November 2020–31 January 2021  
**Source:** bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*  
**Target:** BigQuery project commerceiq-ecommerce-analytics, dataset commerceiq_marts

## 1. Purpose and product boundary

This document describes the six data products currently published on main. It translates their implemented SQL contract into consumer-facing purpose, requirements, ownership, quality controls and release acceptance criteria.

The six v1.0 marts—not raw events, staging tables or intermediate tables—are the published analytical baseline. An additive 14-column v1.1 funnel-segmentation mart is now implemented on main, but its focused BigQuery build and live validation remain unavailable; it is documented separately and is not treated as an accepted product. The six-mart v1.0 contract remains unchanged. The data source is a fixed, public, obfuscated three-month GA4 sample. Its outputs demonstrate an analytics product pattern; they are not current store performance, a representative customer census or a live operational feed.

The exact technical definitions remain authoritative in:
- docs/data_contract.md — six mart names, 66 fields, BigQuery types, grains and definitions.
- docs/data_dictionary.md — source fields, staging and intermediate transformations.
- docs/metric_dictionary.md — metric formulas and counting semantics.
- docs/data_quality_report.md — execution evidence and runtime status.
- powerbi/model_documentation.md and powerbi/report_specification.md — semantic model, measures, pages and filter behavior.

This product specification adds consumer requirements and acceptance criteria. It does not replace or amend the technical contract.

### 1.1 Shared product principles

1. Event rows, sessions, transactions and event-item rows are distinct counting units.
2. Sessions require both user_pseudo_id and ga_session_id. Unidentified sessions are excluded rather than synthesized.
3. Customer identity prefers user_id and otherwise falls back to user_pseudo_id. This is not cross-device identity stitching and does not guarantee one row per real person.
4. Transaction revenue is canonical purchase-event revenue. Product revenue is item-level revenue. They are different measures and must not be added together.
5. Gross purchase revenue is before refunds. The published marts do not provide net revenue.
6. Funnel metrics are session-stage reach ratios. They do not establish that stages happened in sequence.
7. Product action metrics count event-item rows, not events, sessions or transactions.
8. Cohort membership is based on the first canonical purchase observed inside the fixed source window, not lifetime-first purchase.
9. RFM values describe the observed sample window. They are not lifetime value or predictive customer value.
10. SQL SAFE_DIVIDE semantics are retained: an undefined ratio stays NULL, not zero.
11. Nullable dimensions remain NULL. A NULL category/device/source is not silently converted to an invented “Other” or “Unknown” segment.
12. Product, device and RFM marts are full-window snapshots; they are not date-sliceable unless their published contract says otherwise.

### 1.2 Source and availability expectations

The documented SQL selects the GA4 wildcard source from 2020-11-01 through 2021-01-31 and materializes staging, intermediate and six mart tables in BigQuery. The repository records a successful 13-table model build on 6 December 2026. It does not document a scheduled daily refresh or a service-level agreement.

The BigQuery table reader and Power BI model read already-materialized marts. Their availability depends on the tables existing, permissions and successful consumer refreshes. Current table freshness, recurring refresh cadence, operational alerting and recovery time are not verified. Consumers must treat the source-window end date (31 January 2021) as historical coverage, not as a latest-refresh timestamp.

## 2. Product ownership model

No named business or technical owners have been assigned in the repository. The roles below are proposals, not actual organisational assignments. The same ownership model applies to each of the six products.

| Ownership role | Assignment | Responsibilities |
|---|---|---|
| Business owner | PROPOSED ROLE — UNASSIGNED: Ecommerce Analytics Product Owner | Owns consumer outcomes, prioritizes requirements, approves definitions and accepts business use cases. Escalates unresolved business-semantic questions to the relevant commercial stakeholder. |
| Technical owner | PROPOSED ROLE — UNASSIGNED: Analytics Engineering / Warehouse Owner | Owns SQL models, schema, access, build and validation execution, lineage, incident correction and technical release evidence. |
| Data steward | PROPOSED ROLE — UNASSIGNED: Analytics Data Steward | Owns field/metric glossary, quality rules, exception register, NULL semantics and documentation consistency. Coordinates interpretation of ambiguous source values. |

**Escalation:** a schema, key, join or transformation defect goes to the technical owner; a metric interpretation or decision-use dispute goes to the business owner; a completeness, lineage or glossary dispute goes to the data steward. A release blocker remains open until the relevant owner role records a disposition and supporting evidence. These responsibilities do not imply that an individual or team has accepted the role.

## 3. Published data products

## 3.1 Daily Commerce KPIs — mart_daily_kpis

### Product identity

| Attribute | Specification |
|---|---|
| Purpose | Publish a daily time series of event activity, identified session reach, canonical transactions, purchasers and gross purchase revenue. |
| Business problem | Consumers otherwise have to reconstruct daily performance from nested event records and risk mixing event dates, session dates, transaction dates and counting units. |
| Intended consumers | Ecommerce leadership, trading/merchandising analysts, commercial analysts, finance analysts, data analysts and the Power BI Executive Overview. |
| Use cases | Review daily activity and purchase trends; compare traffic and purchasing activity; monitor canonical transaction and gross revenue totals; understand daily session purchase conversion. |
| Decisions supported | Identify periods for investigation, prioritize commercial review, discuss historical performance and select periods for deeper analysis. It does not by itself explain causality or current trading conditions. |

### Business requirements

- Answer: how many source event rows and active pseudonymous users were observed by GA4 event date; how many identified sessions were first observed on that date; how much canonical purchase revenue and how many canonical transactions/purchasers were attributed to purchase date; what was the session purchase conversion for sessions assigned to that date?
- Required dimension: event_date (GA4 source calendar date in the property's registered timezone).
- Required metrics: event_count, active_users, sessions, product_view_events, product_view_sessions, add_to_cart_events, add_to_cart_sessions, checkout_events, checkout_sessions, purchase_events, distinct_transactions, purchasers, gross_revenue_usd, average_order_value_usd and purchase_conversion_rate.
- Reporting expectation: one row per event_date. Power BI exposes daily revenue, transactions and mean daily AOV; its executive session-conversion card is calculated from summed funnel session counts, not from the average of daily percentages.
- Refresh/availability: the SQL model reads the fixed three-month source window. The repository records materialization, but does not verify recurring refresh. A new reporting period requires a source/model window change and rebuild; no daily freshness SLA is documented.

### Technical data specification

**Target:** commerceiq_marts.mart_daily_kpis  
**Grain / logical key:** one row per event_date (DATE).  
**Published schema:** 16 columns — event_date DATE; event_count, active_users, sessions, product_view_events, product_view_sessions, add_to_cart_events, add_to_cart_sessions, checkout_events, checkout_sessions, purchase_events, distinct_transactions, purchasers INT64; gross_revenue_usd, average_order_value_usd, purchase_conversion_rate NUMERIC.

**Upstream tables and source fields**
- bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*: event_date, event_name, user_pseudo_id, event_params key ga_session_id, ecommerce.transaction_id and ecommerce.purchase_revenue_in_usd.
- commerceiq_staging.stg_events: normalized source event rows, parsed event_date, event_name, user_pseudo_id, ga_session_id, transaction_id and purchase_revenue_usd.
- commerceiq_intermediate.int_sessions: one row per complete (user_pseudo_id, ga_session_id) pair, session_date and has_view_item / has_add_to_cart / has_begin_checkout / has_purchase flags.
- commerceiq_intermediate.int_transactions: one canonical row per non-empty transaction_id, purchase_date, customer_id and transaction_revenue_usd.

**Transformation and source-to-target mapping**

| Published fields | Upstream mapping / transformation |
|---|---|
| event_date, event_count, active_users | Group stg_events by event_date; COUNT(*) source event rows and COUNT(DISTINCT user_pseudo_id). Exact duplicate source event rows remain part of event_count. |
| product_view_events, add_to_cart_events, checkout_events, purchase_events | COUNTIF event_name = view_item / add_to_cart / begin_checkout / purchase at event grain. These are event rows, not sessions or item rows. |
| sessions, product_view_sessions, add_to_cart_sessions, checkout_sessions | Group int_sessions by session_date; COUNT(*) and COUNTIF of the corresponding session flags. |
| distinct_transactions, purchasers, gross_revenue_usd, average_order_value_usd | Group int_transactions by purchase_date; count canonical transaction IDs, distinct customer keys, sum transaction_revenue_usd and divide known USD revenue by transactions with non-NULL USD revenue. |
| purchase_conversion_rate | SAFE_DIVIDE(purchase sessions, identified sessions) from int_sessions, both assigned to session first-observed date. |

The event, session and purchase-date aggregates are left-joined by date. Their time bases intentionally differ for sessions crossing date boundaries. gross_revenue_usd is canonical gross purchase revenue before refunds. It is NULL when all included transaction revenues are NULL. AOV excludes transactions with NULL USD revenue from its denominator.

**Key relationships:** event_date is the unique mart key. Daily sessions come from int_sessions, not COUNT(*) of event rows. Transactions and revenue come from the canonical transaction model, not from item-level joins.

### Data ownership

| Role | Assignment | Responsibility |
|---|---|---|
| Business owner | PROPOSED ROLE — UNASSIGNED: Ecommerce Analytics Product Owner | Owns business purpose, priority, metric interpretation, intended decisions and consumer acceptance. |
| Technical owner | PROPOSED ROLE — UNASSIGNED: Analytics Engineering / Warehouse Owner | Owns SQL lineage, mart schema/grain, access, build, validation and technical incident remediation. |
| Data steward | PROPOSED ROLE — UNASSIGNED: Analytics Data Steward | Owns glossary, field definitions, NULL treatment, quality exceptions and documentation consistency. |

### Data quality requirements

- Completeness: event_date is non-NULL and parseable for every published row; dates and row counts are profiled against the fixed source window. No requirement is invented to create dates that had no source events.
- Validity/types: exact schema above; count fields are non-negative whole numbers; numeric financial fields are finite and non-negative when present; purchase_conversion_rate is a valid subset ratio in [0,1] when defined.
- Uniqueness: exactly one row per event_date.
- Reconciliation: source → canonical transaction IDs and purchase revenue → int_transactions → daily mart must reconcile under the canonical transaction rule; the SQL financial check uses USD 0.01 for transaction revenue reconciliation.
- Null handling: missing transaction revenue remains NULL; daily rate/AOV remain NULL when their denominator or required revenue is unavailable; never replace NULL with zero to make a report complete.
- Known limitations: event_count includes exact duplicate source rows; purchase_events can include purchases without usable transaction IDs; active_users are pseudonymous; date bases differ between event, session and purchase aggregates; gross revenue is not net revenue.

### Acceptance criteria

Accept this product for a stated source snapshot only when:
1. BigQuery schema matches all 16 expected names and types exactly, with no extra/missing fields.
2. Duplicate key groups for event_date equal zero.
3. Every returned date is valid and inside the documented source window; event and transaction row coverage is recorded.
4. All count fields meet non-negative/integer constraints and financial values meet documented validity checks.
5. Canonical transaction identifiers match source identifiers under the model rule; source, int_transactions and mart gross-revenue totals differ by no more than USD 0.01 at the matching grain.
6. purchase_conversion_rate matches identified purchase sessions / identified sessions for each date within the executed numeric comparison rule; an undefined denominator is NULL.
7. Power BI daily KPI SQL/DAX outputs match under the identical date filter before business sign-off.

## 3.2 Shopping Funnel Reach — mart_funnel_performance

### Product identity

| Attribute | Specification |
|---|---|
| Purpose | Publish identified session reach for four shopping events by date and device attributes, with the SQL-defined reach ratios. |
| Business problem | Provide a consistent view of which sessions contain product view, add-to-cart, checkout and purchase events without repeatedly unnesting source events. |
| Intended consumers | Ecommerce product analysts, digital analytics, UX/journey analysts, device analysts and Power BI Funnel Diagnostics. |
| Use cases | Compare stage reach by date/device; identify device segments for further investigation; examine where reach counts differ. |
| Decisions supported | Prioritize device/journey investigation and define hypotheses for subsequent research. It does not prove sequential abandonment or event order. |

### Business requirements

- Answer: how many identified sessions reached each named event stage in a date/device/OS/browser segment, and what are the four SQL-published ratios?
- Required dimensions: event_date, device_category, operating_system, browser.
- Required metrics: sessions, product_view_sessions, add_to_cart_sessions, checkout_sessions, purchase_sessions, view_to_cart_rate, cart_to_checkout_rate, checkout_to_purchase_rate and session_purchase_conversion_rate.
- Reporting expectation: date/device comparison at the published grain; retain NULL device dimensions. Stage reach counts can overlap and must not be presented as a sequence.
- Refresh/availability: source is fixed to the documented sample window and session date is first observed event date. No automatic refresh cadence is documented or verified.

### Technical data specification

**Target:** commerceiq_marts.mart_funnel_performance  
**Grain / logical key:** one row per event_date, device_category, operating_system, browser.  
**Published schema:** 13 columns — event_date DATE; device_category, operating_system, browser STRING; sessions, product_view_sessions, add_to_cart_sessions, checkout_sessions, purchase_sessions INT64; view_to_cart_rate, cart_to_checkout_rate, checkout_to_purchase_rate, session_purchase_conversion_rate NUMERIC.

**Upstream tables and source fields**
- GA4 events_*: user_pseudo_id, event_params ga_session_id, event_date, event_timestamp, event_name and device.category / operating_system / web_info.browser.
- stg_events: normalized session identifiers, date, event name and device fields.
- int_sessions: complete session key pair, session_date, first-event device attributes and event-stage flags.

**Transformation and source-to-target mapping**

| Published fields | Upstream mapping / transformation |
|---|---|
| event_date, device_category, operating_system, browser | int_sessions.session_date and deterministic first-event device attributes. |
| sessions | COUNT(*) at date × device_category × operating_system × browser. |
| product_view_sessions, add_to_cart_sessions, checkout_sessions, purchase_sessions | COUNTIF corresponding has_* flags in int_sessions. |
| view_to_cart_rate | SAFE_DIVIDE(add_to_cart_sessions, product_view_sessions). |
| cart_to_checkout_rate | SAFE_DIVIDE(checkout_sessions, add_to_cart_sessions). |
| checkout_to_purchase_rate | SAFE_DIVIDE(purchase_sessions, checkout_sessions). |
| session_purchase_conversion_rate | SAFE_DIVIDE(purchase_sessions, sessions). |

**Key relationships:** each int_sessions row is one complete (user_pseudo_id, ga_session_id) pair. Device attributes are selected from the deterministic first event record. NULL device dimensions are retained. The first event selection is deterministic; it does not imply device-side sequence where timestamps tie.

### Data ownership

| Role | Assignment | Responsibility |
|---|---|---|
| Business owner | PROPOSED ROLE — UNASSIGNED: Ecommerce Analytics Product Owner | Owns business purpose, priority, metric interpretation, intended decisions and consumer acceptance. |
| Technical owner | PROPOSED ROLE — UNASSIGNED: Analytics Engineering / Warehouse Owner | Owns SQL lineage, mart schema/grain, access, build, validation and technical incident remediation. |
| Data steward | PROPOSED ROLE — UNASSIGNED: Analytics Data Steward | Owns glossary, field definitions, NULL treatment, quality exceptions and documentation consistency. |

### Data quality requirements

- Completeness: event_date and all five session counts are present; device dimensions may be NULL and must remain NULL.
- Validity/types: exact 13-column schema; session counts are non-negative whole numbers; rates reconcile to their named numerator/denominator. Stage-reach ratios can exceed 1 because session sets at adjacent stages are not guaranteed to be nested. session_purchase_conversion_rate is a true subset ratio and must be between 0 and 1 when defined.
- Uniqueness: one row per event_date × device_category × operating_system × browser, including a single NULL-combination key where appropriate.
- Referential/reconciliation: session keys must exactly match complete source session pairs; modeled session row count and distinct pair count must agree. Stage coverage is compared with event/session evidence.
- Null handling: NULL device categories/OS/browser values are valid source states; SAFE_DIVIDE with zero denominator yields NULL.
- Known limitations: sessions without complete identifiers are excluded; stage sets overlap; timestamps do not prove sequence; source does not publish category or acquisition dimensions in this six-mart v1.0 funnel.

### Acceptance criteria

Accept only when:
1. Exact 13-column schema is verified.
2. Duplicate groups at the four-column logical key equal zero.
3. Source and modeled complete session-key sets have zero source-only and model-only keys; modeled duplicate pairs equal zero.
4. Stage counts are non-negative integers and each published rate reconciles to the correct count ratio; undefined denominators remain NULL.
5. True session purchase conversion stays in [0,1]; do not impose that bound on the first three stage-reach ratios.
6. The Power BI funnel output matches SQL at event_date × device_category × OS × browser and the page disclosure clearly says “stage reach, not sequential drop-off”.
7. NULL dimensions are included in the reconciliation, not filtered out.

## 3.3 Product and Category Performance — mart_product_performance

### Product identity

| Attribute | Specification |
|---|---|
| Purpose | Publish product-level item activity, units sold, item-level revenue and distinct pseudonymous-user counts. |
| Business problem | Allow product/category/brand comparisons without multiplying event revenue when nested item arrays are unnested. |
| Intended consumers | Merchandising, catalog, category management, product analytics, commercial analytics and Power BI Product Analytics. |
| Use cases | Rank product item activity; compare category item revenue and units; inspect catalog attribute consistency; review view and buyer counts at exact product grain. |
| Decisions supported | Prioritize catalog/product investigation and merchandise review. The data does not establish a causal product conversion rate, margin or price band. |

### Business requirements

- Answer: which products and categories account for item-row engagement, canonical purchased item rows, units and item-level USD revenue in the source window?
- Required dimensions: product_id, product_name, brand, category.
- Required metrics: product_view_item_rows, add_to_cart_item_rows, purchase_item_rows, units_sold, item_revenue_usd, product_view_users and buyer_users.
- Reporting expectation: exact product_id grain; category/brand summaries may aggregate item counts/revenue. Distinct user counts must not be summed across products. Product table is a full-window snapshot, not event-date sliceable.
- Refresh/availability: model covers the fixed three-month sample. It has no event_date output and no verified scheduled refresh.

### Technical data specification

**Target:** commerceiq_marts.mart_product_performance  
**Grain / logical key:** one row per non-empty trimmed product_id over the full sample window.  
**Published schema:** 11 columns — product_id, product_name, brand, category STRING; product_view_item_rows, add_to_cart_item_rows, purchase_item_rows, units_sold, product_view_users, buyer_users INT64; item_revenue_usd NUMERIC.

**Upstream tables and source fields**
- GA4 events_* repeated items: item_id, item_name, item_brand, item_category, item_variant, quantity, price, price_in_usd, item_revenue_in_usd, plus event_name, event_timestamp and user_pseudo_id.
- stg_events: event-level source row retaining items array and event attributes.
- stg_item_events: one row per (event_id, item_offset), containing normalized product fields, item quantity and item_revenue_usd. Event-level revenue is deliberately absent.
- int_transactions: canonical transaction event/ID.
- int_transaction_items: item rows belonging to each canonical purchase event.
- dim_products: one row per product_id using latest non-NULL observed name, brand and primary category.

**Transformation and source-to-target mapping**

| Published fields | Upstream mapping / transformation |
|---|---|
| product_id, product_name, brand, category | dim_products; non-empty item_id key and latest non-NULL item_name/item_brand/item_category by observed timestamp with deterministic tie-break. |
| product_view_item_rows, add_to_cart_item_rows | COUNTIF event_name on stg_item_events by product_id. These are event-item rows, not event counts. |
| product_view_users | COUNT(DISTINCT user_pseudo_id) for view_item item rows by product_id. |
| purchase_item_rows | COUNT(*) over canonical int_transaction_items by product_id. |
| units_sold | SUM(quantity) from canonical purchase item rows; NULL quantities do not add units. |
| item_revenue_usd | SUM(item_revenue_usd) from canonical transaction item rows. |
| buyer_users | COUNT(DISTINCT user_pseudo_id) among canonical purchase item rows. |

**Key relationships:** product_id joins the product dimension to action and canonical-purchase item aggregates. Event-item key is (event_id, item_offset). Product IDs that are NULL/blank are excluded from this mart and should be quantified by data-quality checks.

### Data ownership

| Role | Assignment | Responsibility |
|---|---|---|
| Business owner | PROPOSED ROLE — UNASSIGNED: Ecommerce Analytics Product Owner | Owns business purpose, priority, metric interpretation, intended decisions and consumer acceptance. |
| Technical owner | PROPOSED ROLE — UNASSIGNED: Analytics Engineering / Warehouse Owner | Owns SQL lineage, mart schema/grain, access, build, validation and technical incident remediation. |
| Data steward | PROPOSED ROLE — UNASSIGNED: Analytics Data Steward | Owns glossary, field definitions, NULL treatment, quality exceptions and documentation consistency. |

### Data quality requirements

- Completeness: product_id is required; product name, brand and category may be NULL. Missing product IDs are quantified, not replaced.
- Validity/types: exact 11-column schema; item-row counts and units are non-negative integers; item_revenue_usd is finite/non-negative when present.
- Uniqueness: product_id unique.
- Referential integrity: every canonical purchase item maps to its parent canonical purchase event and valid item offset; the event-item key is unique.
- Reconciliation: item-action counts reconcile to stg_item_events at product_id/event_name grain; purchase item counts, units and item revenue reconcile to int_transaction_items at product_id grain.
- Null handling: item revenue remains NULL when no known item revenue contributes; product action counts with no contributing row are zero as materialized by the mart; NULL catalog descriptors remain NULL.
- Known limitations: item fields can be inconsistent and the dimension chooses latest non-null value; primary category only is included; price fields are not in the mart; buyer/viewer ratio uses separate distinct sets and is descriptive, not a probability; item revenue need not equal transaction revenue.

### Acceptance criteria

Accept only when:
1. Exact 11-column schema is verified and product_id contains no NULL/blank values.
2. Product ID duplicate groups equal zero.
3. Event-item (event_id, item_offset) uniqueness, parent linkage, offset validity and item-row preservation pass.
4. Item-action counts exactly reconcile to source item rows at product grain; purchase item count, units and item revenue reconcile to canonical purchase items under NULL semantics.
5. Negative quantities/revenue are absent or have an explicitly reviewed disposition; missing product IDs and catalogue conflicts are quantified.
6. Power BI product counts, units and item revenue match at product_id grain; distinct buyer/viewer counts are compared only for one product ID.
7. Any difference between item revenue and order revenue is classified for REVIEW, not forced to zero or treated as automatic failure.

## 3.4 Customer Purchase Cohorts — mart_customer_cohorts

### Product identity

| Attribute | Specification |
|---|---|
| Purpose | Publish monthly purchase-retention cohorts using customers' first canonical purchase observed in the sample. |
| Business problem | Measure repeat purchase activity at comparable cohort ages without interpreting website activity as purchase retention. |
| Intended consumers | CRM/lifecycle analysts, ecommerce strategy, customer analytics, retention analysts and Power BI Customer Intelligence. |
| Use cases | Compare cohorts at equal months-since-first-purchase; identify observed repeat-purchase patterns; separate first-observed cohort-month purchasers from earlier cohorts purchasing in a later activity month. |
| Decisions supported | Prioritize lifecycle/customer research and propose retention hypotheses. The cohort output is observational and right-censored. |

### Business requirements

- Answer: how many identified customers were in each first-observed purchase cohort, how many purchased in each later activity month, and what share of that cohort purchased in that month?
- Required dimensions: cohort_month, activity_month, months_since_first_purchase.
- Required metrics: cohort_customers, retained_customers and retention_rate.
- Reporting expectation: monthly matrix and same-age cohort comparisons. A missing activity row is not converted to a synthetic zero row.
- Refresh/availability: derived from the fixed source window and canonical purchases; cohort coverage ends at January 2021. Later cohorts are less mature. No scheduled refresh is documented.

### Technical data specification

**Target:** commerceiq_marts.mart_customer_cohorts  
**Grain / logical key:** one row per cohort_month × activity_month with at least one identified customer purchase in the activity month.  
**Published schema:** 6 columns — cohort_month DATE, activity_month DATE, months_since_first_purchase INT64, cohort_customers INT64, retained_customers INT64, retention_rate NUMERIC.

**Upstream tables and source fields**
- stg_events / GA4: user_id, user_pseudo_id, purchase event, ecommerce.transaction_id and event_date.
- int_transactions: canonical transaction_id, purchase_date and type-prefixed customer_id.
- int_customer_purchases: one row per identified customer key with first_purchase_date, last_purchase_date, frequency_transactions and observed-window monetary values.

**Transformation and source-to-target mapping**

| Published fields | Upstream mapping / transformation |
|---|---|
| cohort_month | DATE_TRUNC(int_customer_purchases.first_purchase_date, MONTH); first canonical purchase observed inside the sample window. |
| cohort_customers | Count of identified customer keys in each cohort_month. |
| activity_month | DATE_TRUNC(int_transactions.purchase_date, MONTH) for identified canonical purchase activity. |
| retained_customers | COUNT(DISTINCT customer_id) within cohort_month × activity_month. |
| months_since_first_purchase | DATE_DIFF(activity_month, cohort_month, MONTH). |
| retention_rate | SAFE_DIVIDE(retained_customers, cohort_customers). |

Only cohort/activity-month combinations with observed purchase activity are returned. Month zero should include the full cohort. Absent later rows represent no observed purchase row for that cohort/month in this sparse mart; they are not general inactivity, zero website visitors or a declared churn event.

**Key relationships:** customer_id links int_customer_purchases and int_transactions. Cohort and activity month are month-start DATE values. The Power BI model uses separate activity-date and cohort-date dimensions.

### Data ownership

| Role | Assignment | Responsibility |
|---|---|---|
| Business owner | PROPOSED ROLE — UNASSIGNED: Ecommerce Analytics Product Owner | Owns business purpose, priority, metric interpretation, intended decisions and consumer acceptance. |
| Technical owner | PROPOSED ROLE — UNASSIGNED: Analytics Engineering / Warehouse Owner | Owns SQL lineage, mart schema/grain, access, build, validation and technical incident remediation. |
| Data steward | PROPOSED ROLE — UNASSIGNED: Analytics Data Steward | Owns glossary, field definitions, NULL treatment, quality exceptions and documentation consistency. |

### Data quality requirements

- Completeness: cohort_month and activity_month are valid month-start dates; customer key is present upstream; cohort output only has positive cohort/retained counts.
- Validity/types: exact 6-column schema; month offset is a non-negative integer and equals DATE_DIFF(activity_month, cohort_month, MONTH); retained_customers <= cohort_customers; retention_rate equals retained_customers / cohort_customers and lies in [0,1].
- Uniqueness: cohort_month × activity_month unique.
- Referential integrity: each cohort is made from the same type-prefixed customer key set in int_customer_purchases and the purchase activity rows in int_transactions.
- Reconciliation: denominator cohort_customers is constant for a cohort; month zero retained_customers equals cohort_customers; SQL retention values reconcile to numerator/denominator.
- Null handling: no NULL dates/counts/rates in published rows; missing activity combinations stay absent, not synthesized as zero.
- Known limitations: “first purchase” means first observed within this fixed sample, not lifetime-first; monthly grain cannot separate another purchase later in the same month; output is sparse; newer cohorts are right-censored at the sample end.

### Acceptance criteria

Accept only when:
1. Exact 6-column schema is verified.
2. Duplicate cohort_month × activity_month key groups equal zero.
3. All dates are month starts and offsets exactly equal the calendar-month difference.
4. Each cohort has one stable positive denominator; retained counts are between zero and cohort size.
5. All month-zero rows have retained_customers = cohort_customers; retention_rate reconciles within the SQL test tolerance (0.000001).
6. Power BI cohort matrix matches SQL at cohort_month × activity_month × months_since_first_purchase, under the same date filters.
7. Consumer copy labels this as observed-window purchase retention and discloses censoring and sparse missing rows.

## 3.5 Customer RFM Snapshot — mart_customer_rfm

### Product identity

| Attribute | Specification |
|---|---|
| Purpose | Publish raw recency, frequency and monetary measures for each identified customer with at least one canonical transaction in the source window. |
| Business problem | Give customer analysts a consistent observed-window summary without recomputing canonical purchase history for every analysis. |
| Intended consumers | CRM/customer analysts, lifecycle analysts, ecommerce strategy, data analysts and Power BI Customer Intelligence. |
| Use cases | Count observed-window one-time and repeat purchasers; compare purchase frequency, time since last observed purchase and known observed-window purchase value; review customer key type. |
| Decisions supported | Prioritize descriptive lifecycle analysis and further customer research. It does not support predictive lifetime value, unapproved customer scoring or segment labels. |

### Business requirements

- Answer: how many identified customers purchased at least once during the sample; how many had one versus multiple canonical transactions; what is their recency, frequency and known monetary value as of the fixed snapshot?
- Required dimensions: customer_id, customer_key_type, snapshot_date.
- Required metrics: first_purchase_date, last_purchase_date, recency_days, frequency_transactions, monetary_value_usd and average_order_value_usd.
- Reporting expectation: one row per customer key; one common snapshot date; metrics are observed-window only. The Power BI customer card is a full-window snapshot and does not respond to activity-month filtering.
- Refresh/availability: RFM is rebuilt from canonical purchases over the fixed sample and snapshot_date is maximum valid event_date in that window. No current-day refresh is documented.

### Technical data specification

**Target:** commerceiq_marts.mart_customer_rfm  
**Grain / logical key:** one row per identified customer key with at least one canonical transaction in the fixed source window.  
**Published schema:** 9 columns — customer_id, customer_key_type STRING; snapshot_date, first_purchase_date, last_purchase_date DATE; recency_days, frequency_transactions INT64; monetary_value_usd, average_order_value_usd NUMERIC.

**Upstream tables and source fields**
- GA4 / stg_events: event_date, user_id, user_pseudo_id, purchase event, transaction_id and purchase_revenue_usd.
- int_transactions: canonical transaction_id, purchase_date, type-prefixed customer_id, customer_key_type and transaction_revenue_usd.
- int_customer_purchases: first/last canonical purchase date, count of transactions, observed monetary sum, count of transactions with known USD revenue and AOV.
- stg_events maximum valid event_date provides the common snapshot_date.

**Transformation and source-to-target mapping**

| Published fields | Upstream mapping / transformation |
|---|---|
| customer_id, customer_key_type | Prefer non-empty user_id; otherwise use non-empty user_pseudo_id. Prefix the key with its type. |
| first_purchase_date, last_purchase_date | MIN/MAX purchase_date in int_transactions by customer key. |
| frequency_transactions | COUNT(*) canonical non-empty transaction IDs by customer key. |
| monetary_value_usd | SUM known canonical transaction_revenue_usd; remains NULL if every revenue value for that customer is NULL. |
| average_order_value_usd | SAFE_DIVIDE(monetary_value_usd, transactions with non-NULL USD revenue). |
| snapshot_date | MAX(event_date) in stg_events for the observed source window. |
| recency_days | DATE_DIFF(snapshot_date, last_purchase_date, DAY). |

### Data ownership

| Role | Assignment | Responsibility |
|---|---|---|
| Business owner | PROPOSED ROLE — UNASSIGNED: Ecommerce Analytics Product Owner | Owns business purpose, priority, metric interpretation, intended decisions and consumer acceptance. |
| Technical owner | PROPOSED ROLE — UNASSIGNED: Analytics Engineering / Warehouse Owner | Owns SQL lineage, mart schema/grain, access, build, validation and technical incident remediation. |
| Data steward | PROPOSED ROLE — UNASSIGNED: Analytics Data Steward | Owns glossary, field definitions, NULL treatment, quality exceptions and documentation consistency. |

### Data quality requirements

- Completeness: customer_id, customer_key_type, snapshot_date, first/last purchase dates, recency and frequency are required. Financial measures may remain NULL.
- Validity/types: exact 9-column schema; frequency is a positive integer; recency is a non-negative integer; first_purchase_date <= last_purchase_date <= snapshot_date; monetary/AOV are non-negative when present.
- Uniqueness: customer_id unique; all rows share the expected snapshot_date.
- Referential integrity: each customer aggregates from canonical transaction records with valid type-prefixed key.
- Reconciliation: frequency, first/last dates, monetary sum and AOV are derived from the same canonical transaction set; customer count equals distinct customer_id count.
- Null handling: if all transaction revenues are NULL, monetary and AOV remain NULL. Missing customer IDs are excluded from the customer mart and should be quantified upstream.
- Known limitations: a person may have separate user_id and pseudonymous IDs; no identity stitching is promised; monetary value is observed sample-window purchase value, not lifetime value; no scoring or thresholds exist in v1.0.

### Acceptance criteria

Accept only when:
1. Exact 9-column schema is verified.
2. customer_id duplicate groups equal zero; null customer keys equal zero.
3. All rows share snapshot_date equal to maximum valid event_date in the source window.
4. Purchase date ordering, non-negative integer recency, positive integer frequency and non-negative known financial amounts pass.
5. Frequency and financial measures reconcile to canonical int_transactions at customer_id grain; financial NULLs remain NULL when all source values are missing.
6. Power BI RFM counts and descriptive measures match SQL full-window results.
7. No predictive CLV claims or arbitrary segment scores appear in consumer outputs.

## 3.6 Device Performance Snapshot — mart_device_performance

### Product identity

| Attribute | Specification |
|---|---|
| Purpose | Publish identified session, attributed canonical transaction, purchaser and gross revenue measures by device/OS/browser segment across the full source window. |
| Business problem | Allow device experience and commercial performance to be compared using consistent identified-session and attributed-transaction rules. |
| Intended consumers | Digital product, UX, device analytics, ecommerce commercial analysts and Power BI Executive Overview. |
| Use cases | Compare identified sessions, purchase-session reach, canonical transactions, purchasers, gross revenue and purchase conversion by device attributes. |
| Decisions supported | Prioritize device-specific investigation and testing hypotheses. The snapshot does not prove a device caused a conversion difference. |

### Business requirements

- Answer: how do identified sessions and session purchase reach differ by device_category, operating_system and browser, and what canonical purchases/revenue can be assigned to those identified sessions?
- Required dimensions: device_category, operating_system, browser.
- Required metrics: sessions, active_users, purchase_sessions, transactions, purchasers, gross_revenue_usd, average_order_value_usd and purchase_conversion_rate.
- Reporting expectation: one row per device/OS/browser combination; NULL dimensions retained; full-window snapshot not filtered by event-date slicer.
- Refresh/availability: full-window snapshot from the fixed source period; no scheduled refresh or runtime freshness guarantee documented.

### Technical data specification

**Target:** commerceiq_marts.mart_device_performance  
**Grain / logical key:** one row per device_category × operating_system × browser over the full sample window.  
**Published schema:** 11 columns — device_category, operating_system, browser STRING; sessions, active_users, purchase_sessions, transactions, purchasers INT64; gross_revenue_usd, average_order_value_usd, purchase_conversion_rate NUMERIC.

**Upstream tables and source fields**
- stg_events / GA4: user_pseudo_id, ga_session_id, event_timestamp, device.category, device.operating_system and device.web_info.browser, event_name.
- int_sessions: one row per identified session pair, selected device attributes, user_pseudo_id and has_purchase.
- int_transactions: canonical transaction_id, user_pseudo_id, ga_session_id, customer_id and transaction_revenue_usd.

**Transformation and source-to-target mapping**

| Published fields | Upstream mapping / transformation |
|---|---|
| device_category, operating_system, browser | First-event device attributes in int_sessions; NULL-safe grouping and joining. |
| sessions, active_users, purchase_sessions | COUNT(*) identified sessions, COUNT(DISTINCT user_pseudo_id), COUNTIF(has_purchase) in int_sessions. |
| transactions, purchasers, gross_revenue_usd, revenue_transactions | Join int_transactions to int_sessions on both user_pseudo_id and ga_session_id; count canonical transaction IDs and distinct customer IDs, sum known transaction revenue, count transactions with known revenue. |
| average_order_value_usd | SAFE_DIVIDE(attributed gross USD revenue, attributed transactions with non-NULL USD revenue). |
| purchase_conversion_rate | SAFE_DIVIDE(purchase_sessions, sessions) within the device group. |

Purchases without a complete session key cannot be assigned to a device segment. They remain eligible for daily/customer measures where their required keys exist. The join is performed after session aggregation to avoid multiplying session counts.

### Data ownership

| Role | Assignment | Responsibility |
|---|---|---|
| Business owner | PROPOSED ROLE — UNASSIGNED: Ecommerce Analytics Product Owner | Owns business purpose, priority, metric interpretation, intended decisions and consumer acceptance. |
| Technical owner | PROPOSED ROLE — UNASSIGNED: Analytics Engineering / Warehouse Owner | Owns SQL lineage, mart schema/grain, access, build, validation and technical incident remediation. |
| Data steward | PROPOSED ROLE — UNASSIGNED: Analytics Data Steward | Owns glossary, field definitions, NULL treatment, quality exceptions and documentation consistency. |

### Data quality requirements

- Completeness: all session count fields are non-NULL; device dimensions may be NULL; revenue/AOV may be NULL.
- Validity/types: exact 11-column schema; counts are non-negative whole numbers; financial values finite/non-negative when known; purchase conversion in [0,1] when defined.
- Uniqueness: one row per device_category × operating_system × browser, including NULL dimensions.
- Referential integrity: transaction attribution must use complete user_pseudo_id + ga_session_id pair; no one-field joins or join fan-out.
- Reconciliation: identified session counts and purchase-session counts reconcile to int_sessions; attributed transaction IDs and revenue reconcile to the transactions matching complete session keys.
- Null handling: NULL dimension combinations are retained by null-safe join; no attributed revenue is invented for unmatched purchases; undefined rates remain NULL.
- Known limitations: full-window snapshot; transactions without full session identifiers are not attributed to device; first-event attributes are deterministic but tied timestamps are not proof of event order.

### Acceptance criteria

Accept only when:
1. Exact 11-column schema is verified.
2. Duplicate groups for the three-dimension key equal zero, including NULL-safe combinations.
3. Session counts reconcile exactly to identified int_sessions grouped by the same device attributes.
4. Purchase-session counts reconcile to has_purchase; purchase conversion reconciles to purchase_sessions / sessions and is bounded [0,1].
5. Canonical transaction ID, purchaser and revenue totals reconcile to the transaction rows joined by the complete session pair; no fan-out exists.
6. Power BI device measures match SQL at the exact three-dimension grain and are labelled full-window, not date-filtered.
7. Missing session keys and purchases not assignable to device remain visible in upstream quality reporting.

## 4. Additive funnel segmentation extension — implemented on main, runtime acceptance pending

**Status: IMPLEMENTED ON MAIN / PENDING RUNTIME ACCEPTANCE**

This is an additive v1.1 product. It is separate from, and does not change, the six-mart v1.0 contract or its 66 columns. Its SQL implementation merged through PR #8 into main on 6 December 2026 (merge commit 9e81f0dae5e298da9b8865392915c3c2741c84cd). The extension is not yet accepted for consumer use because its focused BigQuery build and live validation result sets are unavailable.

### Product identity and business requirements

| Attribute | Specification |
|---|---|
| Product name | Segmented Shopping Funnel Reach — mart_funnel_segment_performance (v1.1 extension) |
| Purpose | Compare session-stage reach across product category, device and explicitly named first-user acquisition dimensions. |
| Business problem | The six-mart v1.0 Funnel mart only exposes device/OS/browser dimensions, so consumers cannot currently compare category or first-user acquisition reach using the published v1.0 interface. |
| Intended consumers | Ecommerce category analysts, digital acquisition analysts, product analytics, merchandising and BI consumers after release acceptance. |
| Business questions | How many session-category pairs reach each funnel stage by date, category, device and first-user source/medium? How do the stage-reach ratios differ across those segments? |
| Decisions supported | Prioritize category, device and first-user acquisition investigations and form follow-up hypotheses. These outputs do not attribute a session to its most recent marketing touch or prove a sequential funnel. |
| Required dimensions | event_date, product_category, device_category, first_user_source, first_user_medium. |
| Required metrics | sessions (session-category pairs), product_view_sessions, add_to_cart_sessions, checkout_sessions, purchase_sessions, view_to_cart_rate, cart_to_checkout_rate, checkout_to_purchase_rate and session_purchase_conversion_rate. |
| Reporting expectations | Keep category row counts labelled as session-category pairs; disclose non-additivity across categories; retain NULL dimensions; compare stage reach, not sequential transitions. |
| Refresh/availability | Implementation is present on main. The current data-quality report says the focused build is not executed and the 25 validation result sets are unavailable. No scheduled refresh or availability SLA is verified. |

### Technical data specification

**Target:** commerceiq_marts.mart_funnel_segment_performance  
**Intermediate bridge:** commerceiq_intermediate.int_session_funnel_segments  
**Grain / logical key:** one row per event_date × product_category × device_category × first_user_source × first_user_medium.  
**Published extension schema:** 14 columns. This table is not part of the six-mart v1.0, 66-column contract.

| Column | BigQuery type | Definition |
|---|---|---|
| event_date | DATE | First observed event date for the identified session, matching the date basis of mart_funnel_performance. |
| product_category | STRING | Primary items.item_category observed on one or more funnel-stage events in the session. NULL is retained when no primary category is available. |
| device_category | STRING | Device category from the session's deterministic first-event attributes. |
| first_user_source | STRING | GA4 traffic_source.source — first-user acquisition source, not session attribution. |
| first_user_medium | STRING | GA4 traffic_source.medium — first-user acquisition medium, not session attribution. |
| sessions | INT64 | Identified session-category pairs in the dimension segment. A session may appear in more than one product category. |
| product_view_sessions | INT64 | Distinct session-category pairs with a view_item event associated with that category. |
| add_to_cart_sessions | INT64 | Distinct session-category pairs with an add_to_cart event associated with that category. |
| checkout_sessions | INT64 | Distinct session-category pairs with a begin_checkout event associated with that category. |
| purchase_sessions | INT64 | Distinct session-category pairs with a purchase event associated with that category. |
| view_to_cart_rate | NUMERIC | add_to_cart_sessions / product_view_sessions using SAFE_DIVIDE. |
| cart_to_checkout_rate | NUMERIC | checkout_sessions / add_to_cart_sessions using SAFE_DIVIDE. |
| checkout_to_purchase_rate | NUMERIC | purchase_sessions / checkout_sessions using SAFE_DIVIDE. |
| session_purchase_conversion_rate | NUMERIC | purchase_sessions / sessions using SAFE_DIVIDE at session-category grain. |

**Upstream tables and source fields**
- GA4 events_* and commerceiq_staging.stg_events: event_date, event_timestamp, event_name, user_pseudo_id, ga_session_id, device fields, traffic_source.source and traffic_source.medium.
- commerceiq_staging.stg_item_events: event_id and primary item_category on item rows.
- commerceiq_intermediate.int_sessions: identified session pair, session_date, device_category, first_user_source and first_user_medium.
- commerceiq_intermediate.int_session_funnel_segments: one identified session per primary category observed on funnel-stage events, with stage flags.

**Transformation and source-to-target mapping**

| Published fields | Upstream mapping / transformation |
|---|---|
| event_date, device_category, first_user_source, first_user_medium | int_sessions.session_date and selected first-event device/first-user attributes. |
| product_category | Distinct event/session/category combinations from stg_events LEFT JOIN stg_item_events for view_item, add_to_cart, begin_checkout and purchase events. |
| bridge session key and stage flags | Group by user_pseudo_id, ga_session_id and product_category; LOGICAL_OR each funnel event stage. |
| no-category and no-stage session rows | Left join category/stage flags back to all identified int_sessions. Sessions with no category or no funnel event retain a NULL-category row. |
| sessions and stage counts | COUNT(*) / COUNTIF stage flags on int_session_funnel_segments, grouped by the five published dimensions. |
| four rates | SAFE_DIVIDE stage count by the immediately preceding stage reach, or purchase sessions / session-category pairs for session_purchase_conversion_rate. |

**Important relationships and counting semantics**
- A session can have multiple product_category rows. Summing sessions or stage counts across categories is not a count of unique sessions and is not additive.
- Check 25 reconciles distinct session keys across categories to the original general funnel at event_date × device_category grain; it does not sum category rows.
- product_category is primary item_category only. Category levels 2–5 are not substituted and product names are not used to infer category.
- first_user_source and first_user_medium are explicitly first-user acquisition dimensions. They are not session source/medium attribution.
- Stage counts are session-category stage reach. They do not prove event order or sequential drop-off.
- NULL category/device/source/medium values are retained. Undefined rates remain NULL.

### Data quality requirements

- Completeness/coverage: execute the new profile outputs and quantify category, device and first-user source/medium coverage. Do not assume fields are populated because the field exists in the schema.
- Validity/types: exact 14-column v1.1 schema; counts are non-negative integers; stage counts cannot exceed the segment session-category denominator; rates must match their SAFE_DIVIDE ratios. First three stage ratios are reach ratios and must not be automatically forced below 1.
- Uniqueness: unique five-dimension mart key and unique session-category bridge key.
- Referential integrity: every bridge row maps to an identified int_sessions pair; each category is sourced from the primary item_category of a funnel-stage event; no event/session/category duplicate multiplies counts.
- Reconciliation: distinct sessions and each stage at event_date × device_category must match the original mart_funnel_performance when counted distinctly across categories.
- Null handling: all five dimensions can be NULL where the source is missing; preserve a NULL category row for sessions without category; do not fabricate acquisition or category values.
- Known limitations: category counts are non-additive; source acquisition fields are first-user, not session attributed; stage reach is not ordered transition; all measures depend on the sample's observed field coverage.

### Current implementation and runtime acceptance

- PR #8, “Add product-category and first-user funnel segmentation”, merged into main on 6 December 2026. Main commit: 9e81f0dae5e298da9b8865392915c3c2741c84cd.
- PR #9, “Complete Power BI funnel segmentation report”, merged into main on 6 December 2026 (main commit 1936adbbb7337c6e4f09398aaf8180426ce524f3). The current authored Power BI model imports the v1.1 mart as its seventh BigQuery table and contains 53 explicit measures, five date relationships, four pages and 39 visuals. The extension has ten additional segment measures. These are authored source definitions; they do not prove Desktop refresh or live query acceptance.
- Required runtime sequence: run sql/97_profile_all.sql (six profiler modules, seven result sets); run sql/99_build_funnel_segment_performance.sql; run sql/98_validate_all.sql (four fixture assertions and 25 numbered tests); record the actual BigQuery job IDs and every result set.
- Five new SQL validations are 21_funnel_segment_schema_contract.sql, 22_funnel_segment_grain.sql, 23_funnel_segment_category_nulls.sql, 24_funnel_segment_metric_checks.sql and 25_funnel_segment_reconciliation.sql.
- Main's latest SQL CI recorded 185 static source checks across 15 model builds, six profiler modules, 25 SQL tests, 66 v1.0 columns and 14 v1.1 extension columns. The job log explicitly states that no BigQuery query was executed: https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/actions/runs/47709553646.
- Main's latest Power BI source CI recorded 767 static checks for the six v1.0 mart schemas, one v1.1 extension, two date dimensions, five relationships, 53 measures, four pages and 39 visuals. Its job log states that Desktop load, BigQuery refresh, DAX execution, numeric reconciliation and rendered screenshot review remain separate gates: https://github.com/sharanyasharma8/commerceIQ-ecommerce-analytics/actions/runs/47709553647.
- The existing Python consumer still reads the six v1.0 marts; no v1.1 segmentation analysis is wired into the Python reporting package on main. Until the focused BigQuery build and live test results are retained, the extension must not be described as runtime-validated. Until Desktop refresh, DAX comparison, visual review and UAT are completed, it must not be described as operationally accepted.

### Acceptance criteria

Accept for consumer use only when:
1. The focused BigQuery build succeeds and its job ID proves creation of the bridge and 14-column mart.
2. All seven profiler outputs are reviewed and actual category/device/first-user source/medium coverage is recorded.
3. Check 21 confirms exact 14-column types; check 22 confirms unique bridge and mart keys.
4. Check 23 confirms category attribution and NULL-category preservation; check 24 validates counts, rates and acquisition coverage.
5. Check 25 reconciles distinct sessions and each stage to the original general funnel at event_date × device_category grain.
6. Python and Power BI consumers compare actual results at identical five-dimension grain and preserve session-category pair semantics.
7. Business owner and data steward roles approve the dimension definitions, non-additivity and first-user acquisition semantics.

## 5. Cross-product release governance

A data product is accepted for a stated source snapshot only when its schema, grain, completeness, metric semantics and lineage checks have actual measured evidence; its downstream numerical reconciliation has been run where applicable; its known exceptions have an approved disposition; and the relevant business owner role accepts the intended use.

A passing source-code test, SQL file, Power BI validator or GitHub workflow is evidence about authored code/configuration only. It is not proof that BigQuery queries executed successfully, that live values reconcile, that Power BI refreshed/rendered correctly or that a consumer completed UAT.

For each release, record:
- source project/table pattern and exact date window;
- BigQuery build/profile/validation job IDs and result exports;
- mart row counts, date bounds, logical-key duplicate counts and completeness findings;
- source-to-target metric values and differences at matching grain;
- Python report paths and source labels;
- Power BI Desktop version, refresh timestamp, DAX results, filter context and screenshots;
- defects, remediation, residual risks and owner-role acceptance.

No release evidence is populated with assumed values in this specification. See docs/data_quality_report.md and the UAT matrix for the current evidence gap register.
