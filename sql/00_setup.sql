-- Replace YOUR_GCP_PROJECT with the target project ID.
-- Keep all warehouse datasets in one location.
CREATE SCHEMA IF NOT EXISTS `YOUR_GCP_PROJECT.commerceiq_raw`;
CREATE SCHEMA IF NOT EXISTS `YOUR_GCP_PROJECT.commerceiq_staging`;
CREATE SCHEMA IF NOT EXISTS `YOUR_GCP_PROJECT.commerceiq_intermediate`;
CREATE SCHEMA IF NOT EXISTS `YOUR_GCP_PROJECT.commerceiq_marts`;

-- This view can point to the public source or a Parquet snapshot.
CREATE VIEW IF NOT EXISTS `YOUR_GCP_PROJECT.commerceiq_raw.ga4_events_source` AS
SELECT
  _TABLE_SUFFIX AS source_table_suffix,
  source_record AS source_record
FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*` AS source_record;
