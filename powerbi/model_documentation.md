
# Semantic model and DAX documentation

## Purpose and source boundary

The semantic model imports the six frozen v1.0 marts and the additive v1.1 mart_funnel_segment_performance from commerceiq_marts. It does not read the raw GA4 event export. The original six mart names, columns, types and grains remain unchanged.

The Power BI model uses Import mode. Source fields are mapped to readable display names. Explicit measures are used for report KPIs, and implicit measures are discouraged.

## Source types and numeric precision

The imported BigQuery marts publish `NUMERIC` measures. Their Power Query steps use `type number`, and the semantic model uses TMDL `double` (Power BI Decimal Number) for those columns. This keeps the model type aligned with the Power Query output and avoids the four-decimal-place limit of Power BI Fixed Decimal. Currency format strings control display only; they do not round the stored values. Power BI Decimal Number uses 64-bit floating-point storage with up to 15 significant digits, so Desktop reconciliation must compare actual values at the source precision and investigate every non-zero difference. The v1.0 contract does not define a reconciliation tolerance.

## Tables and grain

| Model table | BigQuery source | Grain / key | Date behavior |
|---|---|---|---|
| Daily KPIs | mart_daily_kpis | One row per event_date | Related to Date |
| Funnel | mart_funnel_performance | Event date × device category × OS × browser | Related to Date |
| Product Performance | mart_product_performance | One row per non-null product_id | Full-window snapshot |
| Customer Cohorts | mart_customer_cohorts | Cohort month × activity month | Activity month related to Date; cohort month related to Cohort Date |
| Customer RFM | mart_customer_rfm | One row per identified customer key | Full-window snapshot |
| Device Performance | mart_device_performance | Device category × OS × browser | Full-window snapshot |
| Funnel Segment Performance | mart_funnel_segment_performance | Event date × primary product category × device category × first-user source × first-user medium | Date-filtered session-category pairs; category totals are non-additive |
| Date | Generated calendar | One row per contiguous calendar date, bounded by Daily KPIs | Filters dated marts |
| Cohort Date | Generated role-playing calendar | One row per calendar date, same calendar window | Filters cohort month |

## Relationships

All relationships are one-to-many, single-direction from the date table to the mart:

| From (one side) | To (many side) | Use |
|---|---|---|
| Date[Date] | Daily KPIs[Event Date] | Daily KPI date filtering |
| Date[Date] | Funnel[Event Date] | Funnel date filtering |
| Date[Date] | Customer Cohorts[Activity Month] | Select retained purchase activity month |
| Cohort Date[Date] | Customer Cohorts[Cohort Month] | Select first-purchase cohort |
| Date[Date] | Funnel Segment Performance[Event Date] | Select funnel segment date |

The two date dimensions intentionally role-play the activity and cohort date axes. Funnel Segment Performance also uses Date[Date] through its fifth single-direction date relationship. Product Performance, Customer RFM and Device Performance are un-related full-window snapshots because their contract does not include an event date at the relevant grain. They are not made artificially date-aware.


## Funnel segment extension v1.1

The additive segment table is separate from the frozen v1.0 marts. It is loaded from `mart_funnel_segment_performance` using the existing billing project, data project and dataset parameters.

Its grain is event date, primary product category, device category, GA4 first-user source and GA4 first-user medium. The session count is stored as session-category pairs. A session may appear under more than one product category, so category totals are not unique sessions and must not be presented as additive unique-session totals.

The model uses the display labels `Session-Category Pairs`, `Product View Pairs`, `Add to Cart Pairs`, `Checkout Pairs` and `Purchase Pairs`. The four reach measures are calculated from these aggregated pair counts with DIVIDE. Undefined denominators remain blank. Category and first-user source appear together in the detail table. Device and first-user medium are available as slicers.

`First User Source` and `First User Medium` identify GA4 first-user acquisition fields. They are not session-attributed source or medium. The model does not claim session attribution where the source data does not provide it.

## Measures

DAX expressions below are the semantic definitions. Financial measures are USD. Percentages use DIVIDE, returning BLANK when the denominator is unavailable or zero.

