"""Power BI Project (.pbip) generator redesigned with dashboard-design-mastery.

Applies: 60-30-10 color theory, Okabe-Ito colorblind-safe palette, 12-col / 8px grid,
BANs with context subtitles, Action Titles, and Microsoft PBIR schema validation.

Author: Bùi Nhất Phong (bnphongdata)
"""

from __future__ import annotations

import json
from pathlib import Path

import duckdb

from hr_analytics.config import BI_DIR, DUCKDB_PATH

PBIP_DIR = BI_DIR / "powerbi_project"
DATA_CSV_DIR = PBIP_DIR / "data"
SEMANTIC_MODEL_DIR = PBIP_DIR / "HR_Workforce_Analytics.SemanticModel"
REPORT_DIR = PBIP_DIR / "HR_Workforce_Analytics.Report"

GOLD_TABLES = [
    "dim_date",
    "dim_department",
    "dim_position",
    "dim_manager",
    "dim_recruitment_source",
    "dim_employee",
    "fact_employee_snapshot",
]


def export_gold_csvs() -> dict[str, list[tuple[str, str]]]:
    """Export all 7 Gold tables from DuckDB to CSV for portable Power BI Desktop refresh."""
    DATA_CSV_DIR.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DUCKDB_PATH), read_only=True)
    schemas: dict[str, list[tuple[str, str]]] = {}
    for tbl in GOLD_TABLES:
        out_csv = (DATA_CSV_DIR / f"{tbl}.csv").as_posix()
        con.execute(f"COPY {tbl} TO '{out_csv}' (HEADER, DELIMITER ',');")
        cols = [(r[0], r[1]) for r in con.execute(f"DESCRIBE {tbl}").fetchall()]
        schemas[tbl] = cols
    con.close()
    return schemas


def _col_field(entity: str, prop: str) -> dict:
    return {
        "Column": {
            "Expression": {"SourceRef": {"Entity": entity}},
            "Property": prop,
        }
    }


def _msr_field(entity: str, prop: str) -> dict:
    return {
        "Measure": {
            "Expression": {"SourceRef": {"Entity": entity}},
            "Property": prop,
        }
    }


def _lit(val: str) -> dict:
    return {"expr": {"Literal": {"Value": val}}}


def _card_chrome(title: str, subtitle: str | None = None, accent_border: str = "#E2E8F0") -> dict:
    """Enforce 30% container structure: crisp white card, hairline border, action title."""
    objs: dict = {
        "title": [
            {
                "properties": {
                    "show": _lit("true"),
                    "text": _lit(f"'{title}'"),
                    "fontColor": {"solid": {"color": _lit("'#0F172A'")}},
                    "fontSize": _lit("10.5D"),
                    "bold": _lit("true"),
                }
            }
        ],
        "background": [
            {
                "properties": {
                    "show": _lit("true"),
                    "color": {"solid": {"color": _lit("'#FFFFFF'")}},
                }
            }
        ],
        "border": [
            {
                "properties": {
                    "show": _lit("true"),
                    "color": {"solid": {"color": _lit(f"'{accent_border}'")}},
                    "radius": _lit("8D"),
                }
            }
        ],
    }
    if subtitle:
        objs["subTitle"] = [
            {
                "properties": {
                    "show": _lit("true"),
                    "text": _lit(f"'{subtitle}'"),
                    "fontColor": {"solid": {"color": _lit("'#475569'")}},
                    "fontSize": _lit("8.5D"),
                }
            }
        ]
    return objs


def _make_ban_card(
    name: str,
    x: float,
    y: float,
    w: float,
    h: float,
    z: int,
    entity: str,
    measure: str,
    title: str,
    context_subtitle: str,
    value_color: str = "#0F172A",
    accent_border: str = "#E2E8F0",
) -> dict:
    """BAN (Big Attention-Getting Number) card always paired with context subtitle."""
    return {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.0.0/schema.json",
        "name": name,
        "position": {"x": x, "y": y, "z": z, "width": w, "height": h, "tabOrder": z},
        "visual": {
            "visualType": "card",
            "query": {
                "queryState": {
                    "Values": {
                        "projections": [
                            {
                                "field": _msr_field(entity, measure),
                                "queryRef": f"{entity}.{measure}",
                                "nativeQueryRef": measure,
                            }
                        ]
                    }
                }
            },
            "objects": {
                "labels": [
                    {
                        "properties": {
                            "color": {"solid": {"color": _lit(f"'{value_color}'")}},
                            "fontSize": _lit("24D"),
                            "bold": _lit("true"),
                        }
                    }
                ],
                "categoryLabels": [{"properties": {"show": _lit("false")}}],
            },
            "visualContainerObjects": _card_chrome(title, context_subtitle, accent_border),
        },
    }


