# Metric dictionary

This dictionary defines the KPIs exposed by the SQL pipeline. Exact mart names and output columns are frozen in docs/data_contract.md v1.0. Currency fields are USD unless explicitly labelled local. A count is never silently substituted for an event, session, user, transaction, item row, or item unit.

## Counting units and identity

| Unit | Definition | Source key / rule |
|---|---|---|
| Event | One row of a source daily GA4 events_YYYYMMDD table. | Generated event_id; not source-provided. Exact duplicates are retained and diagnosed. |
| Event-item row | One array position in items for one event. | (event_id, item_offset). |
| Session | One distinct pair of pseudonymous user and GA4 session ID. | (user_pseudo_id, ga_session_id); incomplete pairs excluded from identified session metrics. |
| User | One pseudonymous user observed in the event stream. | Distinct non-empty user_pseudo_id. |
| Customer | One preferred user_id, else user_pseudo_id. | Type-prefixed customer_id; not a cross-device identity graph. |
| Transaction | One non-empty ecommerce transaction ID on a purchase event. | Unique transaction_id; one earliest received purchase event retained as canonical, duplicates flagged. |
| Item unit | Quantity represented by an item row on a canonical transaction purchase event. | items.quantity; null quantity does not contribute. |

## Financial measures

### Gross purchase revenue (USD)

- **Business definition:** Total purchase revenue in USD on canonical identified transactions in the sample window.
- **Formula:** SUM(transaction_revenue_usd).
- **Numerator:** Sum of canonical transaction ecommerce.purchase_revenue_in_usd.
- **Denominator:** Not applicable.
- **Source fields:** event_name='purchase', ecommerce.transaction_id, ecommerce.purchase_revenue_in_usd.
- **Aggregation grain:** Transaction; rolled up by purchase date, device segment, or customer.
- **Inclusions / exclusions:** Non-empty transaction IDs only; one earliest purchase event per ID. Purchase events without IDs are counted in purchase_events but excluded from transaction count and revenue. Duplicate IDs are collapsed for aggregation and separately flagged.
- **Null handling:** Revenue remains NULL when source value is absent. SUM ignores NULL inputs and returns NULL if all inputs are NULL.
- **Known limitations:** This is gross purchase revenue before refunds. Refund values are retained and checked in staging, but not netted against purchase revenue or represented in the six marts. It excludes no revenue by invented imputation. Obfuscation and missing identifiers limit interpretation.

### Refund value

- **Business definition:** GA4 ecommerce refund amount observed on refund events.
- **Formula:** No aggregate refund KPI is published in the marts.
- **Numerator / denominator:** Not applicable in contracted outputs.
- **Source fields:** ecommerce.refund_value_in_usd, ecommerce.refund_value, event_name='refund'.
- **Aggregation grain:** Event in staging only.
- **Inclusions / exclusions:** Retained in stg_events for QA; not subtracted from purchase gross revenue.
- **Null handling:** Missing refund amounts remain NULL.
- **Known limitations:** The contract does not define net revenue or refund rate. Do not derive either without separately agreed business semantics.

### Distinct transactions

- **Business definition:** Number of unique non-empty transaction IDs observed on purchase events.
- **Formula:** Row count of int_transactions after one canonical purchase event per transaction ID is selected.
- **Numerator / denominator:** Count / not applicable.
- **Source fields:** event_name, ecommerce.transaction_id.
- **Aggregation grain:** Purchase date or selected dimension.
- **Inclusions / exclusions:** Missing/blank IDs excluded; repeated purchase events with same ID collapse to one transaction and trigger a duplicate-ID validation.
- **Null handling:** Null and blank IDs excluded.
- **Known limitations:** Reused IDs for distinct purchases can collapse separate orders. Duplicate-ID findings must be reviewed.

### Average order value (AOV, USD)

- **Business definition:** Mean gross USD purchase revenue per canonical transaction with known USD revenue.
- **Formula:** Gross purchase revenue USD / count of canonical transactions with non-null USD revenue.
- **Numerator:** Sum of canonical transaction USD purchase revenue.
- **Denominator:** COUNTIF(transaction_revenue_usd IS NOT NULL).
- **Source fields:** ecommerce.purchase_revenue_in_usd, ecommerce.transaction_id.
- **Aggregation grain:** Daily, customer, or device group.
- **Inclusions / exclusions:** Same canonical transaction rule as gross revenue; NULL-revenue transactions do not enter the AOV denominator.
- **Null handling:** SAFE_DIVIDE returns NULL for an empty/zero denominator.
- **Known limitations:** The daily mart does not expose the non-null-revenue transaction denominator, so weekly AOV must not be recomputed as a correctly weighted average from the daily mart alone. An arithmetic mean of daily AOV is a different metric.

