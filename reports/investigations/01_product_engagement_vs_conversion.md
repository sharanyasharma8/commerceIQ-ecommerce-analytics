# Investigation 1 — Product engagement versus add-to-cart activity

**Status: Awaiting source execution — blocked**

**Exact blocker:** The execution environment has no `BIGQUERY_PROJECT`, no Application Default Credentials identity, and no local mart extract. The current main branch has the v1.0 contract and profiling SQL but does not contain SQL that materialises `mart_product_performance`. No BigQuery query was run; no numerical GA4 finding is asserted. See `docs/round2_source_execution_blockers.md` for the verified blocker and runnable commands.

## Business question

Do products with more item-level product-view engagement also show more add-to-cart activity, and which products warrant review?

## Initial observation

Pending execution against the curated product mart. No synthetic fixture values are represented as GA4 findings.

## Hypothesis

Products with greater product-view item-event volume tend to show greater add-to-cart item-event volume. This is a descriptive relationship, not a causal effect.

## Data used

Account 1 `mart_product_performance`: `product_id`, `product_name`, `category`, `product_view_events`, `add_to_cart_events`, `product_view_users`, and `buyer_users`, plus available product revenue/units fields.

## Analytical method

1. Rank products by source `add_to_cart_events` and inspect `product_view_events`.
2. Calculate Spearman rank association between those source counts.
3. Screen unusual add-to-cart event counts with a median-absolute-deviation rule.
4. Summarise category counts; include price bands only if a later contract version explicitly supplies them.

## Numerical results

**Pending BigQuery execution.** The executable report writes the association, top product table, category comparison and outlier table from the supplied view.

## Data-quality caveats

- The v1.0 product mart has item-row event counts and distinct user counts, but **does not publish a product-level add-to-cart conversion rate**. Python does not construct a rate using unlike or assumed denominators.
- Product views and add-to-cart actions are item rows, not unique sessions.
- The v1.0 mart does not publish a price-band dimension; price-band comparisons are therefore unavailable without an announced SQL contract extension.
- Product inventory, pricing, traffic intent and category mix can confound volume associations.

## Business interpretation

The count relationship can identify diagnostic candidates, but it is not a probability of carting or a conversion lift. It cannot support a causal claim.

## Practical recommendation

Use the source counts and exposure context to identify high-engagement products with unusually low cart activity. Review stock, variants, price and traffic composition. Request a denominator-aligned SQL product conversion KPI before using conversion-rate claims.