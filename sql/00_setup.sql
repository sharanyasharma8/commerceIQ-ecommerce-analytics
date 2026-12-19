-- Replace YOUR_GCP_PROJECT in the SQL files with your own GCP project ID.
-- Keep the raw, staging, intermediate and mart datasets in the same BigQuery location.
CREATE SCHEMA IF NOT EXISTS `YOUR_GCP_PROJECT.commerceiq_raw`;
CREATE SCHEMA IF NOT EXISTS `YOUR_GCP_PROJECT.commerceiq_staging`;
CREATE SCHEMA IF NOT EXISTS `YOUR_GCP_PROJECT.commerceiq_intermediate`;
CREATE SCHEMA IF NOT EXISTS `YOUR_GCP_PROJECT.commerceiq_marts`;

-- Default raw-source view. The GCS landing CLI can repoint this view to a
-- Parquet external table without changing downstream transformation models.
CREATE VIEW IF NOT EXISTS `YOUR_GCP_PROJECT.commerceiq_raw.ga4_events_source` AS
SELECT
  _TABLE_SUFFIX AS source_table_suffix,
  source_record AS source_record
FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*` AS source_record;
