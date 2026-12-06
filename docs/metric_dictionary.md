# Metric dictionary

All measures are defined from the SQL models and the shared [data contract](data_contract.md). Currency values labelled USD are in US dollars. Event counts, item rows, sessions, users, transactions, and units are not interchangeable.

## Identity and counting units

| Unit | Definition | Key / source |
|---|---|---|
| Event | One source row from a daily `events_YYYYMMDD` table. | Generated staging `event_id`; no universal source event ID is assumed. |
| Event-item row | One item position within one event's repeated `items` array. | `event_id, item_offset`. |
| Session | One distinct `user_pseudo_id, ga_session_id` pair. | Pseudonymous identifier plus extracted `ga_session_id`; incomplete pairs are excluded from session marts. |
| User | One non-null `user_pseudo_id` for user activity metrics. | `user_pseudo_id`. |
| Customer | `user_id` where present, else `user_pseudo_id`; prefixed with the source key type. | `customer_id, customer_key_type`; no guaranteed cross-device stitching. |
| Transaction | One non-empty `ecommerce.transaction_id` on a purchase event. | `transaction_id`; repeated IDs retain one canonical earliest purchase event and are reported by DQ. |
| Item unit | Item quantity on a canonical transaction purchase item. | `items.quantity`; null quantities do not contribute. |

## Financial KPIs

### Gross purchase revenue (USD)

- **Business definition:** Total USD purchase revenue from canonical identified transactions in the observation window.
- **Formula:** SUM of canonical transaction purchase revenue in USD.
- **Numerator:** `SUM(int_transactions.transaction_revenue_usd)`.
- **Denominator:** Not applicable.
- **Source fields:** `ecommerce.transaction_id`, `ecommerce.purchase_revenue_in_usd`.
- **Aggregation grain:** Transaction for the intermediate total; purchase date for daily KPI; device segment for device KPI.
- **Inclusions / exclusions:** Non-empty transaction IDs only; one earliest purchase event per transaction ID. Purchase events without transaction IDs are counted as purchase events but excluded from transaction revenue.
- **Null handling:** Null revenue remains null. SUM ignores null values; the aggregate remains null when all contributing values are null.
- **Limitations:** Obfuscated source data can contain incomplete or inconsistent values. This is purchase revenue, not net revenue after refunds, tax, or shipping unless those are separately modelled.

### Distinct transactions

- **Business definition:** Number of unique non-empty transaction IDs associated with purchase events.
- **Formula:** COUNT of rows from `int_transactions`, whose grain is one row per transaction ID.
- **Numerator / denominator:** Count / not applicable.
- **Source fields:** `event_name = 'purchase'`, `ecommerce.transaction_id`.
- **Aggregation grain:** Purchase date or selected dimensions.
- **Inclusions / exclusions:** Missing/blank transaction IDs excluded; repeated purchase events sharing an ID collapse to one canonical transaction and trigger a duplicate-ID validation.
- **Null handling:** Null and blank IDs are excluded.
- **Limitations:** If the source reuses one transaction ID for distinct orders, they collapse into one transaction. The duplicate-ID report must be reviewed.

### Average order value (AOV, USD)

- **Business definition:** Average observed USD purchase revenue per canonical transaction with a non-null USD revenue value.
- **Formula:** Gross purchase revenue USD / transactions with non-null USD revenue.
- **Numerator:** Sum of transaction-level USD revenue.
- **Denominator:** COUNTIF(transaction revenue is not null).
- **Source fields:** `ecommerce.purchase_revenue_in_usd`, `ecommerce.transaction_id`.
- **Aggregation grain:** Daily, customer, or device segment as defined in each mart.
- **Inclusions / exclusions:** Same canonical transaction rule as gross revenue; transactions with null revenue are excluded from the AOV denominator.
- **Null handling:** SAFE_DIVIDE returns NULL when no transaction has a known revenue amount.
- **Limitations:** AOV is based on observed sample values and may be affected by obfuscation or incomplete revenue fields.