def _make_slicer(
    name: str,
    x: float,
    y: float,
    w: float,
    h: float,
    z: int,
    entity: str,
    column: str,
    title: str,
) -> dict:
    return {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.0.0/schema.json",
        "name": name,
        "position": {"x": x, "y": y, "z": z, "width": w, "height": h, "tabOrder": z},
        "visual": {
            "visualType": "slicer",
            "query": {
                "queryState": {
                    "Values": {
                        "projections": [
                            {
                                "field": _col_field(entity, column),
                                "queryRef": f"{entity}.{column}",
                                "nativeQueryRef": column,
                                "active": True,
                            }
                        ]
                    }
                }
            },
            "objects": {
                "data": [{"properties": {"mode": _lit("'Dropdown'")}}],
                "header": [{"properties": {"show": _lit("false")}}],
            },
            "visualContainerObjects": _card_chrome(title),
        },
    }


def _make_cartesian(
    name: str,
    visual_type: str,
    x: float,
    y: float,
    w: float,
    h: float,
    z: int,
    cat_entity: str,
    cat_col: str,
    y_measures: list[tuple[str, str]],
    title: str,
    subtitle: str,
    series: tuple[str, str] | None = None,
    sort_desc_by_first_y: bool = True,
    bar_color: str | None = None,
) -> dict:
    query_state: dict = {
        "Category": {
            "projections": [
                {
                    "field": _col_field(cat_entity, cat_col),
                    "queryRef": f"{cat_entity}.{cat_col}",
                    "nativeQueryRef": cat_col,
                    "active": True,
                }
            ]
        },
        "Y": {
            "projections": [
                {
                    "field": _msr_field(ent, msr),
                    "queryRef": f"{ent}.{msr}",
                    "nativeQueryRef": msr,
                }
                for ent, msr in y_measures
            ]
        },
    }
    if series is not None:
        s_ent, s_col = series
        query_state["Series"] = {
            "projections": [
                {
                    "field": _col_field(s_ent, s_col),
                    "queryRef": f"{s_ent}.{s_col}",
                    "nativeQueryRef": s_col,
                    "active": True,
                }
            ]
        }

    sort_field = (
        _msr_field(y_measures[0][0], y_measures[0][1])
        if sort_desc_by_first_y
        else _col_field(cat_entity, cat_col)
    )
    sort_dir = "Descending" if sort_desc_by_first_y else "Ascending"

    objects: dict = {
        "labels": [{"properties": {"show": _lit("true")}}],
        "categoryAxis": [
            {"properties": {"showAxisTitle": _lit("false")}}
        ],
        "valueAxis": [
            {"properties": {"showAxisTitle": _lit("false"), "gridlineStyle": _lit("'dashed'")}}
        ],
    }
    if bar_color is not None and len(y_measures) == 1 and series is None:
        objects["dataPoint"] = [
            {"properties": {"fill": {"solid": {"color": _lit(f"'{bar_color}'")}}}}
        ]

    return {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.0.0/schema.json",
        "name": name,
        "position": {"x": x, "y": y, "z": z, "width": w, "height": h, "tabOrder": z},
        "visual": {
            "visualType": visual_type,
            "query": {
                "queryState": query_state,
                "sortDefinition": {
                    "sort": [{"field": sort_field, "direction": sort_dir}]
                },
            },
            "objects": objects,
            "visualContainerObjects": _card_chrome(title, subtitle),
        },
    }