### Daily KPIs

| Measure | DAX | Meaning |
|---|---|---|
| Purchase Revenue | SUM ( 'Daily KPIs'[Gross Revenue USD] ) | Sum of canonical transaction-level USD revenue across selected dates. |
| Transactions | SUM ( 'Daily KPIs'[Distinct Transactions] ) | Sum of canonical transaction IDs across selected dates. |
| Average Daily AOV | AVERAGE ( 'Daily KPIs'[Average Order Value USD] ) | Unweighted mean of daily AOV values; NULL daily values are ignored. The report label is **Mean Daily AOV** to distinguish it from a weighted period AOV. |
| Daily Product View Sessions | SUM ( 'Daily KPIs'[Product View Sessions] ) | Sum of identified sessions containing at least one view_item event. |
| Average Daily Purchase Conversion Rate | AVERAGE ( 'Daily KPIs'[Purchase Conversion Rate] ) | Unweighted mean of daily purchase-conversion rates. This diagnostic measure is not used for the Executive Overview conversion card. |
| Executive Scope Note | "Product and device performance tables are full-window snapshots and are not filtered by the event-date slicer." | Static scope annotation, not a KPI. |

Important: the daily mart does not expose the count of transactions with non-null USD revenue. Consequently, a mathematically weighted multi-day AOV cannot be reconstructed exactly from the published columns. The Executive Overview labels the existing measure **Mean Daily AOV** and calculates `AVERAGE ( 'Daily KPIs'[Average Order Value USD] )`; this is the unweighted mean of daily AOV values, not selected-period revenue divided by the qualifying transaction count. The model does not substitute total transactions as the denominator because transactions with NULL revenue are excluded from the source AOV denominator.

The Executive Overview's **Identified Sessions** and **Session Purchase Conversion** cards use the Funnel mart: `[Funnel Sessions]` and `[Funnel Session Purchase Conversion Rate]`. The latter is `DIVIDE ( [Funnel Purchase Sessions], [Funnel Sessions] )`, so the selected-period rate is recalculated from aggregated session counts rather than averaging daily percentages. Date filters reach Funnel through Date[Date] → Funnel[Event Date]. The measure is limited to identified sessions with complete session keys and assigns each session to its first observed event date.

Daily Purchasers is a distinct count per day. Summing that column across days would count purchaser-days, not distinct purchasing customers over the selected date range. The customer card uses the one-row-per-customer RFM snapshot instead.

### Funnel

| Measure | DAX | Meaning |
|---|---|---|
| Funnel Sessions | SUM ( Funnel[Sessions] ) | Identified sessions in current date/device context. |
| Funnel Product View Sessions | SUM ( Funnel[Product View Sessions] ) | Session reach of view_item. |
| Funnel Add to Cart Sessions | SUM ( Funnel[Add to Cart Sessions] ) | Session reach of add_to_cart. |
| Funnel Checkout Sessions | SUM ( Funnel[Checkout Sessions] ) | Session reach of begin_checkout. |
| Funnel Purchase Sessions | SUM ( Funnel[Purchase Sessions] ) | Session reach of purchase events. |
| View to Cart Reach Rate | DIVIDE ( [Funnel Add to Cart Sessions], [Funnel Product View Sessions] ) | Add-to-cart session reach / product-view session reach. |
| Cart to Checkout Reach Rate | DIVIDE ( [Funnel Checkout Sessions], [Funnel Add to Cart Sessions] ) | Checkout session reach / add-to-cart session reach. |
| Checkout to Purchase Reach Rate | DIVIDE ( [Funnel Purchase Sessions], [Funnel Checkout Sessions] ) | Purchase session reach / checkout session reach. |
| Funnel Session Purchase Conversion Rate | DIVIDE ( [Funnel Purchase Sessions], [Funnel Sessions] ) | Purchase sessions / identified sessions. |
| View vs Cart Reach Gap | [Funnel Product View Sessions] - [Funnel Add to Cart Sessions] | Difference between session-reach counts; not verified abandonment. |
| Cart vs Checkout Reach Gap | [Funnel Add to Cart Sessions] - [Funnel Checkout Sessions] | Difference between session-reach counts; not verified abandonment. |
| Checkout vs Purchase Reach Gap | [Funnel Checkout Sessions] - [Funnel Purchase Sessions] | Difference between session-reach counts; not verified abandonment. |
| Funnel Scope Note | "Funnel stages are session reach counts and can overlap; the mart has device dimensions only." | Static scope annotation, not a KPI. |

