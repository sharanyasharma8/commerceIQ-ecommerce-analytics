# Investigation 1 — Product engagement versus add-to-cart conversion

**Status: Awaiting authoritative SQL output**

**Execution status:** Not run against historical business data. The target repository was empty at implementation time and no Account 1 product-performance view or metric contract was available. No numerical finding is asserted here.

## Business question

Do products with greater product-view engagement also exhibit stronger add-to-cart conversion, and which products warrant further review?

## Initial observation

Pending execution against the curated `product_performance` output. No fixture values are represented as business observations.

## Hypothesis

Product-view engagement is positively associated with product-level add-to-cart rate. The analysis is descriptive and cannot establish causality.

## Data required

The authoritative SQL output must provide product identifier/name, category, price band where available, product-view users and SQL-defined add-to-cart rate. The SQL data contract remains the authority for all KPI definitions and denominators.

## Analytical method

1. Rank products using the SQL-provided add-to-cart rate.
2. Estimate Spearman rank association between product views and that rate.
3. Screen unusual product-level rates with a median-absolute-deviation rule.
4. Compare category and price-band distributions with product counts and exposure volumes.

## Numerical results

**Not available.** No source-backed product-level extract was present. Results will be populated by `scripts/run_investigations.py` when authoritative output files are supplied.

## Appropriate tables

The executable report will include the top product rows, category/price-band summary and robust outlier screen.

## Data-quality caveats

Check product-level denominators, sparse exposures, stock availability, pricing changes, traffic source and category mix. Aggregate associations are not causal and can be confounded by the mix of products and visitors.

## Business interpretation and practical recommendation

Pending source-backed results. Once executed, use high-exposure/low-conversion products as diagnostic candidates, inspect stock, price, variants and page context, and validate intervention ideas with a separately randomised experiment.
