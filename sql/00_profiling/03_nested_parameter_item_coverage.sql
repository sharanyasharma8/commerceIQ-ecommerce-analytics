-- Event-parameter key and item field coverage, bounded to the documented sample window.
-- Parameter counts describe parameter entries, not event counts.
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
    COUNTIF(parameter.value.double_value IS NOT NULL OR parameter.value.float_value IS NOT NULL) AS numeric_value_count
  FROM source_events
  CROSS JOIN UNNEST(event_params) AS parameter
  GROUP BY field_name
),
item_inventory AS (
  SELECT
    'item_field' AS record_type,
    'item_id' AS field_name,
    COUNT(*) AS record_count,
    COUNTIF(NULLIF(TRIM(item.item_id), '') IS NOT NULL) AS string_value_count,
    0 AS int_value_count,
    0 AS numeric_value_count
  FROM source_events
  CROSS JOIN UNNEST(items) AS item
  UNION ALL
  SELECT
    'item_field', 'item_name', COUNT(*),
    COUNTIF(NULLIF(TRIM(item.item_name), '') IS NOT NULL), 0, 0
  FROM source_events
  CROSS JOIN UNNEST(items) AS item
  UNION ALL
  SELECT
    'item_field', 'quantity', COUNT(*), 0,
    COUNTIF(item.quantity IS NOT NULL), 0
  FROM source_events
  CROSS JOIN UNNEST(items) AS item
  UNION ALL
  SELECT
    'item_field', 'item_revenue_in_usd', COUNT(*), 0, 0,
    COUNTIF(item.item_revenue_in_usd IS NOT NULL)
  FROM source_events
  CROSS JOIN UNNEST(items) AS item
)
SELECT * FROM parameter_inventory
UNION ALL
SELECT * FROM item_inventory
ORDER BY record_type, field_name;