### Product item revenue (USD)

- **Business definition:** Sum of source item-level USD revenue for canonical transaction items.
- **Formula:** SUM(items.item_revenue_in_usd) over int_transaction_items.
- **Numerator / denominator:** Item revenue sum / not applicable.
- **Source fields:** items.item_id, items.item_revenue_in_usd.
- **Aggregation grain:** Product ID.
- **Inclusions / exclusions:** Item rows on canonical transaction purchase events with non-empty product ID.
- **Null handling:** Missing item revenue remains NULL and is not inferred from order revenue.
- **Known limitations:** Item and event-level purchase revenue can differ because of incomplete or obfuscated fields and differing transaction semantics. The two grains must be reconciled independently; never multiply event revenue by item count.

## Funnel and engagement measures

### Product view events and product-view item rows

- **Business definition:** An event count and an item-row count answering different questions.
- **Formula:** Event count = count of source rows with event_name='view_item'; product item count = count of event-item rows with event_name='view_item' and product ID.
- **Numerator / denominator:** Count / not applicable.
- **Source fields:** event_name, items.item_id.
- **Aggregation grain:** Event date for product_view_events; product ID for product_view_item_rows; session for product_view_sessions.
- **Inclusions / exclusions:** Daily event count includes view events even if item ID is missing; product item count excludes items without a product ID.
- **Null handling:** An empty/missing item array emits no item rows.
- **Known limitations:** One multi-item view event contributes one event but multiple item rows.

### Add-to-cart events, item rows, and sessions

- **Business definition:** Event count, item row count, and identified session reach for add-to-cart.
- **Formula:** Event count = count of add_to_cart events; product item rows = count of item rows on those events with product ID; session measure = count identified sessions with one or more add_to_cart events.
- **Source fields:** event_name='add_to_cart', items.item_id, user_pseudo_id, event_params['ga_session_id'].
- **Aggregation grain:** Event date, product ID, or session respectively.
- **Inclusions / exclusions:** A session counts once for session reach, regardless of events or item quantity.
- **Null handling:** Missing session-key components exclude the row from session metrics but not event counts.
- **Known limitations:** These measures are not interchangeable.

### Checkout sessions

- **Business definition:** Identified sessions containing at least one begin_checkout event.
- **Formula:** Count sessions with has_begin_checkout=TRUE.
- **Source fields:** event_name='begin_checkout' and complete session key.
- **Aggregation grain:** Session first-observed date and device segment.
- **Inclusions / exclusions:** Multiple checkout events count once per session; incomplete session identifiers are excluded.
- **Null handling:** Missing session key is excluded, not imputed.
- **Known limitations:** Session counts indicate stage reach, not exact ordered paths.

### Purchase conversion rate

- **Business definition:** Share of identified sessions with at least one purchase event.
- **Formula:** Purchase sessions / identified sessions.
- **Numerator:** Identified sessions where has_purchase=TRUE.
- **Denominator:** All identified sessions in the same group.
- **Source fields:** Purchase event name, pseudonymous user ID, GA4 session ID.
- **Aggregation grain:** Session first-observed date and/or device dimension.
- **Inclusions / exclusions:** Purchase event counts even if transaction ID is absent; session key must be complete.
- **Null handling:** SAFE_DIVIDE; no identified session denominator gives NULL.
- **Known limitations:** This is session conversion, not user conversion or transactions divided by sessions.

### Funnel stage reach ratios