### Item revenue (USD)

- **Business definition:** Sum of item-level USD revenue for canonical purchased product rows.
- **Formula:** SUM of `items.item_revenue_in_usd` on `int_transaction_items`.
- **Numerator / denominator:** Item revenue sum / not applicable.
- **Source fields:** `items.item_id`, `items.item_revenue_in_usd`.
- **Aggregation grain:** Product.
- **Inclusions / exclusions:** Only items on the canonical purchase event for each transaction; missing product IDs are excluded from the product mart.
- **Null handling:** Null item revenue remains null and is not inferred from event revenue. Sum remains null if all values are null.
- **Limitations:** Item-level revenue may not reconcile exactly to event-level purchase revenue due to data quality, discounts, shipping, tax, currency, or source semantics.

## Funnel and engagement KPIs

### Product views

- **Business definition:** Number of `view_item` events or product-item rows, depending on the output column.
- **Formula:** Event measure = count of staged events with `event_name='view_item'`; product measure = count of `stg_item_events` rows on `view_item`.
- **Numerator / denominator:** Count / not applicable.
- **Source fields:** `event_name`, `items.item_id`.
- **Aggregation grain:** Event date for event counts; product ID for product-item rows; sessions for funnel reach.
- **Inclusions / exclusions:** Product-item rows with no product ID are not assigned to a product; event-level daily count includes the event regardless of item ID.
- **Null handling:** Missing item arrays produce no item rows.
- **Limitations:** A multi-item `view_item` event contributes one event but multiple product-item rows.

### Add-to-cart sessions

- **Business definition:** Identified sessions containing one or more `add_to_cart` events.
- **Formula:** Count sessions where `has_add_to_cart = TRUE`.
- **Numerator / denominator:** Qualifying sessions / not applicable.
- **Source fields:** `event_name='add_to_cart'`, `user_pseudo_id`, `event_params` key `ga_session_id`.
- **Aggregation grain:** Session date and session dimensions.
- **Inclusions / exclusions:** Requires a complete session key; a session counts once regardless of event or item count.
- **Null handling:** Events missing either session key component remain in event metrics but not identified-session metrics.
- **Limitations:** Session date is the first observed event date in this dataset window.

### Checkout sessions

- **Business definition:** Identified sessions containing at least one `begin_checkout` event.
- **Formula:** Count sessions where `has_begin_checkout = TRUE`.
- **Numerator / denominator:** Qualifying sessions / not applicable.
- **Source fields:** `event_name='begin_checkout'` plus session key.
- **Aggregation grain:** Session date/device segment.
- **Inclusions / exclusions:** Complete session key required; multiple checkout events count once per session.
- **Null handling:** Incomplete session keys excluded.
- **Limitations:** A session may reach multiple funnel stages; stages are not mutually exclusive.

### Purchase conversion rate

- **Business definition:** Share of identified sessions containing a purchase event.
- **Formula:** Purchase sessions / all identified sessions.
- **Numerator:** Sessions with `has_purchase=TRUE`.
- **Denominator:** All identified sessions in the same date and dimensions.
- **Source fields:** `event_name='purchase'`, `user_pseudo_id`, `ga_session_id`.
- **Aggregation grain:** Session date and device segment.
- **Inclusions / exclusions:** A purchase event counts even if its transaction ID is missing; session key must be complete.
- **Null handling:** SAFE_DIVIDE; zero denominator returns NULL.
- **Limitations:** This is session conversion, not user conversion or transaction count divided by sessions.

### Funnel stage conversion rates

