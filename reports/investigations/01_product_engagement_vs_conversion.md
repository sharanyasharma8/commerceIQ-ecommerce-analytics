# Investigation 1 — Product engagement versus add-to-cart activity

**Status: Awaiting authenticated Python read of the materialised source mart**

**Exact blocker:** Account 1 has materialised all six marts in BigQuery Sandbox project `commerceiq-ecommerce-analytics`. Account 1's latest branch head is `7aa84855de2c907285861c6754ea32293289b88d`; it includes `sql/97_profile_all.sql` for the five source profilers and the strengthened `sql/98_validate_all.sql`. Neither current script has yet been run/reviewed against the already-materialised tables. This Python execution environment has no Google ADC identity, the BigQuery connector is disabled by the account administrator, and no actual mart export is attached. The Python read has not been run here; no numerical GA4 finding is asserted. See `docs/round3_actual_data_execution.md` for the direct BigQuery and PowerShell export routes.

## Business question

Do products with more item-level product-view engagement also show more add-to-cart activity, and which products warrant review?

## Initial observation

Pending execution against the curated product mart. No synthetic fixture values are represented as GA4 findings.

## Hypothesis

Products with greater product-view item-row volume tend to show greater add-to-cart item-row volume. This is a descriptive relationship, not a causal effect.

## Data used

Account 1 `mart_product_performance`: `product_id`, `product_name`, `category`, `product_view_item_rows`, `add_to_cart_item_rows`, `purchase_item_rows`, `product_view_users`, and `buyer_users`, plus available product revenue/units fields.

## Analytical method

1. Rank products by source `add_to_cart_item_rows` and inspect `product_view_item_rows`.
2. Calculate Spearman rank association between those two source item-row counts.
3. Screen unusual add-to-cart item-row counts with a median-absolute-deviation rule.
4. Summarise category counts; include price bands only if a later contract version explicitly supplies them.

## Numerical results

**Pending BigQuery execution.** The executable report writes the association, top product table, category comparison and outlier table from the supplied view.

## Data-quality caveats

- The v1.0 product mart has item-row action counts and distinct user counts, but **does not publish a product-level add-to-cart conversion rate**. Python does not construct a rate using unlike or assumed denominators.
- Product view, add-to-cart, and purchase fields are item rows, not total events, unique sessions, or transaction counts.
- The v1.0 mart does not publish a price-band dimension; price-band comparisons are therefore unavailable without an announced SQL contract extension.
- Product inventory, pricing, traffic intent and category mix can confound volume associations.

## Business interpretation

The item-row count relationship can identify diagnostic candidates, but it is not a probability of carting or a conversion lift. It cannot support a causal claim.

## Practical recommendation

Use the source counts and exposure context to identify high-engagement products with unusually low cart activity. Review stock, variants, price and traffic composition. Request a denominator-aligned SQL product conversion KPI before using conversion-rate claims.