"""Power BI Project (.pbip) generator: Gold CSV export, PBIR Report & Schema Validation.

Author: Bùi Nhất Phong (bnphongdata)
"""

from __future__ import annotations

import json
import uuid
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


def _uid() -> str:
    return uuid.uuid4().hex[:20]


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


def _title_obj(title: str, subtitle: str | None = None) -> dict:
    objs: dict = {
        "title": [
            {
                "properties": {
                    "show": _lit("true"),
                    "text": _lit(f"'{title}'"),
                    "fontSize": _lit("11D"),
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
                    "color": {"solid": {"color": _lit("'#E2E8F0'")}},
                    "radius": _lit("6D"),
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
                    "fontSize": _lit("8.5D"),
                }
            }
        ]
    return objs


def _make_card(
    name: str,
    x: float,
    y: float,
    w: float,
    h: float,
    z: int,
    entity: str,
    measure: str,
    title: str,
) -> dict:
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
            "visualContainerObjects": _title_obj(title),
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
                "data": [{"properties": {"mode": _lit("'Dropdown'")}}]
            },
            "visualContainerObjects": _title_obj(title),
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
    subtitle: str | None = None,
    series: tuple[str, str] | None = None,
    sort_desc_by_first_y: bool = True,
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
            "objects": {
                "labels": [{"properties": {"show": _lit("true")}}]
            },
            "visualContainerObjects": _title_obj(title, subtitle),
        },
    }