def _make_table(
    name: str,
    x: float,
    y: float,
    w: float,
    h: float,
    z: int,
    fields: list[tuple[str, str, bool]],
    title: str,
    subtitle: str,
) -> dict:
    projections = []
    for ent, prop, is_measure in fields:
        projections.append(
            {
                "field": _msr_field(ent, prop) if is_measure else _col_field(ent, prop),
                "queryRef": f"{ent}.{prop}",
                "nativeQueryRef": prop,
            }
        )
    return {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.0.0/schema.json",
        "name": name,
        "position": {"x": x, "y": y, "z": z, "width": w, "height": h, "tabOrder": z},
        "visual": {
            "visualType": "tableEx",
            "query": {
                "queryState": {"Values": {"projections": projections}},
            },
            "visualContainerObjects": _card_chrome(title, subtitle),
        },
    }


def _make_textbox(
    name: str,
    x: float,
    y: float,
    w: float,
    h: float,
    z: int,
    heading: str,
    subtitle: str,
) -> dict:
    return {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.0.0/schema.json",
        "name": name,
        "position": {"x": x, "y": y, "z": z, "width": w, "height": h, "tabOrder": z},
        "visual": {
            "visualType": "textbox",
            "objects": {
                "general": [
                    {
                        "properties": {
                            "paragraphs": [
                                {
                                    "textRuns": [
                                        {
                                            "value": heading,
                                            "textStyle": {
                                                "fontWeight": "bold",
                                                "fontSize": "15pt",
                                                "color": "#FFFFFF",
                                            },
                                        }
                                    ]
                                },
                                {
                                    "textRuns": [
                                        {
                                            "value": subtitle,
                                            "textStyle": {
                                                "fontSize": "9pt",
                                                "color": "#CBD5E1",
                                            },
                                        }
                                    ]
                                },
                            ]
                        }
                    }
                ]
            },
            "visualContainerObjects": {
                "background": [
                    {
                        "properties": {
                            "show": _lit("true"),
                            "color": {"solid": {"color": _lit("'#1B365D'")}},
                        }
                    }
                ],
                "border": [
                    {
                        "properties": {
                            "show": _lit("true"),
                            "color": {"solid": {"color": _lit("'#1B365D'")}},
                            "radius": _lit("8D"),
                        }
                    }
                ],
            },
        },
    }