- **Business definition:** Ratios between sessions that reached adjacent named stages, regardless of timestamp order.
- **Formulas:** View-to-cart = add-to-cart sessions / product-view sessions; cart-to-checkout = checkout sessions / add-to-cart sessions; checkout-to-purchase = purchase sessions / checkout sessions.
- **Numerators / denominators:** Distinct identified session counts within the same date/device/OS/browser segment.
- **Source fields:** view_item, add_to_cart, begin_checkout, purchase, and the session key.
- **Aggregation grain:** Session first-observed date and device dimensions.
- **Inclusions / exclusions:** Sessions can be present at multiple stages; no sequential ordering condition is applied in the KPI.
- **Null handling:** Empty denominator returns NULL.
- **Known limitations:** These are stage-reach ratios, not transition probabilities or sequential drop-off. The sample's published query documentation notes that GA4 batch-ordering fields are absent from this sample schema; equal event_timestamp values are ambiguous. The sequence diagnostic cannot reconstruct exact device-side event order.

## Customer measures

### Repeat purchase rate

- **Business definition:** Share of identified purchasing customers with two or more canonical transaction IDs in the sample window.
- **Formula:** Count customers with frequency_transactions >= 2 / count customers with frequency_transactions >= 1.
- **Numerator:** Identified customer keys with at least two canonical transactions.
- **Denominator:** All customer keys with at least one canonical transaction.
- **Source fields:** user_id, user_pseudo_id, ecommerce.transaction_id.
- **Aggregation grain:** Entire observation window; calculate from distinct customer rows in mart_customer_rfm.
- **Inclusions / exclusions:** Customers with missing user identifiers are excluded; transaction IDs are canonicalized.
- **Null handling:** Customers with no canonical transactions do not appear.
- **Known limitations:** Observed-window statistic affected by duplicate/reused transaction IDs, incomplete customer IDs, and short sample window.

### Cohort retention

- **Business definition:** Share of customers whose first canonical purchase observed within the sample window belongs to a cohort month and who also purchase in a given activity month.
- **Formula:** Retained customers in cohort/activity month / total identified customers in the cohort.
- **Numerator:** Distinct cohort customers with one or more canonical transactions in the activity month.
- **Denominator:** Distinct customer keys whose first observed sample-window purchase month equals the cohort month.
- **Source fields:** Transaction ID, purchase date, type-prefixed customer ID.
- **Aggregation grain:** Cohort month × activity month.
- **Inclusions / exclusions:** Purchase retention only; no customer without a canonical transaction enters the cohort.
- **Null handling:** SAFE_DIVIDE; months with no purchases have no output row, not a fabricated zero row.
- **Known limitations:** First purchase observed within a three-month sample is not lifetime-first purchase. Cohorts near 2021-01-31 have incomplete follow-up (immature cohorts). A missing future period is censored/unobserved, not evidence of permanent churn.

### Customer monetary value

- **Business definition:** Historical sum of canonical transaction USD purchase revenue attributed to an identified customer.
- **Formula:** Sum non-null transaction revenue by type-prefixed customer key.
- **Numerator / denominator:** Customer revenue sum / not applicable.
- **Source fields:** Transaction ID, purchase revenue in USD, customer key.
- **Aggregation grain:** Customer.
- **Inclusions / exclusions:** Canonical transactions with an identified customer; null revenue not imputed.
- **Null handling:** NULL if every revenue value for that customer is NULL.
- **Known limitations:** Historical sample-window monetary value only; not lifetime value or a forecast.

### RFM measures and cutoff

- **Business definition:** Raw recency, frequency, and monetary inputs for identified purchasers at the maximum valid event date in the source window.
- **Formula:** Recency = snapshot date minus last purchase date; frequency = canonical transaction count; monetary = sum of non-null canonical transaction USD purchase revenue.
- **Source fields:** Event date, purchase date, transaction ID, transaction revenue, customer key.
- **Aggregation grain:** One row per customer.
- **Inclusions / exclusions:** Identified customers with at least one canonical transaction.
- **Null handling:** Recency/frequency are required for included customers; monetary may be NULL.
- **Known limitations:** No RFM score, quartile, percentile, or segment is published. Any downstream banding requires a separately agreed and documented scoring methodology; ad hoc thresholds are not canonical SQL fields.

## Operational rules

- Event counts, session counts, users, transaction counts, item rows, and unit quantities are different.
- Gross purchase revenue is event/transaction-grain; product item revenue is item-grain.
- Never sum event-level revenue after a join to UNNEST(items).
- Refund values are not subtracted from gross purchase revenue.
- Keep USD and local-currency amounts separate.
- No source values are fabricated to fill missing IDs or financial amounts.
