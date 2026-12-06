# CommerceIQ E-commerce Analytics

A reusable Python analytics package for curated e-commerce SQL outputs, statistical experimentation and repeatable weekly reporting.

## Repository status and data provenance

The repository was empty when this implementation began. No Account 1 SQL views, metric dictionary, historical extracts or BigQuery access configuration were present. The package therefore includes a **starter contract adapter** and deterministic **synthetic fixtures** for tests and report-format examples. It does not claim business findings from those fixtures. The three investigation reports in `reports/investigations/` are explicitly marked as awaiting execution against the authoritative SQL outputs.

Before production analysis, copy `config/metric_contract.example.json` to `config/metric_contract.json`, then replace the view references and column aliases with the canonical Account 1 data contract. Python reads SQL-provided KPI fields and does not establish alternate definitions. The single metric recomputation helper exists only for explicit reconciliation tests.

## Package layout

- `src/commerceiq/data_access/`: optional BigQuery reader using Application Default Credentials.
- `src/commerceiq/data_loading.py`: CSV/Parquet and BigQuery loading.
- `src/commerceiq/quality.py`: schema, null, key, range and date checks.
- `src/commerceiq/analysis/`: product/funnel and customer summaries.
- `src/commerceiq/experimentation/`: independent synthetic experiment generator and evaluator.
- `src/commerceiq/statistics.py`: power, sample-size, confidence-interval and reconciliation utilities.
- `src/commerceiq/reporting/`: investigations and seven-day Markdown reporting.
- `tests/python/`: deterministic tests that do not connect to BigQuery.
- `tests/fixtures/`: small clearly illustrative CSV inputs.

## Local setup

```bash
python -m venv .venv
# Windows PowerShell: .venv\\Scripts\\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

For optional BigQuery support:

```bash
pip install -e ".[bigquery]"
gcloud auth application-default login
```

Set `BIGQUERY_PROJECT` in the environment or rely on the project configured in Application Default Credentials. Do not commit credentials. Populate the `views` section of your own contract JSON with fully qualified `project.dataset.view` identifiers.

## Run against curated local outputs

The loader expects files named after logical views, with `.csv` or `.parquet` extensions. Example:

```bash
python scripts/run_investigations.py --source local --input-dir data/curated --contract config/metric_contract.json
python -m commerceiq.reporting.weekly_report --source local --input-dir data/curated --contract config/metric_contract.json --as-of 2026-12-06 --output reports/weekly_report.md
```

Use `--source bigquery` with either command to read the views configured in the contract. BigQuery calls use the same configured logical views and do not refresh or alter the source tables. The folder should contain the logical views named in the contract: `product_performance`, `device_funnel`, `customer_summary`, `cohort_retention` and `weekly_kpis`. `funnel_by_stage` is available for stage-only analysis. The input files must be curated SQL outputs, not raw event exports.

## Simulated A/B experiment

```bash
python -m commerceiq.experimentation.evaluation --users 20000 --baseline 0.10 --mde 0.015 --seed 42
```

The JSON result is labelled simulated and must remain separate from historical business analysis. See `docs/experiment_methodology.md` for assumptions and interpretation.

## Example reporting output

`reports/examples/weekly_report_fixture.md` demonstrates the report layout using synthetic fixture rows only. Regenerate it with:

```bash
python scripts/generate_fixture_report.py
```

## BigQuery data access

`BigQueryReader` reads configured fully-qualified views through `google-cloud-bigquery`. Authentication is delegated to Application Default Credentials. BigQuery is optional and no local test requires credentials. The report and loader work with either CSV or Parquet extracts for repeatable offline execution.

## Historical/static data limitation

A report is generated only from the supplied static analytical inputs. No scheduler or process fetches new transactions. Date windows and period comparisons refer only to the dates available in the supplied outputs.