The contract defines session-stage reach, not ordered event paths. A session may qualify for multiple stages and is not guaranteed to have the events in order. Reach gaps must not be called sequential drop-offs.

### Product Performance

| Measure | DAX | Meaning |
|---|---|---|
| Product Item Revenue | SUM ( 'Product Performance'[Item Revenue USD] ) | Sum of source item-level revenue, separate from event-level order revenue. |
| Product Views | SUM ( 'Product Performance'[Product View Item Rows] ) | Item rows on view_item events. |
| Product Add to Cart Activity | SUM ( 'Product Performance'[Add to Cart Item Rows] ) | Item rows on add_to_cart events. |
| Product Purchase Item Events | SUM ( 'Product Performance'[Purchase Item Rows] ) | Item rows on canonical purchase events, not transaction count. |
| Total Units Sold | SUM ( 'Product Performance'[Units Sold] ) | Non-null item quantity on canonical transaction purchases. |
| Buyer-to-Viewer User Ratio | IF ( HASONEVALUE ( 'Product Performance'[Product ID] ), DIVIDE ( MAX ( 'Product Performance'[Buyer Users] ), MAX ( 'Product Performance'[Product View Users] ) ), BLANK () ) | Buyer users / product-view users for one exact product_id. This is a descriptive ratio, not a conversion probability; it can exceed 1 because the two observed user sets are not guaranteed to be nested. Returns BLANK when the filter context contains more than one product ID. |
| Category Revenue Contribution | DIVIDE ( [Product Item Revenue], CALCULATE ( [Product Item Revenue], REMOVEFILTERS ( 'Product Performance'[Category] ) ) ) | Category share of item-level product revenue under current non-category filters. |
| Product Scope Note | "No unit-price field exists in the approved contract, so price bands are unavailable. Conversion is a per-product user ratio." | Static scope annotation, not a KPI. |

The buyer-to-viewer user ratio is not a conversion probability or a purchase-event conversion rate. The Product Analytics detail table includes Product ID, the contract's unique grain, and only displays this ratio when exactly one Product ID is in context. It is deliberately BLANK for category, multi-product and grand-total contexts because distinct users overlap across products. Its numeric format is a ratio (not a percentage). The product-view and category-revenue charts do not show a blended conversion tooltip. The contract names the item-count columns product_view_item_rows, add_to_cart_item_rows and purchase_item_rows. There is no unit price or price-band field.

### Customer Cohorts

| Measure | DAX | Meaning |
|---|---|---|
| New Purchasers by Activity Month | CALCULATE ( SUM ( 'Customer Cohorts'[Retained Customers] ), 'Customer Cohorts'[Months Since First Purchase] = 0 ) | Distinct purchasers whose first-purchase cohort month equals the current activity month. |
| Repeat Purchasers by Activity Month | CALCULATE ( SUM ( 'Customer Cohorts'[Retained Customers] ), 'Customer Cohorts'[Months Since First Purchase] > 0 ) | Distinct purchasers from earlier cohorts who purchased in the current activity month. |
| Cohort Retention Rate | IF ( HASONEVALUE ( 'Cohort Date'[Year Month] ) && HASONEVALUE ( 'Customer Cohorts'[Months Since First Purchase] ), MAX ( 'Customer Cohorts'[Retention Rate] ), BLANK () ) | SQL retention rate for a single cohort month × months-since-first-purchase cell; blank for rolled-up totals. |

