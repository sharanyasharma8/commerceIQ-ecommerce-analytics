# SQL setup and execution

## Before you start

You need a cloud project, access to the public event sample and permission to create datasets and tables. Keep the warehouse datasets in the US location.

The default source view reads the public event tables. The optional storage workflow exports the same date window to Parquet and switches the view only after the export has passed its checks.

Do not add credentials, access tokens or downloaded source data to the repository.

## Project settings

The project is configured for `commerceiq-ecommerce-analytics`.

The main SQL scripts are:

- `sql/97_profile_all.sql` checks the source fields and values. It does not build warehouse tables.
- `sql/99_build_all.sql` builds all 15 models.
- `sql/99_build_funnel_segment_performance.sql` builds only the two version 1.1 extension tables.
- `sql/98_validate_all.sql` runs the fixture and 25 data quality checks.

Use the configured project as written. For another project, replace the project ID in the combined scripts and replace `YOUR_GCP_PROJECT` in modular SQL files.

Run `sql/00_setup.sql` only when running modular model files one at a time. The combined build script creates the datasets.

## Source setup

The raw source view is `commerceiq_raw.ga4_events_source`.

To use the public source, run `sql/00_setup.sql` or the main build script. The view is created only when it does not already exist.

To use a storage snapshot, follow [the storage guide](gcs_landing.md). The landing script creates a versioned Parquet snapshot, checks it and then updates the source view. The downstream SQL models keep the same source view.

## Build the warehouse

For a new build, open `sql/99_build_all.sql` and run the full script using GoogleSQL. It builds two staging models, six intermediate models and seven marts.

The original six marts keep the version 1.0 contract. The additional funnel segment mart is a separate version 1.1 extension.

For an existing warehouse, run `sql/99_build_funnel_segment_performance.sql` to create only the session category bridge and the funnel segment mart. Do not run the full build when you only need this extension.

## Profile and validate

Run `sql/97_profile_all.sql` and review every result set. It checks table coverage, event names, identifiers, nested parameters, item fields and duplicate records.

Run `sql/98_validate_all.sql` after the models exist. It includes the event item fixture and all 25 checks.

Review the returned rows. A completed query does not mean every check passed. Record the job IDs and actual results in [the data quality report](data_quality_report.md).

## SQL performance study

Follow [the performance guide](sql_performance_benchmark.md) to compare the original staging query with the optimised query.

The benchmark checks row counts and every output field before comparing filtered reads. It records bytes processed, bytes billed, slot time and duration. Do not report a performance gain until the live comparison has passed and the actual values have been reviewed.

The [cloud runtime guide](cloud_runtime_acceptance.md) describes the manual workflow and its one time identity setup.

## Cost and data limits

- Check the query estimate before running source scans.
- Keep the source date filter from 1 November 2020 to 31 January 2021.
- Run profiling queries once and save the results.
- Exact duplicate checks read and serialize full source rows. Run them when needed.
- The baseline benchmark creates a second staging table. Check the available storage first.
- A bytes billed limit does not limit storage charges.
- Stop when a storage or query quota is reached. Do not enable paid billing just to force a run.

## Model rules

Events, sessions, transactions and items have different grains.

A session needs both the user ID and session ID. A transaction needs a non empty transaction ID. Event revenue stays at event or transaction grain. Item revenue stays at item grain. Refunds are checked but are not subtracted from gross purchase revenue.

Funnel measures describe session reach. They do not prove event order. First user source and medium are not session attribution. Cohorts use the first purchase observed in the sample window. RFM describes the same observation window and is not lifetime value.

See [the data dictionary](data_dictionary.md) and [the metric dictionary](metric_dictionary.md) for field and measure definitions.
