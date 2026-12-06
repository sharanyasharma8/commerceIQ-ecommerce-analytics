
# Dashboard usage guide

## General interaction

Use the page tabs to move among Executive Overview, Product Analytics, Customer Intelligence and Funnel Diagnostics. Slicers filter visuals through the semantic model's single-direction relationships. Click a chart category or table row to cross-filter other visuals on the same page; use Ctrl+click to retain multiple selections and the slicer clear icon to reset a filter.

Numeric financial values are USD. Blank values are intentional where the source metric is NULL or its denominator is unavailable; they are not zero. Transaction counts represent canonical non-empty transaction IDs, not all raw purchase events.

## Executive Overview

Choose an event-date range to review daily purchase revenue and canonical transaction trends. Mean Daily AOV is the unweighted mean of daily AOV values; it is not a weighted period AOV because the daily mart does not publish the qualifying non-null-revenue transaction count. Identified Sessions and Session Purchase Conversion use the Funnel mart; conversion is calculated as the sum of purchase sessions divided by the sum of identified sessions for the selected date range. Purchasing Customers is a full observed-window customer snapshot. Product category revenue is item-level and device metrics are full-window snapshots; neither is filtered by the event-date slicer.

## Product Analytics

Select a category and/or brand to narrow the product ranking and product detail table. Review product-view item rows, add-to-cart item rows, purchased item rows, units and the per-product buyer/viewer user ratio to identify engagement that does not translate into purchased product items. The detail table includes Product ID and is the exact product grain. The ratio returns blank outside a single Product ID context to avoid adding distinct-user counts across products. It is a product-level user measure, not a product purchase-event rate. Product mart values describe the whole observed data window. No price-band analysis is displayed because price is not in the agreed mart schema.

## Customer Intelligence

Use Activity month to restrict the activity-month side of the cohort matrix and the new/repeat purchaser chart. Use Cohort month to select the first-purchase cohort shown in matrix rows. The Repeat Purchase Rate card is a full observed-window RFM snapshot, not a period-specific rate. The matrix cells display the SQL retention rate for one cohort-month and one months-since-first-purchase value. Blank cells represent no retained-purchase row in the cohort mart or a rolled-up total; they should not be interpreted as missing website activity.

The new-versus-repeat purchaser chart is derived from the cohort mart at activity-month grain. New purchasers are customers whose first-purchase cohort month equals that activity month (months_since_first_purchase = 0); repeat purchasers are customers in earlier cohorts who purchased in that activity month (months_since_first_purchase > 0). Because the cohort mart is monthly, it cannot separate another order later in the same calendar month as the first purchase. The Repeat Purchasers card is instead a full observed-window RFM snapshot. RFM monetary value is an observed-window measure and must not be called lifetime value.

## Funnel Diagnostics

Use Event date to select the session's first-observed date. Use Product category, Device category, First-user source and First-user medium to filter the segment analysis. The detail table groups rows by product category and first-user source. It exposes the source breakdown while the medium slicer and device slicer narrow the same segment rows.

The segmented table uses session-category pairs. A session with funnel activity in more than one primary product category appears once for each observed category. Totals across categories therefore count pairs, not unique sessions. Keep category in the table when comparing acquisition sources. Do not remove category from the comparison and interpret summed pair counts as unique sessions.

First-user source and medium come from GA4 traffic_source fields. They describe how a user was first acquired, not the source/medium of a specific session. Do not label them as session attribution.

The four rates are stage-reach ratios based on the pair counts. Sessions may qualify for multiple stages and the source does not prove event order, so these are not strict sequential drop-off percentages. Blank dimension values are retained and should not be relabeled as a known channel or category.

## Metric cautions

- Daily Purchasers is a distinct count per date. Summing it over dates would produce purchaser-days, not unique customers.
- Mean Daily AOV is the unweighted average of daily AOV values. The mart does not expose a count of non-null-revenue transactions, so exact multi-day revenue / qualifying-transaction AOV cannot be reconstructed.
- Executive Session Purchase Conversion is recomputed from aggregated Funnel purchase-session and identified-session counts; it is not the average of precomputed daily percentages.
- Product-user conversion is only valid at single Product ID grain; the measure blanks multi-product/category totals.
- Category product revenue comes from item revenue; daily and device revenue come from transaction event revenue.
- The device mart is a full-window snapshot and does not inherit page date filters.
