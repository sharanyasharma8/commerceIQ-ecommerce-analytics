-- Replace YOUR_GCP_PROJECT in the SQL files with your own GCP project ID.
-- Create these datasets in the same BigQuery location as the public source dataset.
CREATE SCHEMA IF NOT EXISTS `YOUR_GCP_PROJECT.commerceiq_staging`;
CREATE SCHEMA IF NOT EXISTS `YOUR_GCP_PROJECT.commerceiq_intermediate`;
CREATE SCHEMA IF NOT EXISTS `YOUR_GCP_PROJECT.commerceiq_marts`;