def _write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def build_pbir_report() -> list[Path]:
    """Generate PBIP entry file, 60-30-10 Executive Theme, and 3 redesigned PBIR pages."""
    PBIP_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    created_files: list[Path] = []

    # 1. Root .pbip file
    pbip_path = PBIP_DIR / "HR_Workforce_Analytics.pbip"
    _write_json(
        pbip_path,
        {
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json",
            "version": "1.0",
            "artifacts": [{"report": {"path": "HR_Workforce_Analytics.Report"}}],
            "settings": {"enableAutoRecovery": True},
        },
    )
    created_files.append(pbip_path)

    # 2. definition.pbir linking to SemanticModel
    pbir_path = REPORT_DIR / "definition.pbir"
    _write_json(
        pbir_path,
        {
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json",
            "version": "4.0",
            "datasetReference": {"byPath": {"path": "../HR_Workforce_Analytics.SemanticModel"}},
        },
    )
    created_files.append(pbir_path)

    # 3. version.json
    ver_path = REPORT_DIR / "definition" / "version.json"
    _write_json(
        ver_path,
        {
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/versionMetadata/1.0.0/schema.json",
            "version": "2.0.0",
        },
    )
    created_files.append(ver_path)

    # 4. 60-30-10 Okabe-Ito Executive Theme JSON
    theme_path = REPORT_DIR / "StaticResources" / "RegisteredResources" / "ExecutiveTheme.json"
    _write_json(
        theme_path,
        {
            "name": "ExecutiveDashboardMastery",
            "dataColors": [
                "#1B365D",
                "#D55E00",
                "#0072B2",
                "#009E73",
                "#E69F00",
                "#64748B",
                "#56B4E9",
                "#CC79A7",
            ],
            "background": "#F1F5F9",
            "foreground": "#0F172A",
            "tableAccent": "#1B365D",
            "good": "#009E73",
            "neutral": "#E69F00",
            "bad": "#D55E00",
            "visualStyles": {
                "*": {
                    "*": {
                        "background": [{"color": {"solid": {"color": "#FFFFFF"}}, "transparency": 0}],
                        "border": [{"show": True, "color": {"solid": {"color": "#E2E8F0"}}, "radius": 8}],
                    }
                }
            },
        },
    )
    created_files.append(theme_path)

    # 5. report.json
    rep_path = REPORT_DIR / "definition" / "report.json"
    _write_json(
        rep_path,
        {
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/report/2.0.0/schema.json",
            "themeCollection": {
                "baseTheme": {
                    "name": "CY24SU10",
                    "reportVersionAtImport": "5.59",
                    "type": "SharedResources",
                },
                "customTheme": {
                    "name": "ExecutiveDashboardMastery",
                    "reportVersionAtImport": "5.59",
                    "type": "RegisteredResources",
                },
            },
            "resourcePackages": [
                {
                    "name": "RegisteredResources",
                    "type": "RegisteredResources",
                    "items": [
                        {
                            "name": "ExecutiveDashboardMastery",
                            "path": "ExecutiveTheme.json",
                            "type": "CustomTheme",
                        }
                    ],
                }
            ],
            "settings": {"useStylableVisualContainerHeader": True},
        },
    )
    created_files.append(rep_path)

    # 6. Build 3 Redesigned 8px-Aligned Dashboard Pages (1280x720)
    # Grid rhythm: margin=16, gutter=16 -> header y=16 h=64; BANs y=96 h=104; Zone2 y=216 h=232; Zone3 y=464 h=240
    f_tbl = "fact_employee_snapshot"
    pages_spec = [
        (
            "execOverview",
            "Executive Overview",
            [
                _make_textbox(
                    "hdr01",
                    16,
                    16,
                    696,
                    64,
                    100,
                    "Workforce Attrition Concentrates in Production & Specific Channels",
                    "BLUF: 33.4% overall attrition (104/311) = $6.83M payroll exposure | Snapshot 2019-02-28 | Bùi Nhất Phong",
                ),
                _make_slicer("slcDept1", 728, 16, 172, 64, 200, "dim_department", "department_name", "Department"),
                _make_slicer("slcSrc1", 912, 16, 176, 64, 300, "dim_recruitment_source", "recruitment_source", "Hiring Channel"),
                _make_slicer("slcStat1", 1100, 16, 164, 64, 400, "dim_employee", "employment_status", "Status"),
                # 5 BAN KPI Cards with Context Subtitles (y=96, h=104)
                _make_ban_card(
                    "kpiTotalHC", 16, 96, 236, 104, 500, f_tbl, "Total Historical Headcount",
                    "Total Workforce (n)", "207 Active · 104 Terminated", "#1B365D",
                ),
                _make_ban_card(
                    "kpiAttrRate", 268, 96, 236, 104, 600, f_tbl, "Overall Attrition Rate %",
                    "Overall Attrition Rate", "Wilson 95% CI [28.4%–38.9%]", "#D55E00", "#FDBA74",
                ),
                _make_ban_card(
                    "kpiAttrDelta", 520, 96, 236, 104, 700, f_tbl, "Attrition vs 25% Benchmark (pp)",
                    "vs. 25% Target Benchmark", "▲ Above target (88 Vol / 16 Cause)", "#D55E00", "#FDBA74",
                ),
                _make_ban_card(
                    "kpiActivePay", 772, 96, 240, 104, 800, f_tbl, "Active Annual Payroll (USD)",
                    "Active Annual Payroll", "68.2% of $21.47M total payroll", "#1B365D",
                ),
                _make_ban_card(
                    "kpiMedSal", 1028, 96, 236, 104, 900, f_tbl, "Median Base Salary (USD)",
                    "Median Base Salary", "IQR $16.5k · Skew 3.31 (Right-tail)", "#0072B2",
                ),
                # Zone 2: Meso Analytical Charts (6+6 cols, y=216, h=232)
                _make_cartesian(
                    "chtDeptAttr",
                    "clusteredBarChart",
                    16,
                    216,
                    616,
                    232,
                    1000,
                    "dim_department",
                    "department_name",
                    [(f_tbl, "Overall Attrition Rate %")],
                    "Production Accounts for 79.8% of All Exits (39.7% Rate)",
                    "Chi² p = 0.024 | Caution: Software Eng (n=11), Admin (n=9), Exec (n=1) are n < 30",
                    bar_color="#D55E00",
                ),
                _make_cartesian(
                    "chtSrcAttr",
                    "clusteredBarChart",
                    648,
                    216,
                    616,
                    232,
                    1100,
                    "dim_recruitment_source",
                    "recruitment_source",
                    [(f_tbl, "Overall Attrition Rate %")],
                    "Google Search (61.2%) & Diversity Fair (55.2%) Triple Referral Risk",
                    "Chi² p < 0.001, Cramér's V = 0.33 | Diversity Fair 5-yr KM survival: 52.5% vs 74.7%",
                    bar_color="#1B365D",
                ),
                # Zone 3: Micro Breakdown & Length Comparison (8+4 cols, y=464, h=240)
                _make_cartesian(
                    "chtHireTrend",
                    "clusteredColumnChart",
                    16,
                    464,
                    752,
                    240,
                    1200,
                    "dim_date",
                    "year",
                    [(f_tbl, "Active Headcount"), (f_tbl, "Terminated Headcount")],
                    "Early Cohorts (2006–2012) Hold 55.3% Attrition vs. 13.0% Recent",
                    "Active hire_date_sk relationship | Recent cohort reflects shorter tenure window (right-censoring)",
                    sort_desc_by_first_y=False,
                ),
                _make_cartesian(
                    "chtStatusMix",
                    "clusteredBarChart",
                    784,
                    464,
                    480,
                    240,
                    1300,
                    "dim_employee",
                    "employment_status",
                    [(f_tbl, "Total Historical Headcount")],
                    "84.6% of Terminations Are Voluntary (88 of 104)",
                    "Sorted bar length outperforms donut angles for fast comparison",
                    bar_color="#64748B",
                ),
            ],
        ),
        (
            "compPayEquity",
            "Compensation & Pay Equity",
            [
                _make_textbox(
                    "hdr02",
                    16,
                    16,
                    696,
                    64,
                    100,
                    "Role Family Drives Pay Variance — Zero Adjusted Gender/Race Gap",
                    "Mincer log(Salary) HC3 OLS (Adj. R² = 0.535, Max VIF = 1.12): Female +0.04% (p = 0.99), Race +3.6% (p = 0.13)",
                ),
                _make_slicer("slcRole2", 728, 16, 184, 64, 200, "dim_position", "role_family", "Role Family"),
                _make_slicer("slcSex2", 924, 16, 152, 64, 300, "dim_employee", "sex", "Sex"),
                _make_slicer("slcDept2", 1088, 16, 176, 64, 400, "dim_department", "department_name", "Department"),
                # 4 BAN Cards (4 x 300px, y=96, h=104)
                _make_ban_card(
                    "kpiHistPay", 16, 96, 300, 104, 500, f_tbl, "Historical Total Payroll (USD)",
                    "Historical Payroll Base", "Gini = 0.159 · Top 20% earn 30.9%", "#1B365D",
                ),
                _make_ban_card(
                    "kpiMedSal2", 332, 96, 300, 104, 600, f_tbl, "Median Base Salary (USD)",
                    "Median Base Salary", "Mean $69,021 skewed by Exec tail", "#0072B2",
                ),
                _make_ban_card(
                    "kpiTermPay", 648, 96, 300, 104, 700, f_tbl, "Terminated Salary Exposure (USD)",
                    "Departed Annual Payroll", "31.8% of total historical payroll", "#D55E00", "#FDBA74",
                ),
                _make_ban_card(
                    "kpiReplCost", 964, 96, 300, 104, 800, f_tbl, "Replacement Cost Mid (100% Salary USD)",
                    "Est. Replacement Cost (100%)", "Sensitivity range: $3.42M–$10.25M", "#E69F00", "#FDE68A",
                ),
                # Zone 2 (6+6 cols)
                _make_cartesian(
                    "chtRoleMedSal",
                    "clusteredBarChart",
                    16,
                    216,
                    616,
                    232,
                    900,
                    "dim_position",
                    "role_family",
                    [(f_tbl, "Median Base Salary (USD)")],
                    "Software Eng (+61.8%) & IT/Data (+58.0%) Lead Production Pay",
                    "Median salary avoids executive outlier distortion (21 MAD outliers)",
                    bar_color="#1B365D",
                ),
                _make_cartesian(
                    "chtDeptSexSal",
                    "clusteredColumnChart",
                    648,
                    216,
                    616,
                    232,
                    1000,
                    "dim_department",
                    "department_name",
                    [(f_tbl, "Median Base Salary (USD)")],
                    "Raw Gender Gap (-$1,287, p = 0.20) Vanishes Within Role Tiers",
                    "Okabe-Ito Blue vs Navy | Female n=176 vs Male n=135",
                    series=("dim_employee", "sex"),
                ),
                # Zone 3 (6+6 cols)
                _make_cartesian(
                    "chtExitPay",
                    "clusteredBarChart",
                    16,
                    464,
                    616,
                    240,
                    1100,
                    "dim_employee",
                    "term_reason",
                    [(f_tbl, "Terminated Salary Exposure (USD)")],
                    "33 Controllable Voluntary Exits Drive $2.09M Payroll Loss",
                    "'unhappy' (14) + 'more money' (11) + 'hours' (8) = 37.5% of voluntary exits",
                    bar_color="#D55E00",
                ),
                _make_table(
                    "tblPayEquity",
                    648,
                    464,
                    616,
                    240,
                    1200,
                    [
                        ("dim_position", "role_family", False),
                        ("dim_employee", "sex", False),
                        (f_tbl, "Total Historical Headcount", True),
                        (f_tbl, "Median Base Salary (USD)", True),
                        (f_tbl, "Active Annual Payroll (USD)", True),
                    ],
                    "Role-Family & Sex Compensation Audit Table",
                    "Granular pay parity check across active and historical cohorts",
                ),
            ],
        ),
        (
            "mgrAttendanceRisk",
            "Manager & Attendance Risk",
            [
                _make_textbox(
                    "hdr03",
                    16,
                    16,
                    696,
                    64,
                    100,
                    "3 Production Managers Exceed 95% Funnel; Engagement Masks Voluntary Exits",
                    "Guardrail: Every manager team is n < 30 — pair rates with Small Sample Warning & Wilson CI",
                ),
                _make_slicer("slcDept3", 728, 16, 176, 64, 200, "dim_department", "department_name", "Department"),
                _make_slicer("slcSpan3", 916, 16, 172, 64, 300, "dim_manager", "span_tier", "Manager Span"),
                _make_slicer("slcPerf3", 1100, 16, 164, 64, 400, "dim_employee", "performance_score", "Perf Score"),
                # 4 BAN Cards
                _make_ban_card(
                    "kpiMedEng", 16, 96, 300, 104, 500, f_tbl, "Median Engagement Score",
                    "Median Engagement (1–5)", "Voluntary exits Med 4.27 vs Cause 3.79", "#1B365D",
                ),
                _make_ban_card(
                    "kpiMedSat", 332, 96, 300, 104, 600, f_tbl, "Median Satisfaction Score",
                    "Median Satisfaction (1–5)", "Active & Exit medians tie at 4.00 (q=0.89)", "#0072B2",
                ),
                _make_ban_card(
                    "kpiMedAbs", 648, 96, 300, 104, 700, f_tbl, "Median Absences",
                    "Median Cumulative Absences", "IQR 10 days (Terminated Med 11 vs Active 10)", "#E69F00", "#FDE68A",
                ),
                _make_ban_card(
                    "kpiTardy", 964, 96, 300, 104, 800, f_tbl, "Tardiness Rate %",
                    "Late in Last 30 Days (%)", "Share of staff with days_late_last_30 > 0", "#D55E00", "#FDBA74",
                ),
                # Zone 2 (6+6 cols)
                _make_cartesian(
                    "chtMgrAttr",
                    "clusteredBarChart",
                    16,
                    216,
                    616,
                    232,
                    900,
                    "dim_manager",
                    "manager_name",
                    [(f_tbl, "Overall Attrition Rate %")],
                    "Amy Dunn, Webster Butler (61.9%) & Kissy Sullivan (54.5%) Lead Exits",
                    "All 3 exceed 95% binomial funnel upper bound (still n < 30)",
                    bar_color="#D55E00",
                ),
                _make_cartesian(
                    "chtPerfAttr",
                    "clusteredColumnChart",
                    648,
                    216,
                    616,
                    232,
                    1000,
                    "dim_employee",
                    "performance_score",
                    [(f_tbl, "Active Headcount"), (f_tbl, "Terminated Headcount")],
                    "Attrition Occurs Primarily Among 'Fully Meets' Core Staff (81/104)",
                    "Only 15 exits were PIP / Needs Improvement (KM Log-Rank p = 0.114)",
                ),
                # Zone 3: Full-width Scorecard (12 cols)
                _make_table(
                    "tblMgrScorecard",
                    16,
                    464,
                    1248,
                    240,
                    1100,
                    [
                        ("dim_manager", "manager_name", False),
                        ("dim_manager", "span_tier", False),
                        (f_tbl, "Total Historical Headcount", True),
                        (f_tbl, "Terminated Headcount", True),
                        (f_tbl, "Overall Attrition Rate %", True),
                        (f_tbl, "Median Engagement Score", True),
                        (f_tbl, "Median Absences", True),
                        (f_tbl, "Small Sample Warning", True),
                    ],
                    "Manager Retention & Attendance Scorecard (RLS-Ready with n >= 30 Guardrail)",
                    "Use for targeted stay-interview prioritization in Production (15% holdout / stepped-wedge rollout)",
                ),
            ],
        ),
    ]

    page_ids: list[str] = []
    for page_id, display_name, visuals in pages_spec:
        page_ids.append(page_id)
        page_dir = REPORT_DIR / "definition" / "pages" / page_id
        page_path = page_dir / "page.json"
        _write_json(
            page_path,
            {
                "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.0.0/schema.json",
                "name": page_id,
                "displayName": display_name,
                "displayOption": "FitToPage",
                "width": 1280,
                "height": 720,
            },
        )
        created_files.append(page_path)
        for vis in visuals:
            v_path = page_dir / "visuals" / vis["name"] / "visual.json"
            _write_json(v_path, vis)
            created_files.append(v_path)

    pages_meta_path = REPORT_DIR / "definition" / "pages" / "pages.json"
    _write_json(
        pages_meta_path,
        {
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.0.0/schema.json",
            "pageOrder": page_ids,
            "activePageName": page_ids[0],
        },
    )
    created_files.append(pages_meta_path)

    return created_files


