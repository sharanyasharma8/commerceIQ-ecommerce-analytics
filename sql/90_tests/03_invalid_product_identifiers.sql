-- Missing product IDs are warnings; negative quantities fail.
WITH item_quality AS (
  SELECT
    COUNT(*) AS item_rows,
    COUNTIF(product_id IS NULL) AS missing_product_id_rows,
    COUNTIF(quantity IS NULL) AS null_quantity_rows,
    COUNTIF(quantity < 0) AS negative_quantity_rows
  FROM `YOUR_GCP_PROJECT.commerceiq_staging.stg_item_events`
)
SELECT
  *,
  IF(negative_quantity_rows > 0, 'FAIL',
     IF(missing_product_id_rows > 0 OR null_quantity_rows > 0, 'WARN', 'PASS')) AS status
FROM item_quality;