- **Business definition:** Conditional session reach between adjacent tracked stages.
- **Formulas:** View-to-cart = add-to-cart sessions / product-view sessions; cart-to-checkout = checkout sessions / add-to-cart sessions; checkout-to-purchase = purchase sessions / checkout sessions.
- **Numerators / denominators:** Session counts at the downstream/upstream stage within the same segment.
- **Source fields:** `view_item`, `add_to_cart`, `begin_checkout`, `purchase`, and complete session key.
- **Aggregation grain:** Session date and device dimensions.
- **Inclusions / exclusions:** Distinct identified sessions; sessions may qualify at multiple stages.
- **Null handling:** Empty denominator returns NULL.
- **Limitations:** These are observed stage-reach ratios, not strict sequential path probabilities; the export does not prove that every session followed one single ordered path.

## Customer KPIs

### Repeat purchase rate

- **Business definition:** Share of identified customers with at least two canonical transactions.
- **Formula:** Customers with transaction frequency >= 2 / customers with transaction frequency >= 1.
- **Numerator:** Count of customer rows where `frequency_transactions >= 2`.
- **Denominator:** Count of identified customers in `int_customer_purchases`.
- **Source fields:** `user_id`, `user_pseudo_id`, `ecommerce.transaction_id`.
- **Aggregation grain:** Full observed source window.
- **Inclusions / exclusions:** Requires at least one transaction and a customer key.
- **Null handling:** Transactions with no customer key do not enter the ratio.
- **Limitations:** Customer identity uses user ID where observed, else pseudonymous ID; it is not robust cross-device identity resolution.

### Cohort retention

- **Business definition:** Share of customers in a first-purchase month cohort who make at least one canonical purchase in a later observed month.
- **Formula:** Retained cohort customers in activity month / total customers in cohort.
- **Numerator:** Distinct cohort customer IDs with a purchase in activity month.
- **Denominator:** Distinct identified customers whose first purchase falls in cohort month.
- **Source fields:** Transaction ID, purchase date, customer key.
- **Aggregation grain:** Cohort month × activity month.
- **Inclusions / exclusions:** Purchase retention only; customers need a valid customer key and transaction.
- **Null handling:** Empty cohort denominator returns NULL. Months with no observed cohort purchases have no row.
- **Limitations:** No row in a later month means no observed purchase retention in that cohort/month; it says nothing about site visits or activity outside this export.

### Customer monetary value

- **Business definition:** Historical sum of canonical transaction USD revenue attributed to an identified customer during the sample window.
- **Formula:** SUM of non-null canonical transaction USD revenue per customer.
- **Numerator / denominator:** Customer revenue sum / not applicable.
- **Source fields:** Transaction ID, purchase revenue USD, user ID / pseudonymous ID.
- **Aggregation grain:** Customer.
- **Inclusions / exclusions:** Identified customers with at least one canonical transaction; missing revenue values are not imputed.
- **Null handling:** Monetary value is NULL if all customer transaction revenue fields are NULL.
- **Limitations:** This is historical observed monetary value, not predicted lifetime value; incomplete identity and obfuscation affect interpretation.

### RFM recency, frequency, and monetary value

- **Business definition:** Descriptive customer segmentation inputs at the last observed event date.
- **Formula:** Recency = snapshot date − last purchase date; frequency = canonical transaction count; monetary = sum of known transaction USD revenue.
- **Numerator / denominator:** Counts and sums as above; no ratio unless AOV is requested.
- **Source fields:** Purchase date, transaction ID, transaction revenue USD, customer key.
- **Aggregation grain:** Customer.
- **Inclusions / exclusions:** Identified customers with at least one transaction.
- **Null handling:** Recency and frequency are non-null for included rows; monetary may be NULL.
- **Limitations:** Snapshot is fixed to the sample export's maximum event date; do not interpret as current customer behaviour.

## Operational notes

- Use event-based daily counts for event volumes and session-based fields for funnel rates.
- Do not multiply event-level revenue by joining it to flattened item rows.
- Do not treat missing IDs as synthetic users, sessions, products, or transactions.
- Do not combine USD and local-currency revenue columns.
