-- Verify all source field paths referenced by staging/profiling exist in every daily table.
-- Metadata-only check: no event payload scan. No rows means all required paths are present.
WITH daily_tables AS (
  SELECT COUNT(DISTINCT table_name) AS daily_table_count
  FROM \`bigquery-public-data.ga4_obfuscated_sample_ecommerce.INFORMATION_SCHEMA.TABLES\`
  WHERE REGEXP_CONTAINS(table_name, r'^events_[0-9]{8}$')
),
required_fields AS (
  SELECT field_path
  FROM UNNEST([
    'event_date',
    'event_name',
    'event_timestamp',
    'user_pseudo_id',
    'user_id',
    'event_params.key',
    'event_params.value.int_value',
    'event_params.value.string_value',
    'event_params.value.float_value',
    'event_params.value.double_value',
    'ecommerce.transaction_id',
    'ecommerce.total_item_quantity',
    'ecommerce.purchase_revenue_in_usd',
    'ecommerce.purchase_revenue',
    'ecommerce.refund_value_in_usd',
    'ecommerce.refund_value',
    'device.category',
    'device.operating_system',
    'device.web_info.browser',
    'traffic_source.source',
    'traffic_source.medium',
    'traffic_source.name',
    'items.item_id',
    'items.item_name',
    'items.item_brand',
    'items.item_category',
    'items.item_variant',
    'items.price',
    'items.price_in_usd',
    'items.quantity',
    'items.item_revenue_in_usd'
  ]) AS field_path
),
field_coverage AS (
  SELECT
    field_path,
    COUNT(DISTINCT table_name) AS tables_with_field
  FROM \`bigquery-public-data.ga4_obfuscated_sample_ecommerce.INFORMATION_SCHEMA.COLUMN_FIELD_PATHS\`
  WHERE REGEXP_CONTAINS(table_name, r'^events_[0-9]{8}$')
  GROUP BY field_path
)
SELECT
  required.field_path,
  COALESCE(coverage.tables_with_field, 0) AS tables_with_field,
  daily_tables.daily_table_count,
  IF(COALESCE(coverage.tables_with_field, 0) = daily_tables.daily_table_count,
     'PASS', 'FAIL') AS status
FROM required_fields AS required
CROSS JOIN daily_tables
LEFT JOIN field_coverage AS coverage USING (field_path)
WHERE COALESCE(coverage.tables_with_field, 0) != daily_tables.daily_table_count
ORDER BY required.field_path;
