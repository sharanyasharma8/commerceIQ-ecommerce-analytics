#!/usr/bin/env python3
"""Static source validation for the CommerceIQ PBIP/PBIR/TMDL project.

This does not replace Power BI Desktop loading, BigQuery refresh, DAX execution,
numerical reconciliation, or rendered screenshot review.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "CommerceIQ.Report"
MODEL = ROOT / "CommerceIQ.SemanticModel"
CONTRACT = ROOT / "docs" / "data_contract.md"
TICK = chr(96)

MARTS = [
    ("Daily KPIs", "mart_daily_kpis"),
    ("Funnel", "mart_funnel_performance"),
    ("Product Performance", "mart_product_performance"),
    ("Customer Cohorts", "mart_customer_cohorts"),
    ("Customer RFM", "mart_customer_rfm"),
    ("Device Performance", "mart_device_performance"),
]
EXPECTED_PAGES = [
    "Executive Overview",
    "Product Analytics",
    "Customer Intelligence",
    "Funnel Diagnostics",
]
errors: list[str] = []
checks = 0


def check(condition: bool, message: str) -> None:
    global checks
    checks += 1
    if not condition:
        errors.append(message)


def read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        errors.append(f"{path.relative_to(ROOT)}: invalid or missing JSON ({exc})")
        return {}


def contract_columns(source_name: str, ordinal: int) -> set[str]:
    if not CONTRACT.exists():
        errors.append("docs/data_contract.md is missing. Restore the canonical v1.0 data contract before running validation.")
        return set()
    source = CONTRACT.read_text(encoding="utf-8")
    # Accept both backtick-wrapped and plain-text frozen contract headings.
    heading = re.search(
        rf"^##\s+{ordinal}\.\s+`?{re.escape(source_name)}`?\s*$",
        source,
        flags=re.MULTILINE,
    )
    if not heading:
        errors.append(f"Contract section not found: {source_name}")
        return set()
    next_heading = re.search(r"^##\s+", source[heading.end():], flags=re.MULTILINE)
    end = heading.end() + next_heading.start() if next_heading else len(source)
    section = source[heading.start():end]
    column_pattern = r"^\|\s*`?([^`|]+)`?\s*\|\s*[A-Z0-9]+\s*\|"
    return {name.strip() for name in re.findall(column_pattern, section, flags=re.MULTILINE)}


def contract_type_map(source_name: str, ordinal: int) -> dict[str, str]:
    if not CONTRACT.exists():
        return {}
    source = CONTRACT.read_text(encoding="utf-8")
    heading = re.search(
        rf"^##\s+{ordinal}\.\s+[\x60]?{re.escape(source_name)}[\x60]?\s*$",
        source,
        flags=re.MULTILINE,
    )
    if not heading:
        return {}
    next_heading = re.search(r"^##\s+", source[heading.end():], flags=re.MULTILINE)
    end = heading.end() + next_heading.start() if next_heading else len(source)
    section = source[heading.start():end]
    column_pattern = r"^\|\s*[\x60]?([^|\x60]+)[\x60]?\s*\|\s*([A-Z0-9]+)\s*\|"
    return {
        name.strip(): data_type.strip()
        for name, data_type in re.findall(column_pattern, section, flags=re.MULTILINE)
    }


def tmdl_source_type_map(text: str) -> dict[str, str]:
    """Map each BigQuery source column to its authored TMDL data type."""
    source_types = {}
    blocks = re.finditer(
        r"^\s*column '([^']+)'(.*?)(?=^\s*(?:column|measure|partition)\s|\Z)",
        text,
        flags=re.MULTILINE | re.DOTALL,
    )
    for match in blocks:
        block = match.group(2)
        source_match = re.search(
            r"^\s*sourceColumn:\s*([a-zA-Z0-9_]+)", block, flags=re.MULTILINE
        )
        type_match = re.search(
            r"^\s*dataType:\s*([a-zA-Z0-9_]+)", block, flags=re.MULTILINE
        )
        if source_match and type_match:
            source_types[source_match.group(1)] = type_match.group(1)
    return source_types


def parse_tmdl(path: Path) -> dict:
    if not path.exists():
        errors.append(f"Missing TMDL table: {path.relative_to(ROOT)}")
        return {"columns": set(), "measures": set(), "source_columns": set(), "m_columns": set(), "text": ""}
    text = path.read_text(encoding="utf-8")
    return {
        "columns": set(re.findall(r"^\s*column '([^']+)'", text, flags=re.MULTILINE)),
        "measures": set(re.findall(r"^\s*measure '([^']+)'", text, flags=re.MULTILINE)),
        "source_columns": set(re.findall(r"^\s*sourceColumn:\s*([a-zA-Z0-9_]+)", text, flags=re.MULTILINE)),
        "m_columns": set(re.findall(r'\{"([^"]+)",\s*(?:Int64\.Type|type\s+[a-zA-Z]+)', text)),
        "text": text,
    }


def measure_definition(table_text: str, measure_name: str) -> str:
    """Return one measure body so its business calculation can be checked."""
    match = re.search(
        rf"^\s*measure '{re.escape(measure_name)}' =\s*\n(.*?)(?=^\s*(?:measure|column|partition)\s|\Z)",
        table_text,
        flags=re.MULTILINE | re.DOTALL,
    )
    return match.group(1) if match else ""


def main() -> int:
    pbip = read_json(ROOT / "CommerceIQ.pbip")
    check(
        any(item.get("report", {}).get("path") == "CommerceIQ.Report"
            for item in pbip.get("artifacts", [])),
        "CommerceIQ.pbip does not point to CommerceIQ.Report.",
    )
    binding = read_json(REPORT / "definition.pbir")
    check(
        binding.get("datasetReference", {}).get("byPath", {}).get("path")
        == "../CommerceIQ.SemanticModel",
        "Report binding does not point to ../CommerceIQ.SemanticModel.",
    )

    report_json = read_json(REPORT / "definition" / "report.json")
    theme_name = report_json.get("themeCollection", {}).get("customTheme", {}).get("name")
    theme_items = [
        item
        for package in report_json.get("resourcePackages", [])
        for item in package.get("items", [])
        if item.get("type") == "CustomTheme"
    ]
    check(bool(theme_name), "Custom report theme is not registered.")
    check(
        any(item.get("name") == theme_name and item.get("path") == theme_name
            for item in theme_items),
        "Custom theme registration does not match its resource path.",
    )
    check(
        (REPORT / "StaticResources" / "RegisteredResources" / str(theme_name)).exists(),
        "Registered report theme file is missing.",
    )

    pages_manifest = read_json(REPORT / "definition" / "pages" / "pages.json")
    page_order = pages_manifest.get("pageOrder", [])
    check(len(page_order) == 4, f"Expected 4 report pages; found {len(page_order)}.")
    display_names = []
    for page_id in page_order:
        page_json = read_json(REPORT / "definition" / "pages" / page_id / "page.json")
        display_names.append(page_json.get("displayName", ""))
    check(display_names == EXPECTED_PAGES, f"Unexpected page order/names: {display_names!r}.")
    check(pages_manifest.get("activePageName") in page_order,
          "Active report page is not in pageOrder.")

    inventory: dict[str, dict] = {}
    total_measures = 0
    for ordinal, (model_name, source_name) in enumerate(MARTS, start=1):
        item = parse_tmdl(MODEL / "definition" / "tables" / f"{model_name}.tmdl")
        inventory[model_name] = item
        expected = contract_columns(source_name, ordinal)
        expected_types = contract_type_map(source_name, ordinal)
        power_query_types = {
            "DATE": "date",
            "INT64": "Int64.Type",
            "NUMERIC": "number",
            "STRING": "text",
        }
        semantic_model_types = {
            "DATE": "dateTime",
            "INT64": "int64",
            "NUMERIC": "double",
            "STRING": "string",
        }
        actual_m_types = {
            column: normalized_type
            for column, raw_type in re.findall(
                r'\{"([^"]+)",\s*(Int64\.Type|type\s+[a-zA-Z]+)', item["text"]
            )
            for normalized_type in [raw_type.removeprefix("type ").strip()]
        }
        actual_tmdl_types = tmdl_source_type_map(item["text"])
        check(
            set(expected_types) == expected,
            f"{model_name} contract type map did not parse all expected columns.",
        )
        for source_column, bigquery_type in expected_types.items():
            expected_m_type = power_query_types.get(bigquery_type)
            expected_tmdl_type = semantic_model_types.get(bigquery_type)
            check(
                actual_m_types.get(source_column) == expected_m_type,
                f"{model_name}.{source_column}: Power Query type mismatch; "
                f"expected {expected_m_type}, found {actual_m_types.get(source_column)}.",
            )
            check(
                actual_tmdl_types.get(source_column) == expected_tmdl_type,
                f"{model_name}.{source_column}: TMDL data type mismatch; "
                f"expected {expected_tmdl_type}, found {actual_tmdl_types.get(source_column)}.",
            )
        check(
            not (item["columns"] & item["measures"]),
            f"{model_name} has measure/column name collisions: {sorted(item['columns'] & item['measures'])}.",
        )
        check(bool(expected), f"No contract columns parsed for {source_name}.")
        check(
            item["m_columns"] == expected,
            f"{model_name} Power Query type map mismatch; "
            f"missing={sorted(expected - item['m_columns'])}, "
            f"extra={sorted(item['m_columns'] - expected)}.",
        )
        check(
            item["source_columns"] == expected,
            f"{model_name} source columns mismatch; "
            f"missing={sorted(expected - item['source_columns'])}, "
            f"extra={sorted(item['source_columns'] - expected)}.",
        )
        total_measures += len(item["measures"])

    extension_name = "Funnel Segment Performance"
    extension = parse_tmdl(MODEL / "definition" / "tables" / "Funnel Segment Performance.tmdl")
    inventory[extension_name] = extension
    extension_types = {
        "event_date": ("date", "dateTime"),
        "product_category": ("text", "string"),
        "device_category": ("text", "string"),
        "first_user_source": ("text", "string"),
        "first_user_medium": ("text", "string"),
        "sessions": ("Int64.Type", "int64"),
        "product_view_sessions": ("Int64.Type", "int64"),
        "add_to_cart_sessions": ("Int64.Type", "int64"),
        "checkout_sessions": ("Int64.Type", "int64"),
        "purchase_sessions": ("Int64.Type", "int64"),
        "view_to_cart_rate": ("number", "double"),
        "cart_to_checkout_rate": ("number", "double"),
        "checkout_to_purchase_rate": ("number", "double"),
        "session_purchase_conversion_rate": ("number", "double"),
    }
    extension_columns = set(extension_types)
    actual_extension_m = {
        column: normalized_type
        for column, raw_type in re.findall(
            r'\{"([^"]+)",\s*(Int64\.Type|type\s+[a-zA-Z]+)', extension["text"]
        )
        for normalized_type in [raw_type.removeprefix("type ").strip()]
    }
    actual_extension_tmdl = tmdl_source_type_map(extension["text"])
    check(extension["source_columns"] == extension_columns,
          "Funnel Segment Performance source-column mapping does not match its 14-column v1.1 schema.")
    check(extension["m_columns"] == extension_columns,
          "Funnel Segment Performance Power Query mapping does not contain exactly 14 fields.")
    for column, (m_type, tmdl_type) in extension_types.items():
        check(actual_extension_m.get(column) == m_type,
              f"Funnel Segment Performance.{column}: expected M type {m_type}, found {actual_extension_m.get(column)}.")
        check(actual_extension_tmdl.get(column) == tmdl_type,
              f"Funnel Segment Performance.{column}: expected TMDL type {tmdl_type}, found {actual_extension_tmdl.get(column)}.")
    check(not (extension["columns"] & extension["measures"]),
          "Funnel Segment Performance has measure/column name collisions.")
    check(len(extension["measures"]) == 10,
          f"Expected 10 segment measures, found {len(extension['measures'])}.")
    total_measures += len(extension["measures"])

    for date_name in ("Date", "Cohort Date"):
        item = parse_tmdl(MODEL / "definition" / "tables" / f"{date_name}.tmdl")
        inventory[date_name] = item
        check("Date" in item["columns"] and "Year Month" in item["columns"],
              f"{date_name} is missing Date or Year Month.")

    model_json = read_json(MODEL / "definition.pbism")
    check(model_json.get("version") == "4.2", "Unexpected semantic model definition version.")
    model_text = (MODEL / "definition" / "model.tmdl").read_text(encoding="utf-8")
    for name in ["Date", "Cohort Date"] + [entry[0] for entry in MARTS] + ["Funnel Segment Performance"]:
        references = (f"ref table {name}", f"ref table '{name}'")
        check(any(reference in model_text for reference in references),
              f"Model ref table missing: {name}.")

    product_measure = inventory["Product Performance"]["text"]
    ratio_start = product_measure.find("measure 'Buyer-to-Viewer User Ratio' =")
    ratio_end = product_measure.find("\n\t/// Category share of item-level revenue.", ratio_start + 1) if ratio_start >= 0 else -1
    ratio_definition = product_measure[ratio_start:ratio_end if ratio_end >= 0 else len(product_measure)]
    check(
        ratio_start >= 0
        and "HASONEVALUE ( 'Product Performance'[Product ID] )" in ratio_definition
        and "BLANK ()" in ratio_definition,
        "Buyer-to-viewer ratio must blank outside a single Product ID context.",
    )
    check(
        "formatString: 0.00" in ratio_definition and "formatString: 0.0%" not in ratio_definition,
        "Buyer-to-viewer ratio must use ratio formatting, not percentage formatting.",
    )
    check(
        "not a conversion probability" in product_measure.lower(),
        "Product scope note must disclose that the buyer-to-viewer ratio is descriptive, not a conversion probability.",
    )

    relationships = (MODEL / "definition" / "relationships.tmdl").read_text(encoding="utf-8")
    for relation in [
        "Daily KPIs to Date",
        "Funnel to Date",
        "Customer Cohorts Activity to Date",
        "Customer Cohorts Cohort to Cohort Date",
        "Funnel Segment Performance to Date",
    ]:
        check(f"relationship '{relation}'" in relationships,
              f"Required date relationship missing: {relation}.")

    all_measures = {measure for item in inventory.values() for measure in item["measures"]}

    # Check each named measure against its approved source grain and calculation.
    expected_measure_parts = {
        "Daily KPIs": {
            "Purchase Revenue": ["SUM ( 'Daily KPIs'[Gross Revenue USD] )"],
            "Transactions": ["SUM ( 'Daily KPIs'[Distinct Transactions] )"],
            "Average Daily AOV": ["AVERAGE ( 'Daily KPIs'[Average Order Value USD] )"],
            "Daily Product View Sessions": ["SUM ( 'Daily KPIs'[Product View Sessions] )"],
            "Average Daily Purchase Conversion Rate": ["AVERAGE ( 'Daily KPIs'[Purchase Conversion Rate] )"],
            "Executive Scope Note": ["full-window snapshots"],
        },
        "Funnel": {
            "Funnel Sessions": ["SUM ( Funnel[Sessions] )"],
            "Funnel Product View Sessions": ["SUM ( Funnel[Product View Sessions] )"],
            "Funnel Add to Cart Sessions": ["SUM ( Funnel[Add to Cart Sessions] )"],
            "Funnel Checkout Sessions": ["SUM ( Funnel[Checkout Sessions] )"],
            "Funnel Purchase Sessions": ["SUM ( Funnel[Purchase Sessions] )"],
            "View to Cart Reach Rate": ["DIVIDE ( [Funnel Add to Cart Sessions], [Funnel Product View Sessions] )"],
            "Cart to Checkout Reach Rate": ["DIVIDE ( [Funnel Checkout Sessions], [Funnel Add to Cart Sessions] )"],
            "Checkout to Purchase Reach Rate": ["DIVIDE ( [Funnel Purchase Sessions], [Funnel Checkout Sessions] )"],
            "Funnel Session Purchase Conversion Rate": ["DIVIDE ( [Funnel Purchase Sessions], [Funnel Sessions] )"],
            "View vs Cart Reach Gap": ["[Funnel Product View Sessions] - [Funnel Add to Cart Sessions]"],
            "Cart vs Checkout Reach Gap": ["[Funnel Add to Cart Sessions] - [Funnel Checkout Sessions]"],
            "Checkout vs Purchase Reach Gap": ["[Funnel Checkout Sessions] - [Funnel Purchase Sessions]"],
            "Funnel Scope Note": ["session reach counts and can overlap"],
        },
        "Funnel Segment Performance": {
            "Segment Session-Category Pairs": ["SUM ( 'Funnel Segment Performance'[Session-Category Pairs] )"],
            "Segment Product View Pairs": ["SUM ( 'Funnel Segment Performance'[Product View Pairs] )"],
            "Segment Add to Cart Pairs": ["SUM ( 'Funnel Segment Performance'[Add to Cart Pairs] )"],
            "Segment Checkout Pairs": ["SUM ( 'Funnel Segment Performance'[Checkout Pairs] )"],
            "Segment Purchase Pairs": ["SUM ( 'Funnel Segment Performance'[Purchase Pairs] )"],
            "Segment View to Cart Reach Rate": ["DIVIDE ( [Segment Add to Cart Pairs], [Segment Product View Pairs] )"],
            "Segment Cart to Checkout Reach Rate": ["DIVIDE ( [Segment Checkout Pairs], [Segment Add to Cart Pairs] )"],
            "Segment Checkout to Purchase Reach Rate": ["DIVIDE ( [Segment Purchase Pairs], [Segment Checkout Pairs] )"],
            "Segment Session Purchase Conversion Rate": ["DIVIDE ( [Segment Purchase Pairs], [Segment Session-Category Pairs] )"],
            "Segment Scope Note": ["session-category pairs", "first-user acquisition fields"],
        },
        "Product Performance": {
            "Product Item Revenue": ["SUM ( 'Product Performance'[Item Revenue USD] )"],
            "Product Views": ["SUM ( 'Product Performance'[Product View Item Rows] )"],
            "Product Add to Cart Activity": ["SUM ( 'Product Performance'[Add to Cart Item Rows] )"],
            "Product Purchase Item Events": ["SUM ( 'Product Performance'[Purchase Item Rows] )"],
            "Total Units Sold": ["SUM ( 'Product Performance'[Units Sold] )"],
            "Buyer-to-Viewer User Ratio": [
                "HASONEVALUE ( 'Product Performance'[Product ID] )",
                "DIVIDE ( MAX ( 'Product Performance'[Buyer Users] ), MAX ( 'Product Performance'[Product View Users] ) )",
                "BLANK ()",
            ],
            "Category Revenue Contribution": [
                "DIVIDE ( [Product Item Revenue], CALCULATE ( [Product Item Revenue], REMOVEFILTERS ( 'Product Performance'[Category] ) ) )"
            ],
            "Product Scope Note": ["No unit-price field", "not a conversion probability"],
        },
        "Customer Cohorts": {
            "New Purchasers by Activity Month": [
                "SUM ( 'Customer Cohorts'[Retained Customers] )",
                "'Customer Cohorts'[Months Since First Purchase] = 0",
            ],
            "Repeat Purchasers by Activity Month": [
                "SUM ( 'Customer Cohorts'[Retained Customers] )",
                "'Customer Cohorts'[Months Since First Purchase] > 0",
            ],
            "Cohort Retention Rate": [
                "HASONEVALUE ( 'Cohort Date'[Year Month] )",
                "HASONEVALUE ( 'Customer Cohorts'[Months Since First Purchase] )",
                "MAX ( 'Customer Cohorts'[Retention Rate] )",
                "BLANK ()",
            ],
        },
        "Customer RFM": {
            "Purchasing Customers Snapshot": ["COUNTROWS ( 'Customer RFM' )"],
            "One-time Purchasers": ["'Customer RFM'[Frequency Transactions] = 1"],
            "Repeat Purchasers": ["'Customer RFM'[Frequency Transactions] > 1"],
            "Repeat Purchase Rate": ["DIVIDE ( [Repeat Purchasers], [Purchasing Customers Snapshot] )"],
            "Average Transactions per Customer": ["AVERAGE ( 'Customer RFM'[Frequency Transactions] )"],
            "Average Recency Days": ["AVERAGE ( 'Customer RFM'[Recency Days] )"],
            "Mean Observed Monetary Value USD": ["AVERAGE ( 'Customer RFM'[Monetary Value USD] )"],
            "Customer Scope Note": ["observed sample window", "no approved RFM segment rules"],
        },
        "Device Performance": {
            "Device Sessions": ["SUM ( 'Device Performance'[Sessions] )"],
            "Device Purchase Sessions": ["SUM ( 'Device Performance'[Purchase Sessions] )"],
            "Device Transactions": ["SUM ( 'Device Performance'[Transactions] )"],
            "Device Revenue": ["SUM ( 'Device Performance'[Gross Revenue USD] )"],
            "Device Purchase Conversion Rate": ["DIVIDE ( [Device Purchase Sessions], [Device Sessions] )"],
        },
    }
    for table_name, measures in expected_measure_parts.items():
        for measure_name, required_parts in measures.items():
            body = measure_definition(inventory[table_name]["text"], measure_name)
            check(bool(body), f"{table_name}.{measure_name} is missing.")
            for required_part in required_parts:
                check(
                    required_part in body,
                    f"{table_name}.{measure_name} has an unexpected or incomplete calculation; "
                    f"missing {required_part!r}.",
                )

    for table_name, item in inventory.items():
        for referenced_table, referenced_column in re.findall(
            r"'([^']+)'\[([^\]]+)\]", item["text"]
        ):
            exists = (
                referenced_table in inventory
                and referenced_column in inventory.get(referenced_table, {}).get("columns", set())
            )
            check(exists, f"{table_name}: DAX references missing column {referenced_table}[{referenced_column}].")
        for measure_match in re.finditer(
            r"^\s*measure '([^']+)' =\s*$", item["text"], flags=re.MULTILINE
        ):
            start = measure_match.end()
            following = re.search(
                r"^\s*(?:measure|column|partition)\s",
                item["text"][start:],
                flags=re.MULTILINE,
            )
            expression = item["text"][start:start + following.start()] if following else item["text"][start:]
            expression = re.sub(r"'[^']+'\[[^\]]+\]", "", expression)
            expression = re.sub(r"\b[A-Za-z_][A-Za-z0-9_]*\[[^\]]+\]", "", expression)
            for reference in re.findall(r"\[([^\]]+)\]", expression):
                check(reference in all_measures,
                      f"{table_name}.{measure_match.group(1)} references missing measure [{reference}].")

    visuals = list((REPORT / "definition" / "pages").rglob("visual.json"))
    check(len(visuals) == 39, f"Expected 39 authored visuals after adding segment filters; found {len(visuals)}.")
    for path in visuals:
        visual_json = read_json(path)
        query_state = visual_json.get("visual", {}).get("query", {}).get("queryState", {})
        for role, role_state in query_state.items():
            for projection in role_state.get("projections", []):
                field = projection.get("field", {})
                field_type = next(iter(field), None)
                definition = field.get(field_type, {}) if field_type else {}
                entity = definition.get("Expression", {}).get("SourceRef", {}).get("Entity")
                prop = definition.get("Property")
                check(
                    not (entity == "Customer RFM" and prop == "Customer ID"),
                    f"{path.relative_to(ROOT)} exposes Customer ID in a report visual.",
                )
                check(entity in inventory and bool(prop),
                      f"{path.relative_to(ROOT)} [{role}]: unresolved table/property binding.")
                if entity in inventory and prop:
                    available = (
                        inventory[entity]["measures"] if field_type == "Measure"
                        else inventory[entity]["columns"] if field_type == "Column"
                        else []
                    )
                    check(prop in available,
                          f"{path.relative_to(ROOT)} [{role}]: missing {field_type} {entity}[{prop}].")

    def first_data_measure(path: Path) -> tuple[str | None, str | None]:
        visual_json = read_json(path)
        projections = (
            visual_json.get("visual", {}).get("query", {}).get("queryState", {})
            .get("Data", {}).get("projections", [])
        )
        if not projections:
            return None, None
        measure = projections[0].get("field", {}).get("Measure", {})
        source = measure.get("Expression", {}).get("SourceRef", {}).get("Entity")
        return source, measure.get("Property")

    executive_page = REPORT / "definition" / "pages" / "00000000000000000001" / "visuals"
    check(
        first_data_measure(executive_page / "00000000000000000004" / "visual.json")
        == ("Funnel", "Funnel Sessions"),
        "Executive Identified Sessions card must use Funnel session counts.",
    )
    check(
        first_data_measure(executive_page / "00000000000000000005" / "visual.json")
        == ("Funnel", "Funnel Session Purchase Conversion Rate"),
        "Executive Session Purchase Conversion card must use the count-ratio measure.",
    )
    aov_card = read_json(executive_page / "00000000000000000003" / "visual.json")
    aov_title = (
        aov_card.get("visualContainerObjects", {}).get("title", [{}])[0]
        .get("properties", {}).get("text", {}).get("expr", {}).get("Literal", {}).get("Value", "")
    )
    check("Mean Daily AOV" in aov_title, "Executive AOV card must disclose that it is a mean of daily AOVs.")

    product_page = REPORT / "definition" / "pages" / "00000000000000000002" / "visuals"
    product_detail = read_json(product_page / "00000000000000000010" / "visual.json")
    product_columns = [
        projection.get("field", {}).get("Column", {}).get("Property")
        for projection in product_detail.get("visual", {}).get("query", {})
        .get("queryState", {}).get("Values", {}).get("projections", [])
    ]
    check("Product ID" in product_columns, "Product detail table must expose the product_id key.")
    for visual_id in ("0000000000000000000e", "0000000000000000000f"):
        grouped_visual = read_json(product_page / visual_id / "visual.json")
        tooltip_props = [
            projection.get("field", {}).get("Measure", {}).get("Property")
            for projection in grouped_visual.get("visual", {}).get("query", {})
            .get("queryState", {}).get("Tooltips", {}).get("projections", [])
        ]
        check(
            "Buyer-to-Viewer User Ratio" not in tooltip_props,
            f"Grouped product/category visual {visual_id} must not show a multi-product distinct-user ratio.",
        )

    def report_visual_title(page_id: str, visual_id: str) -> str:
        visual_path = (
            REPORT / "definition" / "pages" / page_id / "visuals"
            / visual_id / "visual.json"
        )
        visual_json = read_json(visual_path)
        value = (
            visual_json.get("visualContainerObjects", {})
            .get("title", [{}])[0]
            .get("properties", {})
            .get("text", {})
            .get("expr", {})
            .get("Literal", {})
            .get("Value", "")
        )
        return str(value).strip("'")

    executive_page_id = "00000000000000000001"
    product_page_id = "00000000000000000002"
    customer_page_id = "00000000000000000003"
    funnel_page_id = "00000000000000000004"
    disclosure_titles = [
        (executive_page_id, "00000000000000000006", "Purchasing Customers (snapshot)"),
        (executive_page_id, "0000000000000000000a", "Full-window category contribution"),
        (executive_page_id, "0000000000000000000b", "full observed window (not date-filtered)"),
        (product_page_id, "0000000000000000000e", "Full-window product views"),
        (product_page_id, "0000000000000000000f", "Full-window item revenue"),
        (customer_page_id, "00000000000000000012", "observed-window snapshot"),
        (customer_page_id, "00000000000000000013", "observed-window"),
        (customer_page_id, "00000000000000000018", "Monthly purchasing retention"),
        (customer_page_id, "00000000000000000019", "no segments defined"),
        (funnel_page_id, "00000000000000000021", "stage order not established"),
        (funnel_page_id, "00000000000000000023", "not sequential drop-offs"),
    ]
    for page_id, visual_id, required_title in disclosure_titles:
        title = report_visual_title(page_id, visual_id)
        check(
            required_title.lower() in title.lower(),
            f"Report visual {page_id}/{visual_id} must disclose {required_title!r} in its title.",
        )

    expressions = (MODEL / "definition" / "expressions.tmdl").read_text(encoding="utf-8")
    table_sources = "\n".join(item["text"] for item in inventory.values())
    check("GoogleBigQuery.Database" in table_sources,
          "Curated mart Power Query sources do not use the BigQuery connector.")
    check("events_*" not in table_sources and "bigquery-public-data" not in table_sources,
          "A semantic table appears to connect directly to the raw GA4 event source.")
    check("commerceiq_marts" in expressions,
          "BigQuery dataset parameter is not set to commerceiq_marts.")

    # Each semantic mart must load its own named curated table through the
    # parameterized BigQuery connector. A connector-presence check alone can
    # miss a copy/paste error where two model tables read the same source.
    for model_name, source_name in MARTS:
        source_text = inventory[model_name]["text"]
        check(f"partition '{model_name}' = m" in source_text,
              f"{model_name} is missing its Power Query partition.")
        check("mode: import" in source_text,
              f"{model_name} must use Import mode.")
        check(f'[Name = "{source_name}", Kind = "Table"]' in source_text,
              f"{model_name} must read its contracted source table {source_name}.")
        check("GoogleBigQuery.Database([BillingProject = pBillingProjectId])" in source_text,
              f"{model_name} must use the configured BigQuery billing-project parameter.")
        check("Project = Source{[Name = pDataProjectId]}[Data]" in source_text
              and "Dataset = Project{[Name = pMartsDataset]}[Data]" in source_text,
              f"{model_name} must use the configured data-project and dataset parameters.")

    segment_text = inventory["Funnel Segment Performance"]["text"]
    check("partition 'Funnel Segment Performance' = m" in segment_text
          and "mode: import" in segment_text,
          "Funnel Segment Performance must use an Import-mode partition.")
    check('[Name = "mart_funnel_segment_performance", Kind = "Table"]' in segment_text,
          "Funnel Segment Performance must load mart_funnel_segment_performance.")
    check("GoogleBigQuery.Database([BillingProject = pBillingProjectId])" in segment_text
          and "Project = Source{[Name = pDataProjectId]}[Data]" in segment_text
          and "Dataset = Project{[Name = pMartsDataset]}[Data]" in segment_text,
          "Funnel Segment Performance must use the configured BigQuery parameters.")

    # The two role-playing calendars are generated from the same daily mart
    # and must contain every day between the observed minimum and maximum.
    for date_name in ("Date", "Cohort Date"):
        date_text = inventory[date_name]["text"]
        check(f"partition '{date_name}' = m" in date_text and "mode: import" in date_text,
              f"{date_name} must have an Import-mode Power Query partition.")
        check('[Name = "mart_daily_kpis", Kind = "Table"]' in date_text,
              f"{date_name} must derive its range from mart_daily_kpis.")
        check("List.Dates(" in date_text and "Duration.Days(" in date_text
              and " + 1," in date_text,
              f"{date_name} must generate an inclusive contiguous daily calendar.")

    # Parameter definitions must remain required Power Query parameters;
    # values are intentionally placeholders and never contain credentials.
    for parameter in ("pBillingProjectId", "pDataProjectId", "pMartsDataset"):
        definition = re.search(
            rf"expression {parameter} =(.+?)(?=\nexpression |\Z)",
            expressions,
            flags=re.DOTALL,
        )
        check(
            definition is not None
            and "IsParameterQuery = true" in definition.group(1)
            and "IsParameterQueryRequired = true" in definition.group(1),
            f"{parameter} must remain a required Power Query parameter.",
        )

    expected_parameter_values = {
        "pBillingProjectId": "commerceiq-ecommerce-analytics",
        "pDataProjectId": "commerceiq-ecommerce-analytics",
        "pMartsDataset": "commerceiq_marts",
    }
    for parameter, expected_value in expected_parameter_values.items():
        definition = re.search(
            rf'expression {parameter} =\s*"([^"]+)"',
            expressions,
        )
        check(
            definition is not None and definition.group(1) == expected_value,
            f"{parameter} must be set to {expected_value}.",
        )

    # Validate the relationship endpoints, not just their display names.
    relationship_specs = [
        ("Daily KPIs to Date", "'Daily KPIs'.'Event Date'", "Date.Date"),
        ("Funnel to Date", "Funnel.'Event Date'", "Date.Date"),
        ("Customer Cohorts Activity to Date", "'Customer Cohorts'.'Activity Month'", "Date.Date"),
        ("Customer Cohorts Cohort to Cohort Date", "'Customer Cohorts'.'Cohort Month'", "'Cohort Date'.Date"),
        ("Funnel Segment Performance to Date", "'Funnel Segment Performance'.'Event Date'", "Date.Date"),
    ]
    for relation_name, from_column, to_column in relationship_specs:
        pattern = (
            rf"relationship '{re.escape(relation_name)}'\s+"
            rf"fromColumn: {re.escape(from_column)}\s+"
            rf"toColumn: {re.escape(to_column)}"
        )
        check(bool(re.search(pattern, relationships)),
              f"Relationship {relation_name} has missing or incorrect endpoints.")
    check("crossFilteringBehavior: bothDirections" not in relationships,
          "Date relationships must not enable bidirectional cross-filtering.")

    customer_rfm_text = inventory["Customer RFM"]["text"]
    check(
        bool(re.search(r"column 'Customer ID'\s+dataType: string\s+isHidden", customer_rfm_text)),
        "Customer ID must remain hidden in the semantic model.",
    )

    product_text = inventory["Product Performance"]["text"]
    check(
        bool(re.search(r"column 'Product ID'\s+dataType: string\s+isKey", product_text)),
        "Product ID must remain the unique product-grain key.",
    )

    # Keep the reconciliation references tied to the actual six mart names
    # and the same selected-period session numerator/denominator.
    sql_reconciliation = (ROOT / "powerbi" / "validation" / "reconciliation.sql").read_text(encoding="utf-8")
    dax_reconciliation = (ROOT / "powerbi" / "validation" / "reconciliation.dax").read_text(encoding="utf-8")
    for _, source_name in MARTS:
        check(source_name in sql_reconciliation,
              f"SQL reconciliation is missing source mart {source_name}.")
    check("SUM(sessions)" in sql_reconciliation
          and "SUM(purchase_sessions)" in sql_reconciliation,
          "SQL reconciliation must calculate session conversion from aggregated session counts.")
    check("[Funnel Sessions]" in dax_reconciliation
          and "[Funnel Purchase Sessions]" in dax_reconciliation
          and "[Funnel Session Purchase Conversion Rate]" in dax_reconciliation,
          "DAX reconciliation must include the matching Funnel session-count conversion measure.")
    check("DATESBETWEEN('Date'[Date], DATE(2020, 11, 1), DATE(2021, 1, 31))" in dax_reconciliation,
          "DAX reconciliation must include the frozen SQL comparison date window.")
    check(dax_reconciliation.count("DATESBETWEEN('Date'[Date], DATE(2020, 11, 1), DATE(2021, 1, 31))") >= 6,
          "Each dated DAX comparison must use the same inclusive 2020-11-01 to 2021-01-31 window.")
    check("DECLARE start_date DATE DEFAULT DATE '2020-11-01';" in sql_reconciliation
          and "DECLARE end_date DATE DEFAULT DATE '2021-01-31';" in sql_reconciliation,
          "SQL reconciliation must use the same inclusive comparison date window.")
    check("mart_funnel_segment_performance" in sql_reconciliation and "product_category" in sql_reconciliation
          and "first_user_source" in sql_reconciliation and "first_user_medium" in sql_reconciliation,
          "SQL reconciliation must include category, device and first-user acquisition funnel grain.")
    check("'Funnel Segment Performance'[Product Category]" in dax_reconciliation
          and "'Funnel Segment Performance'[Device Category]" in dax_reconciliation
          and "'Funnel Segment Performance'[First User Source]" in dax_reconciliation
          and "'Funnel Segment Performance'[First User Medium]" in dax_reconciliation,
          "DAX reconciliation must include the matching segmented funnel dimensions.")
    check("[Segment Session-Category Pairs]" in dax_reconciliation
          and "[Segment Session Purchase Conversion Rate]" in dax_reconciliation,
          "DAX reconciliation must compare session-category pairs and their conversion ratio.")
    check("GROUP BY event_date" in sql_reconciliation,
          "SQL daily KPI and Funnel comparisons must retain event_date grain.")
    check("'Date'[Year Month]" in dax_reconciliation
          and "'Cohort Date'[Year Month]" in dax_reconciliation
          and "'Customer Cohorts'[Months Since First Purchase]" in dax_reconciliation,
          "Cohort DAX reconciliation must group cohort month, activity month and month offset.")
    check("WHERE activity_month BETWEEN DATE_TRUNC(start_date, MONTH) AND DATE_TRUNC(end_date, MONTH)" in sql_reconciliation,
          "Cohort SQL reconciliation must filter the same activity-month window as DAX.")
    for field in ("Funnel[Device Category]", "Funnel[Operating System]", "Funnel[Browser]"):
        check(field in dax_reconciliation,
              f"Funnel DAX reconciliation is missing dimension {field}.")
    check("SAFE_DIVIDE(buyer_users, product_view_users)" in sql_reconciliation
          and "MAX('Product Performance'[Buyer Users])" in dax_reconciliation
          and "MAX('Product Performance'[Product View Users])" in dax_reconciliation,
          "Product reconciliation must compare distinct-user counts/ratio at single Product ID grain.")
    for field in (
        "'Device Performance'[Device Category]",
        "'Device Performance'[Operating System]",
        "'Device Performance'[Browser]",
    ):
        check(field in dax_reconciliation,
              f"Device DAX reconciliation is missing snapshot key {field}.")
    for label in (
        "One-time Purchasers",
        "Average Transactions per Customer",
        "Average Recency Days",
        "Mean Observed Monetary Value USD",
    ):
        check(label in dax_reconciliation,
              f"Customer RFM DAX reconciliation is missing {label}.")

    if errors:
        print(f"FAIL: {len(errors)} issue(s) across {checks} checks.")
        for error in errors:
            print(f"- {error}")
        return 1
    print(
        f"PASS: {checks} source-level checks; 6 v1.0 mart schemas, 1 v1.1 funnel-segment mart, "
        f"2 date dimensions, 5 relationships, {total_measures} explicit measures, 4 pages and {len(visuals)} visuals."
    )
    print("Static validation only: Desktop load, BigQuery refresh, DAX execution, "
          "numeric reconciliation and rendered screenshot review remain separate gates.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
