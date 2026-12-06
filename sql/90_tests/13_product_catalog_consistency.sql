-- Report product IDs with conflicting names, brands, or primary categories.
-- WARN is expected where obfuscated source attributes vary; dim_products selects
-- the latest non-null observed attribute with a deterministic tie-break.
SELECT
  product_id,
  COUNT(*) AS observed_item_rows,
  COUNT(DISTINCT item_name) AS distinct_non_null_names,
  COUNT(DISTINCT item_brand) AS distinct_non_null_brands,
  COUNT(DISTINCT item_category) AS distinct_non_null_primary_categories,
  ARRAY_AGG(DISTINCT item_name IGNORE NULLS LIMIT 10) AS observed_names,
  ARRAY_AGG(DISTINCT item_category IGNORE NULLS LIMIT 10) AS observed_primary_categories,
  'WARN' AS status
FROM \`YOUR_GCP_PROJECT.commerceiq_staging.stg_item_events\`
WHERE product_id IS NOT NULL
GROUP BY product_id
HAVING COUNT(DISTINCT item_name) > 1
    OR COUNT(DISTINCT item_brand) > 1
    OR COUNT(DISTINCT item_category) > 1
ORDER BY observed_item_rows DESC, product_id;
