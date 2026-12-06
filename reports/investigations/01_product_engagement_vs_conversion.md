# Product engagement versus add-to-cart activity

**Data status:** The analysis method and report generator are implemented. Source-backed numerical results are pending execution against the materialised `mart_product_performance` table. No fixture values are presented as historical sample findings.

## Business question

Do products with more item-level product-view engagement also show more add-to-cart activity, and which products warrant review?

## Initial observation

Pending execution against the curated product mart.

## Hypothesis

Products with greater product-view item-row volume tend to show greater add-to-cart item-row volume. This is a descriptive relationship, not a causal effect.

## Data used

`mart_product_performance`: `product_id`, `product_name`, `category`, `product_view_item_rows`, `add_to_cart_item_rows`, `purchase_item_rows`, `product_view_users`, and `buyer_users`, plus available product revenue and unit fields.

## Analytical method

1. Rank products by source `add_to_cart_item_rows` and inspect `product_view_item_rows`.
2. Calculate Spearman rank association between those two source item-row counts.
3. Screen unusual add-to-cart item-row counts with a median-absolute-deviation rule.
4. Summarise category counts. Include price bands only if the data contract contains an actual price-band field.

## Numerical results

Pending execution against the actual curated mart. The report generator produces the association, ranked product table, category comparison and outlier table.

## Data-quality caveats

- The v1.0 product mart has item-row action counts and distinct user counts, but does not publish a product-level add-to-cart conversion rate. No rate is constructed using assumed denominators.
- Product view, add-to-cart and purchase fields are item rows, not event totals, unique sessions or transaction counts.
- The v1.0 mart does not publish a price-band dimension.
- Product inventory, pricing, traffic intent and category mix can confound volume associations.

## Business interpretation

The item-row count relationship can identify diagnostic candidates, but it is not a probability of carting or a conversion lift. It cannot support a causal claim.

## Practical recommendation

Use source counts and exposure context to identify high-engagement products with unusually low cart activity. Review stock, variants, price and traffic composition. A denominator-aligned product conversion metric requires an explicitly defined addition to the data contract.