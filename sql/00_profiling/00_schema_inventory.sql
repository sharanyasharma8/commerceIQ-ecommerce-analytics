-- Live root and nested-field inventory across the daily source tables.
-- Metadata-only query; it does not scan event payload values.
WITH daily_tables AS (
  SELECT COUNT(DISTINCT table_name) AS daily_table_count
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.INFORMATION_SCHEMA.TABLES`
  WHERE REGEXP_CONTAINS(table_name, r'^events_[0-9]{8}$')
),
field_inventory AS (
  SELECT
    field_path,
    data_type,
    COUNT(DISTINCT table_name) AS tables_with_field,
    MIN(table_name) AS first_table_name,
    MAX(table_name) AS last_table_name
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.INFORMATION_SCHEMA.COLUMN_FIELD_PATHS`
  WHERE REGEXP_CONTAINS(table_name, r'^events_[0-9]{8}$')
  GROUP BY field_path, data_type
)
SELECT
  inventory.field_path,
  inventory.data_type,
  inventory.tables_with_field,
  tables.daily_table_count,
  SAFE_DIVIDE(inventory.tables_with_field, tables.daily_table_count) AS table_coverage_rate,
  inventory.first_table_name,
  inventory.last_table_name
FROM field_inventory AS inventory
CROSS JOIN daily_tables AS tables
WHERE
  inventory.field_path IN (
    'event_date', 'event_name', 'event_timestamp', 'user_pseudo_id', 'user_id',
    'event_params', 'items', 'ecommerce.transaction_id',
    'ecommerce.purchase_revenue_in_usd', 'ecommerce.purchase_revenue',
    'ecommerce.refund_value_in_usd', 'ecommerce.refund_value',
    'device.category', 'device.operating_system', 'device.web_info.browser',
    'traffic_source.source', 'traffic_source.medium', 'traffic_source.name'
  )
  OR STARTS_WITH(inventory.field_path, 'event_params.')
  OR STARTS_WITH(inventory.field_path, 'items.')
ORDER BY inventory.field_path, inventory.data_type;
