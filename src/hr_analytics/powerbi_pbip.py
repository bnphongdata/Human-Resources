"""Power BI Project (.pbip) generator — Vietnamese Executive UI (dashboard-design-mastery).

Applies: 60-30-10 color theory, Okabe-Ito colorblind-safe palette, 12-col / 8px grid,
subtle card elevation (dropShadow + divider + padding + 10px radius), BANs with context
subtitles, Action Titles, Vietnamese display names, and Microsoft PBIR schema validation.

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


def _card_chrome(
    title: str,
    subtitle: str | None = None,
    accent_border: str = "#E2E8F0",
    show_divider: bool = True,
) -> dict:
    """Enforce 30% container structure: crisp white card, 10px radius, subtle shadow & padding."""
    objs: dict = {
        "title": [
            {
                "properties": {
                    "show": _lit("true"),
                    "text": _lit(f"'{title}'"),
                    "fontFamily": _lit("'Segoe UI', wf_standard-font, helvetica, arial, sans-serif"),
                    "fontColor": {"solid": {"color": _lit("'#0F172A'")}},
                    "fontSize": _lit("10.5D"),
                    "bold": _lit("true"),
                    "titleWrap": _lit("true"),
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
                    "radius": _lit("10D"),
                    "width": _lit("1D"),
                }
            }
        ],
        "dropShadow": [
            {
                "properties": {
                    "show": _lit("true"),
                    "color": {"solid": {"color": _lit("'#0F172A'")}},
                    "transparency": _lit("92D"),
                    "shadowBlur": _lit("8D"),
                    "shadowDistance": _lit("2D"),
                    "angle": _lit("90D"),
                }
            }
        ],
        "padding": [
            {
                "properties": {
                    "top": _lit("8D"),
                    "bottom": _lit("8D"),
                    "left": _lit("12D"),
                    "right": _lit("12D"),
                }
            }
        ],
    }
    if show_divider:
        objs["divider"] = [
            {
                "properties": {
                    "show": _lit("true"),
                    "color": {"solid": {"color": _lit("'#F1F5F9'")}},
                    "width": _lit("1D"),
                }
            }
        ]
    if subtitle:
        objs["subTitle"] = [
            {
                "properties": {
                    "show": _lit("true"),
                    "text": _lit(f"'{subtitle}'"),
                    "fontFamily": _lit("'Segoe UI', wf_standard-font, helvetica, arial, sans-serif"),
                    "fontColor": {"solid": {"color": _lit("'#64748B'")}},
                    "fontSize": _lit("8.5D"),
                    "titleWrap": _lit("true"),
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
    display_name: str,
    title: str,
    context_subtitle: str,
    value_color: str = "#0F172A",
    accent_border: str = "#E2E8F0",
) -> dict:
    """BAN (Big Attention-Getting Number) card always paired with Vietnamese context subtitle."""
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
                                "displayName": display_name,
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
                            "fontSize": _lit("23D"),
                            "bold": _lit("true"),
                            "fontFamily": _lit("'Segoe UI Semibold', wf_standard-font, helvetica, arial, sans-serif"),
                        }
                    }
                ],
                "categoryLabels": [{"properties": {"show": _lit("false")}}],
            },
            "visualContainerObjects": _card_chrome(
                title, context_subtitle, accent_border, show_divider=False
            ),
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
    display_name: str,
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
                                "displayName": display_name,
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
            "visualContainerObjects": _card_chrome(
                title, accent_border="#CBD5E1", show_divider=False
            ),
        },
    }


def _make_clear_slicers_btn(
    name: str,
    x: float,
    y: float,
    w: float,
    h: float,
    z: int,
) -> dict:
    """Native Power BI ClearAllSlicers action button in PBIR 2.0.0 schema."""
    return {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.0.0/schema.json",
        "name": name,
        "position": {"x": x, "y": y, "z": z, "width": w, "height": h, "tabOrder": z},
        "visual": {
            "visualType": "actionButton",
            "objects": {
                "icon": [
                    {
                        "properties": {
                            "shapeType": _lit("'reset'"),
                            "lineColor": {"solid": {"color": _lit("'#D55E00'")}},
                        }
                    }
                ],
                "text": [
                    {
                        "properties": {
                            "show": _lit("true"),
                            "text": _lit("'Xóa Bộ Lọc'"),
                            "fontColor": {"solid": {"color": _lit("'#D55E00'")}},
                            "fontSize": _lit("10D"),
                            "bold": _lit("true"),
                            "fontFamily": _lit("'Segoe UI Semibold', wf_standard-font, helvetica, arial, sans-serif"),
                        }
                    }
                ],
                "fill": [
                    {
                        "properties": {
                            "show": _lit("true"),
                            "fillColor": {"solid": {"color": _lit("'#FFF7ED'")}},
                        }
                    }
                ],
                "outline": [
                    {
                        "properties": {
                            "show": _lit("true"),
                            "lineColor": {"solid": {"color": _lit("'#FDBA74'")}},
                            "roundEdge": _lit("10D"),
                            "weight": _lit("1D"),
                        }
                    }
                ],
            },
            "visualContainerObjects": {
                "background": [{"properties": {"show": _lit("false")}}],
                "border": [{"properties": {"show": _lit("false")}}],
                "visualLink": [
                    {
                        "properties": {
                            "show": _lit("true"),
                            "type": _lit("'ClearAllSlicers'"),
                            "tooltip": _lit("'Xóa tất cả bộ lọc Slicer trên trang hiện tại'"),
                        }
                    }
                ],
            },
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
    cat_display: str,
    y_measures: list[tuple[str, str, str]],
    title: str,
    subtitle: str,
    series: tuple[str, str, str] | None = None,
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
                    "displayName": cat_display,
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
                    "displayName": disp,
                }
                for ent, msr, disp in y_measures
            ]
        },
    }
    if series is not None:
        s_ent, s_col, s_disp = series
        query_state["Series"] = {
            "projections": [
                {
                    "field": _col_field(s_ent, s_col),
                    "queryRef": f"{s_ent}.{s_col}",
                    "nativeQueryRef": s_col,
                    "displayName": s_disp,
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
        "categoryAxis": [{"properties": {"showAxisTitle": _lit("false")}}],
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
    fields: list[tuple[str, str, bool, str]],
    title: str,
    subtitle: str,
) -> dict:
    projections = []
    for ent, prop, is_measure, disp in fields:
        projections.append(
            {
                "field": _msr_field(ent, prop) if is_measure else _col_field(ent, prop),
                "queryRef": f"{ent}.{prop}",
                "nativeQueryRef": prop,
                "displayName": disp,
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
                                                "fontSize": "14pt",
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
                            "radius": _lit("10D"),
                        }
                    }
                ],
                "dropShadow": [
                    {
                        "properties": {
                            "show": _lit("true"),
                            "color": {"solid": {"color": _lit("'#0F172A'")}},
                            "transparency": _lit("86D"),
                            "shadowBlur": _lit("10D"),
                            "shadowDistance": _lit("3D"),
                            "angle": _lit("90D"),
                        }
                    }
                ],
                "padding": [
                    {
                        "properties": {
                            "top": _lit("8D"),
                            "bottom": _lit("8D"),
                            "left": _lit("14D"),
                            "right": _lit("14D"),
                        }
                    }
                ],
            },
        },
    }


def _write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def build_pbir_report() -> list[Path]:
    """Generate PBIP entry file, 60-30-10 Executive Theme, and 3 Vietnamese PBIR pages."""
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
            "textClasses": {
                "title": {
                    "fontFace": "Segoe UI",
                    "fontSize": 11,
                    "color": "#0F172A",
                },
                "header": {
                    "fontFace": "Segoe UI Semibold",
                    "fontSize": 10,
                    "color": "#0F172A",
                },
                "label": {
                    "fontFace": "Segoe UI",
                    "fontSize": 9,
                    "color": "#475569",
                },
                "callout": {
                    "fontFace": "Segoe UI Semibold",
                    "fontSize": 22,
                    "color": "#0F172A",
                },
            },
            "visualStyles": {
                "*": {
                    "*": {
                        "background": [{"color": {"solid": {"color": "#FFFFFF"}}, "transparency": 0}],
                        "border": [{"show": True, "color": {"solid": {"color": "#E2E8F0"}}, "radius": 10}],
                    }
                },
                "page": {
                    "*": {
                        "background": [{"color": {"solid": {"color": "#F1F5F9"}}, "transparency": 0}],
                        "outspace": [{"color": {"solid": {"color": "#E2E8F0"}}, "transparency": 0}],
                    }
                },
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

    # 6. Build 3 Vietnamese 8px-Aligned Dashboard Pages (1280x720)
    f_tbl = "fact_employee_snapshot"
    pages_spec = [
        (
            "execOverview",
            "1. Tổng Quan Điều Hành",
            [
                _make_textbox(
                    "hdr01",
                    16,
                    16,
                    616,
                    64,
                    100,
                    "Khối Sản Xuất & 2 Kênh Tuyển Dụng Chiếm 80% Rủi Ro Nghỉ Việc",
                    "BLUF: 33.4% nghỉ việc (104/311) = $6.83M quỹ lương | Chốt 28/02/2019 | Bùi Nhất Phong",
                ),
                _make_slicer("slcDept1", 644, 16, 160, 64, 200, "dim_department", "department_name", "Phòng Ban", "Phòng Ban"),
                _make_slicer("slcSrc1", 816, 16, 160, 64, 300, "dim_recruitment_source", "recruitment_source", "Kênh Tuyển Dụng", "Kênh Tuyển Dụng"),
                _make_slicer("slcStat1", 988, 16, 160, 64, 400, "dim_employee", "employment_status", "Trạng Thái", "Trạng Thái"),
                _make_clear_slicers_btn("btnClear1", 1160, 16, 104, 64, 450),
                # 5 BAN KPI Cards with Vietnamese context subtitles (y=96, h=104)
                _make_ban_card(
                    "kpiTotalHC", 16, 96, 236, 104, 500, f_tbl, "Total Historical Headcount",
                    "Tổng Nhân Sự", "Tổng Nhân Sự (n)", "207 Đang làm · 104 Đã nghỉ", "#1B365D",
                ),
                _make_ban_card(
                    "kpiAttrRate", 268, 96, 236, 104, 600, f_tbl, "Overall Attrition Rate %",
                    "Tỷ Lệ Nghỉ Việc", "Tỷ Lệ Nghỉ Việc", "KTC Wilson 95%: [28.4%–38.9%]", "#D55E00", "#FDBA74",
                ),
                _make_ban_card(
                    "kpiAttrDelta", 520, 96, 236, 104, 700, f_tbl, "Attrition vs 25% Benchmark (pp)",
                    "Lệch Mục Tiêu 25%", "So Với Mục Tiêu 25%", "▲ Vượt ngưỡng (88 Tự nguyện / 16 Sa thải)", "#D55E00", "#FDBA74",
                ),
                _make_ban_card(
                    "kpiActivePay", 772, 96, 240, 104, 800, f_tbl, "Active Annual Payroll (USD)",
                    "Quỹ Lương Đang Làm", "Quỹ Lương Đang Làm", "68.2% trên tổng $21.47M quỹ lương", "#1B365D",
                ),
                _make_ban_card(
                    "kpiMedSal", 1028, 96, 236, 104, 900, f_tbl, "Median Base Salary (USD)",
                    "Trung Vị Lương Năm", "Trung Vị Lương Năm", "IQR $16.5k · Lệch phải (Skew 3.31)", "#0072B2",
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
                    "Phòng Ban",
                    [(f_tbl, "Overall Attrition Rate %", "Tỷ Lệ Nghỉ Việc (%)")],
                    "Production Chiếm 79.8% Tổng Ca Nghỉ (Tỷ Lệ 39.7%)",
                    "Chi² p = 0.024 | Lưu ý: Software Eng (n=11), Admin (n=9), Exec (n=1) có cỡ mẫu nhỏ n < 30",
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
                    "Kênh Tuyển Dụng",
                    [(f_tbl, "Overall Attrition Rate %", "Tỷ Lệ Nghỉ Việc (%)")],
                    "Google Search (61.2%) & Diversity Fair (55.2%) Gấp 3 Lần Referral",
                    "Chi² p < 0.001, Cramér's V = 0.33 | Giữ chân 5 năm Diversity Fair: 52.5% vs 74.7%",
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
                    "Năm Tuyển Dụng",
                    [(f_tbl, "Active Headcount", "Đang Làm"), (f_tbl, "Terminated Headcount", "Đã Nghỉ")],
                    "Nhóm Tuyển Sớm (2006–2012) Nghỉ 55.3% So Với 13.0% Gần Đây",
                    "Theo ngày tuyển (hire_date_sk) | Nhóm gần đây phản ánh thời gian quan sát ngắn hơn",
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
                    "Trạng Thái",
                    [(f_tbl, "Total Historical Headcount", "Số Nhân Sự")],
                    "84.6% Ca Nghỉ Việc Là Tự Nguyện (88 / 104 Nhân Sự)",
                    "Thanh ngang sắp xếp giúp so sánh độ dài chính xác hơn biểu đồ tròn",
                    bar_color="#64748B",
                ),
            ],
        ),
        (
            "compPayEquity",
            "2. Lương & Công Bằng Thu Nhập",
            [
                _make_textbox(
                    "hdr02",
                    16,
                    16,
                    616,
                    64,
                    100,
                    "Nhóm Vai Trò Quyết Định Lương — Không Có Chênh Lệch Giới Tính",
                    "Mincer HC3 (Adj. R² = 0.535, Max VIF = 1.12): Nữ +0.04% (p = 0.99), Chủng tộc +3.6%",
                ),
                _make_slicer("slcRole2", 644, 16, 160, 64, 200, "dim_position", "role_family", "Nhóm Vai Trò", "Nhóm Vai Trò"),
                _make_slicer("slcSex2", 816, 16, 160, 64, 300, "dim_employee", "sex", "Giới Tính", "Giới Tính"),
                _make_slicer("slcDept2", 988, 16, 160, 64, 400, "dim_department", "department_name", "Phòng Ban", "Phòng Ban"),
                _make_clear_slicers_btn("btnClear2", 1160, 16, 104, 64, 450),
                # 4 BAN Cards (4 x 300px, y=96, h=104)
                _make_ban_card(
                    "kpiHistPay", 16, 96, 300, 104, 500, f_tbl, "Historical Total Payroll (USD)",
                    "Tổng Quỹ Lương Lịch Sử", "Tổng Quỹ Lương Lịch Sử", "Hệ số Gini = 0.159 · Top 20% hưởng 30.9%", "#1B365D",
                ),
                _make_ban_card(
                    "kpiMedSal2", 332, 96, 300, 104, 600, f_tbl, "Median Base Salary (USD)",
                    "Trung Vị Lương Năm", "Trung Vị Lương Năm", "Trung bình $69,021 bị kéo cao bởi lãnh đạo", "#0072B2",
                ),
                _make_ban_card(
                    "kpiTermPay", 648, 96, 300, 104, 700, f_tbl, "Terminated Salary Exposure (USD)",
                    "Quỹ Lương Đã Nghỉ", "Quỹ Lương Nhóm Đã Nghỉ", "Chiếm 31.8% tổng quỹ lương lịch sử", "#D55E00", "#FDBA74",
                ),
                _make_ban_card(
                    "kpiReplCost", 964, 96, 300, 104, 800, f_tbl, "Replacement Cost Mid (100% Salary USD)",
                    "Chi Phí Thay Thế (100%)", "Chi Phí Thay Thế (100%)", "Biên độ ước tính (50%–150%): $3.42M–$10.25M", "#E69F00", "#FDE68A",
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
                    "Nhóm Vai Trò",
                    [(f_tbl, "Median Base Salary (USD)", "Trung Vị Lương (USD)")],
                    "Software Eng (+61.8%) & IT/Data (+58.0%) Dẫn Đầu Khung Lương",
                    "Dùng Trung vị để tránh nhiễu từ 21 ngoại lai lương cao (MAD)",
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
                    "Phòng Ban",
                    [(f_tbl, "Median Base Salary (USD)", "Trung Vị Lương (USD)")],
                    "Chênh Lệch Giới Tính Thô (-$1,287, p = 0.20) Mất Hết Trong Từng Vai Trò",
                    "Okabe-Ito Xanh vs Navy | Nữ n=176 so với Nam n=135",
                    series=("dim_employee", "sex", "Giới Tính"),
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
                    "Lý Do Nghỉ Việc",
                    [(f_tbl, "Terminated Salary Exposure (USD)", "Quỹ Lương Đã Nghỉ (USD)")],
                    "33 Ca Nghỉ Tự Nguyện Kiểm Soát Được Làm Mất $2.09M Quỹ Lương",
                    "'unhappy' (14) + 'more money' (11) + 'hours' (8) = 37.5% ca tự nguyện nghỉ",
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
                        ("dim_position", "role_family", False, "Nhóm Vai Trò"),
                        ("dim_employee", "sex", False, "Giới Tính"),
                        (f_tbl, "Total Historical Headcount", True, "Nhân Sự"),
                        (f_tbl, "Median Base Salary (USD)", True, "Trung Vị Lương"),
                        (f_tbl, "Active Annual Payroll (USD)", True, "Quỹ Lương Đang Làm"),
                    ],
                    "Bảng Kiểm Toán Lương Theo Nhóm Vai Trò & Giới Tính",
                    "Đối soát công bằng thu nhập trên nhân sự hiện tại và lịch sử",
                ),
            ],
        ),
        (
            "mgrAttendanceRisk",
            "3. Quản Lý & Rủi Ro Chuyên Cần",
            [
                _make_textbox(
                    "hdr03",
                    16,
                    16,
                    616,
                    64,
                    100,
                    "3 Quản Lý Sản Xuất Vượt Ngưỡng Phễu 95%; Gắn Kết Ẩn Rủi Ro",
                    "Lưu ý thống kê: Mọi đội nhóm quản lý đều có n < 30 — luôn đối chiếu Cảnh Báo Cỡ Mẫu",
                ),
                _make_slicer("slcDept3", 644, 16, 160, 64, 200, "dim_department", "department_name", "Phòng Ban", "Phòng Ban"),
                _make_slicer("slcSpan3", 816, 16, 160, 64, 300, "dim_manager", "span_tier", "Quy Mô Quản Lý", "Quy Mô Đội"),
                _make_slicer("slcPerf3", 988, 16, 160, 64, 400, "dim_employee", "performance_score", "Hiệu Suất", "Hiệu Suất"),
                _make_clear_slicers_btn("btnClear3", 1160, 16, 104, 64, 450),
                # 4 BAN Cards
                _make_ban_card(
                    "kpiMedEng", 16, 96, 300, 104, 500, f_tbl, "Median Engagement Score",
                    "Trung Vị Gắn Kết", "Trung Vị Gắn Kết (1–5)", "Tự nguyện nghỉ 4.27 vs Sa thải 3.79", "#1B365D",
                ),
                _make_ban_card(
                    "kpiMedSat", 332, 96, 300, 104, 600, f_tbl, "Median Satisfaction Score",
                    "Trung Vị Hài Lòng", "Trung Vị Hài Lòng (1–5)", "Nhóm Active và Đã nghỉ bằng nhau (4.00)", "#0072B2",
                ),
                _make_ban_card(
                    "kpiMedAbs", 648, 96, 300, 104, 700, f_tbl, "Median Absences",
                    "Trung Vị Ngày Vắng", "Trung Vị Ngày Vắng Mặt", "IQR 10 ngày (Nhóm nghỉ 11 vs Active 10)", "#E69F00", "#FDE68A",
                ),
                _make_ban_card(
                    "kpiTardy", 964, 96, 300, 104, 800, f_tbl, "Tardiness Rate %",
                    "Tỷ Lệ Đi Muộn 30N", "Tỷ Lệ Đi Muộn 30 Ngày (%)", "Nhân sự có days_late_last_30 > 0", "#D55E00", "#FDBA74",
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
                    "Quản Lý",
                    [(f_tbl, "Overall Attrition Rate %", "Tỷ Lệ Nghỉ Việc (%)")],
                    "Amy Dunn, Webster Butler (61.9%) & Kissy Sullivan (54.5%) Cao Nhất",
                    "Cả 3 quản lý đều vượt biên trên phễu nhị thức 95% (vẫn cần lưu ý n < 30)",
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
                    "Điểm Hiệu Suất",
                    [(f_tbl, "Active Headcount", "Đang Làm"), (f_tbl, "Terminated Headcount", "Đã Nghỉ")],
                    "81/104 Ca Nghỉ Việc Thuộc Nhóm Đạt Chuẩn ('Fully Meets')",
                    "Chỉ 15 ca nghỉ nằm ở nhóm PIP / Cần cải thiện (Log-Rank p = 0.114)",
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
                        ("dim_manager", "manager_name", False, "Quản Lý"),
                        ("dim_manager", "span_tier", False, "Quy Mô Đội"),
                        (f_tbl, "Total Historical Headcount", True, "Tổng Nhân Sự"),
                        (f_tbl, "Terminated Headcount", True, "Đã Nghỉ"),
                        (f_tbl, "Overall Attrition Rate %", True, "Tỷ Lệ Nghỉ Việc"),
                        (f_tbl, "Median Engagement Score", True, "Trung Vị Gắn Kết"),
                        (f_tbl, "Median Absences", True, "Trung Vị Vắng Mặt"),
                        (f_tbl, "Small Sample Warning", True, "Cảnh Báo Cỡ Mẫu"),
                    ],
                    "Bảng Điểm Giữ Chân & Chuyên Cần Theo Quản Lý (Sẵn Sàng Phân Quyền RLS)",
                    "Ưu tiên phỏng vấn giữ chân (Stay-Interview) tại Production theo thiết kế 15% Holdout / Stepped-Wedge",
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
                "objects": {
                    "background": [
                        {
                            "properties": {
                                "color": {"solid": {"color": _lit("'#F1F5F9'")}},
                                "transparency": _lit("0D"),
                            }
                        }
                    ],
                    "outspace": [
                        {
                            "properties": {
                                "color": {"solid": {"color": _lit("'#E2E8F0'")}},
                                "transparency": _lit("0D"),
                            }
                        }
                    ],
                },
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