def _make_donut(
    name: str,
    x: float,
    y: float,
    w: float,
    h: float,
    z: int,
    cat_entity: str,
    cat_col: str,
    y_entity: str,
    y_measure: str,
    title: str,
) -> dict:
    return {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.0.0/schema.json",
        "name": name,
        "position": {"x": x, "y": y, "z": z, "width": w, "height": h, "tabOrder": z},
        "visual": {
            "visualType": "donutChart",
            "query": {
                "queryState": {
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
                                "field": _msr_field(y_entity, y_measure),
                                "queryRef": f"{y_entity}.{y_measure}",
                                "nativeQueryRef": y_measure,
                            }
                        ]
                    },
                }
            },
            "objects": {
                "labels": [{"properties": {"show": _lit("true")}}]
            },
            "visualContainerObjects": _title_obj(title),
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
            "visualContainerObjects": _title_obj(title),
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
                                                "fontSize": "16pt",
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
                                                "fontSize": "9.5pt",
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
                            "show": _lit("false"),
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
    """Generate PBIP entry file, Executive Theme, and 3 PBIR Report pages."""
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

    # 4. Executive Theme JSON
    theme_path = REPORT_DIR / "StaticResources" / "RegisteredResources" / "ExecutiveTheme.json"
    _write_json(
        theme_path,
        {
            "name": "ExecutiveTheme",
            "dataColors": [
                "#1B365D",
                "#0072B2",
                "#D55E00",
                "#E69F00",
                "#009E73",
                "#64748B",
                "#CC79A7",
                "#0F172A",
            ],
            "background": "#F1F5F9",
            "foreground": "#0F172A",
            "tableAccent": "#1B365D",
            "visualStyles": {
                "*": {
                    "*": {
                        "background": [{"color": {"solid": {"color": "#FFFFFF"}}, "transparency": 0}],
                        "border": [{"show": True, "color": {"solid": {"color": "#E2E8F0"}}, "radius": 6}],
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
                    "name": "ExecutiveTheme",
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
                            "name": "ExecutiveTheme",
                            "path": "ExecutiveTheme.json",
                            "type": "CustomTheme",
                        }
                    ],
                }
            ],
            "settings": {
                "useStylableVisualContainerHeader": True,
            },
        },
    )
    created_files.append(rep_path)

    # 6. Build 3 Dashboard Pages (1280x720)
    f_tbl = "fact_employee_snapshot"
    pages_spec = [
        (
            "execOverview",
            "Executive Overview",
            [
                _make_textbox(
                    "hdr01",
                    16,
                    12,
                    700,
                    64,
                    100,
                    "HR Workforce Analytics — Executive Overview",
                    "Kimball Star Schema | Snapshot 2019-02-28 | Author: Bùi Nhất Phong (bnphongdata)",
                ),
                _make_slicer("slcDept1", 728, 12, 175, 64, 200, "dim_department", "department_name", "Department"),
                _make_slicer("slcSrc1", 913, 12, 175, 64, 300, "dim_recruitment_source", "recruitment_source", "Hiring Source"),
                _make_slicer("slcStat1", 1098, 12, 166, 64, 400, "dim_employee", "employment_status", "Status"),
                # 5 KPI Cards (y=88, h=100)
                _make_card("kpiTotalHC", 16, 88, 240, 100, 500, f_tbl, "Total Historical Headcount", "Total Headcount"),
                _make_card("kpiActiveHC", 268, 88, 240, 100, 600, f_tbl, "Active Headcount", "Active Headcount"),
                _make_card("kpiAttrRate", 520, 88, 240, 100, 700, f_tbl, "Overall Attrition Rate %", "Attrition Rate %"),
                _make_card("kpiActivePay", 772, 88, 246, 100, 800, f_tbl, "Active Annual Payroll (USD)", "Active Payroll (USD)"),
                _make_card("kpiMedSal", 1030, 88, 234, 100, 900, f_tbl, "Median Base Salary (USD)", "Median Salary (USD)"),
                # 4 Charts (rows y=200 & y=458)
                _make_cartesian(
                    "chtDeptAttr",
                    "clusteredBarChart",
                    16,
                    200,
                    618,
                    246,
                    1000,
                    "dim_department",
                    "department_name",
                    [(f_tbl, "Overall Attrition Rate %")],
                    "Attrition Rate % by Department",
                    "Production concentrates 79.8% of company exits",
                ),
                _make_cartesian(
                    "chtSrcAttr",
                    "clusteredBarChart",
                    646,
                    200,
                    618,
                    246,
                    1100,
                    "dim_recruitment_source",
                    "recruitment_source",
                    [(f_tbl, "Overall Attrition Rate %")],
                    "Attrition Rate % by Recruitment Source",
                    "Google Search (61.2%) & Diversity Fair (55.2%) lead exits",
                ),
                _make_cartesian(
                    "chtHireTrend",
                    "clusteredColumnChart",
                    16,
                    458,
                    760,
                    246,
                    1200,
                    "dim_date",
                    "year",
                    [(f_tbl, "Active Headcount"), (f_tbl, "Terminated Headcount")],
                    "Active vs. Terminated Headcount by Hire Year",
                    "Role-playing active date relationship via hire_date_sk",
                    sort_desc_by_first_y=False,
                ),
                _make_donut(
                    "chtStatusMix",
                    788,
                    458,
                    476,
                    246,
                    1300,
                    "dim_employee",
                    "employment_status",
                    f_tbl,
                    "Total Historical Headcount",
                    "Workforce Breakdown by Employment Status",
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
                    12,
                    700,
                    64,
                    100,
                    "Compensation Structure & Pay Equity Forensics",
                    "Role-Family Salary Drivers & Terminated Payroll Exposure (USD)",
                ),
                _make_slicer("slcRole2", 728, 12, 185, 64, 200, "dim_position", "role_family", "Role Family"),
                _make_slicer("slcSex2", 923, 12, 155, 64, 300, "dim_employee", "sex", "Sex"),
                _make_slicer("slcDept2", 1088, 12, 176, 64, 400, "dim_department", "department_name", "Department"),
                # 4 KPI Cards
                _make_card("kpiHistPay", 16, 88, 302, 100, 500, f_tbl, "Historical Total Payroll (USD)", "Historical Payroll"),
                _make_card("kpiMedSal2", 330, 88, 302, 100, 600, f_tbl, "Median Base Salary (USD)", "Median Salary"),
                _make_card("kpiTermPay", 644, 88, 302, 100, 700, f_tbl, "Terminated Salary Exposure (USD)", "Departed Salary Exposure"),
                _make_card("kpiReplCost", 958, 88, 306, 100, 800, f_tbl, "Replacement Cost Mid (100% Salary USD)", "Est. Replacement Cost (100%)"),
                # Charts + Table
                _make_cartesian(
                    "chtRoleMedSal",
                    "clusteredBarChart",
                    16,
                    200,
                    618,
                    246,
                    900,
                    "dim_position",
                    "role_family",
                    [(f_tbl, "Median Base Salary (USD)")],
                    "Median Base Salary by Role Family",
                    "Role family explains >53% of log-salary variance",
                ),
                _make_cartesian(
                    "chtDeptSexSal",
                    "clusteredColumnChart",
                    646,
                    200,
                    618,
                    246,
                    1000,
                    "dim_department",
                    "department_name",
                    [(f_tbl, "Median Base Salary (USD)")],
                    "Median Salary by Department & Sex",
                    "Adjusted gender pay gap is +0.04% (p = 0.99)",
                    series=("dim_employee", "sex"),
                ),
                _make_cartesian(
                    "chtExitPay",
                    "clusteredBarChart",
                    16,
                    458,
                    618,
                    246,
                    1100,
                    "dim_employee",
                    "term_reason",
                    [(f_tbl, "Terminated Salary Exposure (USD)")],
                    "Departed Salary Exposure by Exit Reason",
                    "Controllable dissatisfaction ('unhappy', 'more money', 'hours') drives $2.09M",
                ),
                _make_table(
                    "tblPayEquity",
                    646,
                    458,
                    618,
                    246,
                    1200,
                    [
                        ("dim_position", "role_family", False),
                        ("dim_employee", "sex", False),
                        (f_tbl, "Total Historical Headcount", True),
                        (f_tbl, "Median Base Salary (USD)", True),
                        (f_tbl, "Active Annual Payroll (USD)", True),
                    ],
                    "Role & Gender Pay Equity Breakdown",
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
                    12,
                    700,
                    64,
                    100,
                    "Manager Scorecard, Engagement & Attendance Risk",
                    "Warning: All manager cohorts have n < 30; review Small Sample Warning alongside rates",
                ),
                _make_slicer("slcDept3", 728, 12, 180, 64, 200, "dim_department", "department_name", "Department"),
                _make_slicer("slcSpan3", 918, 12, 170, 64, 300, "dim_manager", "span_tier", "Manager Span"),
                _make_slicer("slcPerf3", 1098, 12, 166, 64, 400, "dim_employee", "performance_score", "Perf Score"),
                # 4 KPI Cards
                _make_card("kpiMedEng", 16, 88, 302, 100, 500, f_tbl, "Median Engagement Score", "Median Engagement"),
                _make_card("kpiMedSat", 330, 88, 302, 100, 600, f_tbl, "Median Satisfaction Score", "Median Satisfaction"),
                _make_card("kpiMedAbs", 644, 88, 302, 100, 700, f_tbl, "Median Absences", "Median Absences"),
                _make_card("kpiTardy", 958, 88, 306, 100, 800, f_tbl, "Tardiness Rate %", "Late-30d Rate %"),
                # Charts + Manager Scorecard Table
                _make_cartesian(
                    "chtMgrAttr",
                    "clusteredBarChart",
                    16,
                    200,
                    618,
                    246,
                    900,
                    "dim_manager",
                    "manager_name",
                    [(f_tbl, "Overall Attrition Rate %")],
                    "Attrition Rate % by Manager",
                    "Amy Dunn, Webster Butler (61.9%) & Kissy Sullivan (54.5%) lead exits",
                ),
                _make_cartesian(
                    "chtPerfAttr",
                    "clusteredColumnChart",
                    646,
                    200,
                    618,
                    246,
                    1000,
                    "dim_employee",
                    "performance_score",
                    [(f_tbl, "Total Historical Headcount"), (f_tbl, "Terminated Headcount")],
                    "Headcount & Exits by Performance Score",
                    "Active vs. Terminated volume across performance tiers",
                ),
                _make_table(
                    "tblMgrScorecard",
                    16,
                    458,
                    1248,
                    246,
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
                    "Manager Workforce & Retention Scorecard (RLS-Ready)",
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
        if p.name == "ExecutiveTheme.json":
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

