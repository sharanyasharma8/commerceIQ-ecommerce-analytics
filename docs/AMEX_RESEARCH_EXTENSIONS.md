# Customer analytics and campaign response research

These are independent research tracks. They do not modify historical GA4 marts or the existing simulated recommendation-placement experiment.

## Customer value: UCI Online Retail II

Supply the UCI Online Retail II workbook or CSV. The loader removes cancelled invoices, non-positive quantities/prices, and rows without a usable customer/date. The study builds rolling six-month observation windows and predicts the next six months of customer revenue. It evaluates a random-forest model against historical observed revenue using MAE, WAPE, rank correlation, predicted-value deciles and clustering stability.

The target is **future positive-invoice sales revenue before returns**, not net revenue, net customer lifetime value or profit. The loader excludes cancelled invoices and non-positive quantity/price lines; it does not net returns against their original sale lines. The source does not provide full acquisition, service or contribution costs. Keep wholesale customers, cancellations and missing customer identifiers in the data-quality review. The default loader excludes records that cannot support identified purchase analysis.

Install and run:

    python -m pip install -e ".[research,dev]"
    python scripts/run_customer_value_research.py --input path/to/online_retail_ii.xlsx --horizon-months 6 --output-dir reports/customer_value

The script writes a JSON summary and CSV prediction/decile/segment tables. No dataset is bundled and no result is reported until the supplied workbook is executed.

## Campaign response: Hillstrom email experiment

Provide the randomized Hillstrom email experiment CSV. The evaluator compares men's email versus no email and women's email versus no email, separately. It compares response-propensity targeting with S-learner and T-learner uplift rankings on a held-out randomized sample. Results include Qini-area estimates and inverse-propensity-weighted conversion policy values.

Install the optional research extra and run:

    python scripts/run_hillstrom_uplift.py --input path/to/hillstrom.csv --output reports/hillstrom_uplift.json

Campaign costs and contribution margins are not provided by this dataset, so the evaluator does not calculate ROI. The current CI tests use generated fixtures only; they verify implementation behavior, not the effect of a real email campaign.

## Interpretation safeguards

- Do not merge either research dataset into the GA4 warehouse.
- Do not describe the GA4 three-month RFM snapshot as predictive CLV.
- Do not call future revenue profit or customer contribution.
- Do not interpret predicted conversion as incremental treatment response.
- Evaluate policy rankings on held-out randomized users.
- Do not calculate campaign ROI without defensible campaign costs and contribution margins.


## Dataset sources and attribution

- UCI Online Retail II: https://archive.ics.uci.edu/dataset/502/online+retail+ii
  - Citation: Chen, D. (2012). *Online Retail II* [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5CG6D.
  - License: Creative Commons Attribution 4.0 International (CC BY 4.0). Retain this attribution when redistributing derived material.
- Hillstrom email experiment: https://blog.minethatdata.com/2008/03/minethatdata-e-mail-analytics-and-data.html
  - The original description identifies the three randomized groups (men's email, women's email, and no email) and the observed visit, conversion and spend outcomes. Follow the source's terms when obtaining or redistributing its CSV.

These are public research datasets, not Deliverables Agency client data and not evidence of professional internship outcomes.
