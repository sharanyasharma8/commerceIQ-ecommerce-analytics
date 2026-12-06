-- Event-parameter key and all item fields used by the SQL models, bounded to the sample window.
-- Parameter counts describe parameter entries, not event counts; item counts describe item rows.
WITH source_events AS (
  SELECT *
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
),
parameter_inventory AS (
  SELECT
    'event_parameter' AS record_type,
    parameter.key AS field_name,
    COUNT(*) AS record_count,
    COUNTIF(parameter.value.string_value IS NOT NULL) AS string_value_count,
    COUNTIF(parameter.value.int_value IS NOT NULL) AS int_value_count,
    COUNTIF(parameter.value.double_value IS NOT NULL) AS double_value_count,
    COUNTIF(parameter.value.float_value IS NOT NULL) AS float_value_count,
    0 AS non_null_item_value_count
  FROM source_events
  CROSS JOIN UNNEST(event_params) AS parameter
  GROUP BY field_name
),
item_rows AS (
  SELECT item.*
  FROM source_events
  CROSS JOIN UNNEST(items) AS item
),
item_inventory AS (
  SELECT 'item_field' AS record_type, 'item_id' AS field_name, COUNT(*) AS record_count,
         COUNTIF(NULLIF(TRIM(item_id), '') IS NOT NULL) AS string_value_count,
         0 AS int_value_count, 0 AS double_value_count, 0 AS float_value_count,
         COUNTIF(NULLIF(TRIM(item_id), '') IS NOT NULL) AS non_null_item_value_count
  FROM item_rows
  UNION ALL
  SELECT 'item_field', 'item_name', COUNT(*),
         COUNTIF(NULLIF(TRIM(item_name), '') IS NOT NULL), 0, 0, 0,
         COUNTIF(NULLIF(TRIM(item_name), '') IS NOT NULL)
  FROM item_rows
  UNION ALL
  SELECT 'item_field', 'item_brand', COUNT(*),
         COUNTIF(NULLIF(TRIM(item_brand), '') IS NOT NULL), 0, 0, 0,
         COUNTIF(NULLIF(TRIM(item_brand), '') IS NOT NULL)
  FROM item_rows
  UNION ALL
  SELECT 'item_field', 'item_category', COUNT(*),
         COUNTIF(NULLIF(TRIM(item_category), '') IS NOT NULL), 0, 0, 0,
         COUNTIF(NULLIF(TRIM(item_category), '') IS NOT NULL)
  FROM item_rows
  UNION ALL
  SELECT 'item_field', 'item_variant', COUNT(*),
         COUNTIF(NULLIF(TRIM(item_variant), '') IS NOT NULL), 0, 0, 0,
         COUNTIF(NULLIF(TRIM(item_variant), '') IS NOT NULL)
  FROM item_rows
  UNION ALL
  SELECT 'item_field', 'price', COUNT(*), 0, 0, 0, 0,
         COUNTIF(price IS NOT NULL)
  FROM item_rows
  UNION ALL
  SELECT 'item_field', 'price_in_usd', COUNT(*), 0, 0, 0, 0,
         COUNTIF(price_in_usd IS NOT NULL)
  FROM item_rows
  UNION ALL
  SELECT 'item_field', 'quantity', COUNT(*), 0, 0, 0, 0,
         COUNTIF(quantity IS NOT NULL)
  FROM item_rows
  UNION ALL
  SELECT 'item_field', 'item_revenue_in_usd', COUNT(*), 0, 0, 0, 0,
         COUNTIF(item_revenue_in_usd IS NOT NULL)
  FROM item_rows
)
SELECT
  record_type, field_name, record_count, string_value_count, int_value_count,
  double_value_count, float_value_count, non_null_item_value_count
FROM parameter_inventory
UNION ALL
SELECT
  record_type, field_name, record_count, string_value_count, int_value_count,
  double_value_count, float_value_count, non_null_item_value_count
FROM item_inventory
ORDER BY record_type, field_name;
