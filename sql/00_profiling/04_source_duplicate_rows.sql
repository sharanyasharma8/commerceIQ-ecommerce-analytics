-- Find exact duplicate source records within the sample window.
-- Exact duplicate rows are indistinguishable because this export sample does not
-- expose a universal source event primary key.
WITH source_rows AS (
  SELECT
    _TABLE_SUFFIX AS source_table_suffix,
    TO_JSON_STRING(event_row) AS source_record_json
  FROM \`bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*\` AS event_row
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
),
duplicate_groups AS (
  SELECT
    source_table_suffix,
    source_record_json,
    COUNT(*) AS duplicate_rows
  FROM source_rows
  GROUP BY source_table_suffix, source_record_json
  HAVING COUNT(*) > 1
)
SELECT
  source_table_suffix,
  COUNT(*) AS duplicate_groups,
  SUM(duplicate_rows - 1) AS excess_source_rows
FROM duplicate_groups
GROUP BY source_table_suffix
ORDER BY source_table_suffix;
