
# Report specification

## Canvas and appearance

The report has four 16:9 pages at 1280 × 720 px. A light theme with a restrained teal / slate palette is registered in the report. Visuals use explicit semantic-model measures and columns. Date dimensions filter only marts with matching date grain.

## Page 1: Executive Overview

Cards: Purchase Revenue (USD), Canonical Transactions, Mean Daily AOV (USD), Identified Sessions, Session Purchase Conversion, Purchasing Customers (snapshot). Identified Sessions and Session Purchase Conversion are based on Funnel counts; conversion is recomputed as total purchase sessions / total identified sessions under the selected date context.

Visuals: Between date slicer; purchase-revenue and transaction line charts by event date; category item-revenue bar chart; device-performance detail table.

Interpretation boundaries: The date slicer filters Daily KPIs and Funnel. Mean Daily AOV is the unweighted mean of daily AOV values, not a weighted selected-period AOV; the daily mart does not expose the required count of non-null-revenue transactions. The conversion card is a weighted ratio of aggregated session counts from Funnel, not an average of daily percentages. Category/product and device marts are full-window aggregates without event-date columns, so those visuals do not respond to the selected date range. Category revenue is item-level revenue and must not be added to executive event-level purchase revenue. Purchasing Customers comes from the customer-level RFM snapshot, not a sum of daily purchaser counts.

## Page 2: Product Analytics

Slicers: Product category and brand.

Visuals: Product-view ranking by product; category item-revenue comparison; product detail table keyed by Product ID with product views, add-to-cart item rows, purchased item rows, the buyer-to-viewer user ratio, item revenue and units sold. The conversion ratio is only displayed at the single-Product-ID detail grain.

Interpretation boundaries: Product performance is an observed-window snapshot; it has no event-date column. The mart contract has no item price or unit-price field, so price-band comparisons are not available. The buyer-to-viewer user ratio is buyer_users / product_view_users for one product_id; the measure returns BLANK at multi-product/category totals because unique pseudonymous users may appear in several product rows.

## Page 3: Customer Intelligence

Cards: Purchasing Customers, Repeat Purchasers (observed-window snapshot), Repeat Purchase Rate (observed-window), Mean Observed Monetary Value (USD), Average Transactions per Customer.

Slicers: Activity month (calendar Year Month) and Cohort month.

Visuals: Monthly purchasing-retention matrix by cohort month and months since first purchase; new vs repeat purchasers by activity month from the cohort mart; RFM diagnostic summary by customer-key type.

Interpretation boundaries: Cohort retention and new/repeat purchaser classification are monthly purchase measures, not weekly retention or general website activity retention. The new/repeat split classifies a customer by whether their first-purchase cohort month equals the current activity month; intra-month repeat orders are not separated. The Repeat Purchasers card is an observed-window RFM snapshot. RFM figures describe the observed transaction window; mean observed monetary value is not lifetime value. The contract contains RFM inputs but no approved segment labels or thresholds, so the report does not assign RFM segments. RFM snapshot cards do not respond to the activity-month slicer.

## Page 4: Funnel Diagnostics

Slicers: Event date, product category, device category, first-user source and first-user medium.

Cards: Category-pair view-to-cart reach, category-pair cart-to-checkout reach, category-pair checkout-to-purchase reach and category-pair session purchase conversion.

Visuals: Session-category pair stage reach by event date, purchase reach by device, and a detail table by primary product category and first-user source. The table and cards respond to the date, category, device, source and medium slicers.

Interpretation boundaries: The extension is at event date × primary product category × device category × first-user source × first-user medium grain. Counts are session-category pairs. A session may appear in more than one category, so category totals are not unique sessions. The detail table preserves category and first-user source together. First-user source/medium are GA4 user-acquisition fields, not session attribution. The four rates compare stage reach counts and do not establish exact event order or strict sequential drop-offs. NULL category and acquisition dimensions remain visible as blank values.

## Model relationships and filter behavior

- Date[Date] → Daily KPIs[Event Date].
- Date[Date] → Funnel[Event Date].
- Date[Date] → Customer Cohorts[Activity Month].
- Cohort Date[Date] → Customer Cohorts[Cohort Month].

All relationships are one-to-many and single-direction from date dimensions to marts. Product Performance, Customer RFM and Device Performance remain un-related snapshot marts. The Product page therefore uses category/brand filters, not a misleading event-date slicer.