The matrix is a monthly purchasing-retention matrix. It is not weekly and does not measure general website activity. At a single matrix cell the contract has one row at the stated grain; MAX returns that row's SQL rate rather than averaging across multiple cohorts or months. The new/repeat measures sum retained_customers across disjoint cohort months for each activity month: months_since_first_purchase = 0 is new within that calendar month, and values greater than 0 are repeat purchasers from earlier cohorts. Orders repeated within the same calendar month as a customer's first purchase cannot be separated at this monthly grain.

### Customer RFM

| Measure | DAX | Meaning |
|---|---|---|
| Purchasing Customers Snapshot | COUNTROWS ( 'Customer RFM' ) | Count of identified customers with at least one canonical transaction in the observed window. |
| One-time Purchasers | CALCULATE ( COUNTROWS ( 'Customer RFM' ), 'Customer RFM'[Frequency Transactions] = 1 ) | Customers with one canonical transaction in the observed window. |
| Repeat Purchasers | CALCULATE ( COUNTROWS ( 'Customer RFM' ), 'Customer RFM'[Frequency Transactions] > 1 ) | Customers with more than one canonical transaction in the observed window. |
| Repeat Purchase Rate | DIVIDE ( [Repeat Purchasers], [Purchasing Customers Snapshot] ) | Repeat customers / snapshot customers. |
| Average Transactions per Customer | AVERAGE ( 'Customer RFM'[Frequency Transactions] ) | Mean transaction frequency per identified customer. |
| Average Recency Days | AVERAGE ( 'Customer RFM'[Recency Days] ) | Mean days since last purchase at the source snapshot date. |
| Mean Observed Monetary Value USD | AVERAGE ( 'Customer RFM'[Monetary Value USD] ) | Mean historical monetary value per customer with non-null monetary value. Not lifetime value. |
| Customer Scope Note | "RFM values describe the observed sample window. Retention is monthly purchasing retention; no approved RFM segment rules exist." | Static scope annotation, not a KPI. |

The one-time and repeat purchaser measures in the RFM table describe transaction frequency across the full observed window; they are not the activity-month new/repeat split. The report's monthly new/repeat visual uses the cohort mart instead. No RFM segments are generated because no segment cutoffs are in the contract.

### Device Performance

| Measure | DAX | Meaning |
|---|---|---|
| Device Sessions | SUM ( 'Device Performance'[Sessions] ) | Identified sessions in each device segment across the source window. |
| Device Purchase Sessions | SUM ( 'Device Performance'[Purchase Sessions] ) | Sessions containing a purchase event. |
| Device Transactions | SUM ( 'Device Performance'[Transactions] ) | Canonical transactions attributed to identified device sessions. |
| Device Revenue | SUM ( 'Device Performance'[Gross Revenue USD] ) | Canonical event-level purchase revenue attributed to device sessions. |
| Device Purchase Conversion Rate | DIVIDE ( [Device Purchase Sessions], [Device Sessions] ) | Purchase sessions / sessions in current device grouping. |

The device mart is a full-window aggregate with no event date. Date slicers do not affect it. Transactions without an identified session may contribute to daily/customer revenue but are not attributed to a device segment.

## Numeric formats and null handling

- USD currency: $#,##0.00;($#,##0.00);-.
- Counts: #,##0.
- Rates: 0.0%.
- Date: yyyy-mm-dd.
- The upstream contract preserves NULL. DAX SUM, AVERAGE and DIVIDE retain blank semantics; no missing financial values are recoded to zero.
- BigQuery NUMERIC fields use Power Query `type number` and TMDL `double` (Decimal Number). This retains the scale beyond four decimal places that Fixed Decimal cannot represent; it still has a 15-significant-digit limit, so compare actual imported values with source precision during Desktop reconciliation.

## Refresh and validation expectations

See data_source_and_refresh.md for credentials, parameters and refresh. See validation/reconciliation.sql and validation/reconciliation.dax for the independent comparison set. The six frozen v1.0 marts are the existing materialised source. The v1.1 funnel-segmentation mart requires its focused SQL build before Desktop refresh. Power BI Desktop refresh and DAX query execution have not yet been recorded, so numerical reconciliation remains an open runtime check.
