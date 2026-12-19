# Power BI report

The Power BI project contains a four-page ecommerce report and a semantic model over the six frozen v1.0 marts plus the additive v1.1 funnel-segmentation mart.

## Report pages

1. Executive Overview: gross purchase revenue, canonical transactions, mean daily AOV, identified sessions, session purchase conversion and purchasing-customer snapshot.
2. Product Analytics: product item-row activity, category item revenue, units sold and product-level descriptive user ratios.
3. Customer Intelligence: monthly purchasing cohorts, new and repeat purchasers by activity month, and observed-window RFM measures.
4. Funnel Diagnostics: session-category-pair reach by event date, product category, device and first-user acquisition source/medium, with denominator context and interpretation notes.

## Semantic model

The model imports the six frozen v1.0 marts plus the additive v1.1 `mart_funnel_segment_performance` table. It includes two role-playing date dimensions, five single-direction date relationships and 53 explicit DAX measures. The PBIR report definition contains 39 visuals.

Product, customer RFM and device tables are full-window snapshots. They are not filtered by the event-date slicer. The report labels this behavior and avoids presenting unsupported date-filtered measures.

## Files

- `CommerceIQ.pbip`: Power BI project entry point.
- `CommerceIQ.Report/`: report pages, visual definitions and theme.
- `CommerceIQ.SemanticModel/`: TMDL tables, relationships, measures and Power Query expressions.
- `model_documentation.md`: table grains, relationships and measure definitions.
- `report_specification.md`: page contents and interpretation rules.
- `dashboard_usage_guide.md`: page usage and filter behavior.
- `data_source_and_refresh.md`: connector setup and refresh procedure.
- `validation/`: independent BigQuery SQL and DAX reconciliation references.
- `screenshots/`: final visual evidence location.


## Presentation and visual evidence

The four-page report is part of the wider CommerceIQ portfolio story. See [the project presentation guide](../docs/portfolio_presentation.md) for the project narrative and metric interpretation boundaries. The `screenshots/` folder intentionally documents the capture procedure; genuine page screenshots and a refreshed PBIX must come from Power BI Desktop after a successful refresh and visual review.

## Open and refresh

Open `CommerceIQ.pbip` in the current 64-bit Power BI Desktop. The model parameters are preconfigured:

| Parameter | Value |
|---|---|
| `pBillingProjectId` | `commerceiq-ecommerce-analytics` |
| `pDataProjectId` | `commerceiq-ecommerce-analytics` |
| `pMartsDataset` | `commerceiq_marts` |

Build the additive v1.1 table using `sql/99_build_funnel_segment_performance.sql`, then authenticate through the native Google BigQuery connector and refresh all seven tables. Follow `data_source_and_refresh.md` for the full procedure.

The source project is maintained as PBIP, PBIR and TMDL. The funnel extension counts session-category pairs, keeps first-user source/medium semantics explicit and does not claim sequential stage drop-offs. A genuine refreshed `.pbix` file and rendered page screenshots must be produced after Desktop load, refresh and visual review. Static source validation does not replace those steps.
