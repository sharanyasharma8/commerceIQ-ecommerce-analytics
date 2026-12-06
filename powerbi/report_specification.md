
# Report specification

## Canvas and appearance

The report has four 16:9 pages at 1280 × 720 px. A light theme with a restrained teal / slate palette is registered in the report. Visuals use explicit semantic-model measures and columns. Date dimensions filter only marts with matching date grain.

## Page 1 — Executive Overview

Cards: Purchase Revenue (USD), Canonical Transactions, Average Daily AOV (USD), Product-view Sessions, Average Daily Purchase Conversion, Purchasing Customers (snapshot).

Visuals: Between date slicer; purchase-revenue and transaction line charts by event date; category item-revenue bar chart; device-performance detail table.

Interpretation boundaries: The date slicer filters Daily KPIs. Category/product and device marts are full-window aggregates without event-date columns, so those visuals do not respond to the selected date range. Category revenue is item-level revenue and must not be added to executive event-level purchase revenue. Purchasing Customers comes from the customer-level RFM snapshot, not a sum of daily purchaser counts.

## Page 2 — Product Analytics

Slicers: Product category and brand.

Visuals: Product-view ranking by product; category item-revenue comparison; product detail table with product views, add-to-cart item rows, purchased item rows, product-user conversion, item revenue and units sold.

Interpretation boundaries: Product performance is an observed-window snapshot; it has no event-date column. The mart contract has no item price or unit-price field, so price-band comparisons are not available. Product conversion is buyer_users / product_view_users for each product; unique pseudonymous users may appear in several product rows, so cross-product totals are not unique people.

## Page 3 — Customer Intelligence

Cards: Purchasing Customers, Repeat Purchasers (observed-window snapshot), Repeat Purchase Rate (observed-window), Mean Observed Monetary Value (USD), Average Transactions per Customer.

Slicers: Activity month (calendar Year Month) and Cohort month.

Visuals: Monthly purchasing-retention matrix by cohort month and months since first purchase; new vs repeat purchasers by activity month from the cohort mart; RFM diagnostic summary by customer-key type.

Interpretation boundaries: Cohort retention and new/repeat purchaser classification are monthly purchase measures, not weekly retention or general website activity retention. The new/repeat split classifies a customer by whether their first-purchase cohort month equals the current activity month; intra-month repeat orders are not separated. The Repeat Purchasers card is an observed-window RFM snapshot. RFM figures describe the observed transaction window; mean observed monetary value is not lifetime value. The contract contains RFM inputs but no approved segment labels or thresholds, so the report does not assign RFM segments. RFM snapshot cards do not respond to the activity-month slicer.

## Page 4 — Funnel Diagnostics

Slicers: Funnel event date and device category.

Cards: View-to-cart reach, Cart-to-checkout reach, Checkout-to-purchase reach, Session purchase conversion.

On-page definitions: Product view = at least one view_item event in an identified session; Add to cart = at least one add_to_cart event; Checkout = at least one begin_checkout event; Purchase = at least one purchase event. Session date is the first observed event date. Sessions with incomplete session keys are excluded.

Visuals: Four session-reach series by date; purchase-session conversion by device; stage-reach gap table.

Interpretation boundaries: Funnel grain is event date × device category × operating system × browser. Stage counts are session-reach counts and can overlap; the contract does not prove that the stages occurred in order. The stage-reach gap table displays arithmetic differences, not verified sequential drop-offs. The funnel mart contains no category/product fields, so product/category funnel breakdown is not available from the current contract.

## Model relationships and filter behavior

- Date[Date] → Daily KPIs[Event Date].
- Date[Date] → Funnel[Event Date].
- Date[Date] → Customer Cohorts[Activity Month].
- Cohort Date[Date] → Customer Cohorts[Cohort Month].

All relationships are one-to-many and single-direction from date dimensions to marts. Product Performance, Customer RFM and Device Performance remain un-related snapshot marts. The Product page therefore uses category/brand filters, not a misleading event-date slicer.