def validate_pbir_schemas() -> tuple[int, list[tuple[str, list[str]]]]:
    """Validate all PBIP/PBIR JSON files against official Microsoft JSON schemas."""
    import requests
    from jsonschema import Draft7Validator
    from referencing import Registry, Resource

    cache: dict[str, dict] = {}

    def retrieve(uri: str):
        if uri not in cache:
            resp = requests.get(uri, timeout=15)
            resp.raise_for_status()
            cache[uri] = resp.json()
        return Resource.from_contents(cache[uri])

    registry = Registry(retrieve=retrieve)
    checked = 0
    errors: list[tuple[str, list[str]]] = []
    targets = list(PBIP_DIR.rglob("*.json")) + list(PBIP_DIR.rglob("*.pbip")) + list(PBIP_DIR.rglob("*.pbir"))
    for p in targets:
        if p.name == "ExecutiveTheme.json" or ".pbi" in p.parts:
            continue
        doc = json.loads(p.read_text(encoding="utf-8"))
        schema_uri = doc.get("$schema")
        if not schema_uri:
            continue
        if schema_uri not in cache:
            resp = requests.get(schema_uri, timeout=15)
            resp.raise_for_status()
            cache[schema_uri] = resp.json()
        validator = Draft7Validator(cache[schema_uri], registry=registry)
        errs = [f"{'.'.join(str(x) for x in e.path)}: {e.message}" for e in validator.iter_errors(doc)]
        checked += 1
        if errs:
            errors.append((str(p.relative_to(PBIP_DIR)), errs[:5]))
    return checked, errors
