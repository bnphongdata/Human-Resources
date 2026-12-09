"""Power BI Project (.pbip) generator — Bento Grid Vietnamese Executive UI.

Applies the Bento Grid layout architecture (Navy-Ice 60-30-10 surfaces, circular Navy
icon badges on KPI cards, 4-tile Hero BANs, 3-column analytical Bento grid, 5-pill
bottom summary strip, Vietnamese labels, ClearAllSlicers button, and PBIR validation).

Author: Bùi Nhất Phong (bnphongdata)
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import duckdb
import matplotlib.patches as patches
import matplotlib.pyplot as plt

from hr_analytics.config import BI_DIR, DUCKDB_PATH

PBIP_DIR = BI_DIR / "powerbi_project"
DATA_CSV_DIR = PBIP_DIR / "data"
SEMANTIC_MODEL_DIR = PBIP_DIR / "HR_Workforce_Analytics.SemanticModel"
REPORT_DIR = PBIP_DIR / "HR_Workforce_Analytics.Report"
RESOURCES_DIR = REPORT_DIR / "StaticResources" / "RegisteredResources"

GOLD_TABLES = [
    "dim_date",
    "dim_department",
    "dim_position",
    "dim_manager",
    "dim_recruitment_source",
    "dim_employee",
    "fact_employee_snapshot",
]

NAVY_HEX = "#0A2E5C"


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


def generate_bento_icons() -> list[str]:
    """Render crisp circular Navy PNG icons for Bento KPI cards into RegisteredResources."""
    RESOURCES_DIR.mkdir(parents=True, exist_ok=True)
    created: list[str] = []

    def _init_icon():
        fig, ax = plt.subplots(figsize=(1.28, 1.28), dpi=100)
        fig.patch.set_alpha(0.0)
        ax.set_facecolor("none")
        ax.set_xlim(0, 100)
        ax.set_ylim(0, 100)
        ax.set_aspect("equal")
        ax.axis("off")
        ax.add_patch(patches.Circle((50, 50), 46, facecolor=NAVY_HEX, edgecolor="none"))
        return fig, ax

    def _save_icon(fig, filename: str) -> None:
        out = RESOURCES_DIR / filename
        fig.savefig(out, transparent=True, bbox_inches="tight", pad_inches=0, dpi=100)
        plt.close(fig)
        created.append(filename)

    # 1. icon_users.png (Headcount / People)
    fig, ax = _init_icon()
    ax.add_patch(patches.Circle((50, 62), 11, facecolor="white"))
    ax.add_patch(patches.Wedge((50, 32), 20, 0, 180, facecolor="white"))
    ax.add_patch(patches.Circle((29, 55), 7.5, facecolor="white", alpha=0.85))
    ax.add_patch(patches.Wedge((29, 32), 13, 0, 180, facecolor="white", alpha=0.85))
    ax.add_patch(patches.Circle((71, 55), 7.5, facecolor="white", alpha=0.85))
    ax.add_patch(patches.Wedge((71, 32), 13, 0, 180, facecolor="white", alpha=0.85))
    _save_icon(fig, "icon_users.png")

    # 2. icon_bars.png (Analytics / Salary)
    fig, ax = _init_icon()
    ax.add_patch(patches.Rectangle((27, 28), 10, 22, facecolor="white"))
    ax.add_patch(patches.Rectangle((45, 28), 10, 34, facecolor="white"))
    ax.add_patch(patches.Rectangle((63, 28), 10, 44, facecolor="white"))
    _save_icon(fig, "icon_bars.png")

    # 3. icon_dollar.png (Payroll / Cost)
    fig, ax = _init_icon()
    ax.text(50, 49, "$", color="white", fontsize=44, fontweight="bold", ha="center", va="center")
    _save_icon(fig, "icon_dollar.png")

    # 4. icon_alert.png (Attrition / Risk)
    fig, ax = _init_icon()
    tri = patches.Polygon([[50, 74], [26, 30], [74, 30]], closed=True, facecolor="none", edgecolor="white", linewidth=4.5, joinstyle="round")
    ax.add_patch(tri)
    ax.plot([50, 50], [45, 60], color="white", linewidth=4.2, solid_capstyle="round")
    ax.add_patch(patches.Circle((50, 37), 2.8, facecolor="white"))
    _save_icon(fig, "icon_alert.png")

    # 5. icon_trend.png (Growth / Retention)
    fig, ax = _init_icon()
    ax.plot([26, 42, 54, 72], [35, 50, 42, 64], color="white", linewidth=4.5, solid_capstyle="round", solid_joinstyle="round")
    ax.add_patch(patches.Polygon([[74, 67], [63, 66], [72, 56]], closed=True, facecolor="white"))
    ax.plot([24, 74], [29, 29], color="white", linewidth=2.5, alpha=0.8)
    _save_icon(fig, "icon_trend.png")

    # 6. icon_shield.png (Pay Equity / Check)
    fig, ax = _init_icon()
    shield = patches.Polygon([[50, 75], [71, 67], [68, 42], [50, 25], [32, 42], [29, 67]], closed=True, facecolor="none", edgecolor="white", linewidth=4, joinstyle="round")
    ax.add_patch(shield)
    ax.plot([40, 48, 61], [50, 42, 58], color="white", linewidth=4.2, solid_capstyle="round", solid_joinstyle="round")
    _save_icon(fig, "icon_shield.png")

    # 7. icon_clock.png (Attendance / Late)
    fig, ax = _init_icon()
    ax.add_patch(patches.Circle((50, 50), 23, facecolor="none", edgecolor="white", linewidth=4.2))
    ax.plot([50, 50, 62], [64, 50, 44], color="white", linewidth=4.0, solid_capstyle="round", solid_joinstyle="round")
    _save_icon(fig, "icon_clock.png")

    # 8. icon_target.png (Performance / Engagement)
    fig, ax = _init_icon()
    ax.add_patch(patches.Circle((50, 50), 23, facecolor="none", edgecolor="white", linewidth=3.5))
    ax.add_patch(patches.Circle((50, 50), 13, facecolor="none", edgecolor="white", linewidth=3.5))
    ax.add_patch(patches.Circle((50, 50), 5, facecolor="white"))
    _save_icon(fig, "icon_target.png")

    return created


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


def _bento_chrome(
    title: str,
    subtitle: str | None = None,
    border_color: str = "#D6E2F0",
    show_divider: bool = True,
    pad_left: float = 12.0,
    title_align: str = "left",
) -> dict:
    """Bento Grid Card container: crisp white tile, 12px radius, soft Navy elevation."""
    objs: dict = {
        "title": [
            {
                "properties": {
                    "show": _lit("true"),
                    "text": _lit(f"'{title}'"),
                    "fontFamily": _lit("'Segoe UI Semibold', wf_standard-font, helvetica, arial, sans-serif"),
                    "fontColor": {"solid": {"color": _lit("'#0A2E5C'")}},
                    "fontSize": _lit("10D"),
                    "bold": _lit("true"),
                    "alignment": _lit(f"'{title_align}'"),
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
                    "color": {"solid": {"color": _lit(f"'{border_color}'")}},
                    "radius": _lit("12D"),
                    "width": _lit("1D"),
                }
            }
        ],
        "dropShadow": [
            {
                "properties": {
                    "show": _lit("true"),
                    "color": {"solid": {"color": _lit("'#0A2E5C'")}},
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
                    "top": _lit("6D"),
                    "bottom": _lit("6D"),
                    "left": _lit(f"{int(pad_left)}D"),
                    "right": _lit("10D"),
                }
            }
        ],
    }
    if show_divider:
        objs["divider"] = [
            {
                "properties": {
                    "show": _lit("true"),
                    "color": {"solid": {"color": _lit("'#EEF3F9'")}},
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
                    "fontSize": _lit("8D"),
                    "alignment": _lit(f"'{title_align}'"),
                    "titleWrap": _lit("true"),
                }
            }
        ]
    return objs


def _make_icon_visual(
    name: str,
    x: float,
    y: float,
    size: float,
    z: int,
    icon_filename: str,
) -> dict:
    """Embed a crisp circular Navy icon PNG inside a Bento KPI tile."""
    return {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.0.0/schema.json",
        "name": name,
        "position": {"x": x, "y": y, "z": z, "width": size, "height": size, "tabOrder": z},
        "visual": {
            "visualType": "image",
            "objects": {
                "general": [
                    {
                        "properties": {
                            "imageUrl": {
                                "expr": {
                                    "ResourcePackageItem": {
                                        "PackageName": "RegisteredResources",
                                        "PackageType": 1,
                                        "ItemName": icon_filename,
                                    }
                                }
                            }
                        }
                    }
                ]
            },
            "visualContainerObjects": {
                "background": [{"properties": {"show": _lit("false")}}],
                "border": [{"properties": {"show": _lit("false")}}],
            },
        },
    }


def _make_bento_kpi(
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
    icon_filename: str,
    value_color: str = "#0A2E5C",
    border_color: str = "#D6E2F0",
    font_size: int = 21,
    icon_size: int = 44,
) -> list[dict]:
    """Return [card_visual, icon_image_visual] forming one Bento KPI Tile."""
    pad_l = icon_size + 20
    card = {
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
                            "fontSize": _lit(f"{font_size}D"),
                            "bold": _lit("true"),
                            "fontFamily": _lit("'Segoe UI Semibold', wf_standard-font, helvetica, arial, sans-serif"),
                        }
                    }
                ],
                "categoryLabels": [{"properties": {"show": _lit("false")}}],
            },
            "visualContainerObjects": _bento_chrome(
                title,
                context_subtitle,
                border_color=border_color,
                show_divider=False,
                pad_left=pad_l,
                title_align="left",
            ),
        },
    }
    icon_y = y + (h - icon_size) / 2.0
    icon = _make_icon_visual(f"{name}Ico", x + 12, icon_y, icon_size, z + 5, icon_filename)
    return [card, icon]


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
            "visualContainerObjects": _bento_chrome(
                title, border_color="#CBD5E1", show_divider=False, pad_left=8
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
    """Native Power BI ClearAllSlicers Bento action pill."""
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
                            "text": _lit("'Xóa Lọc'"),
                            "fontColor": {"solid": {"color": _lit("'#D55E00'")}},
                            "fontSize": _lit("9.5D"),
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
                            "roundEdge": _lit("12D"),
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
            "visualContainerObjects": _bento_chrome(title, subtitle),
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
    cat_display: str,
    y_entity: str,
    y_measure: str,
    y_display: str,
    title: str,
    subtitle: str,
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
                                "displayName": cat_display,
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
                                "displayName": y_display,
                            }
                        ]
                    },
                }
            },
            "objects": {
                "labels": [{"properties": {"show": _lit("true")}}],
                "legend": [{"properties": {"show": _lit("true"), "position": _lit("'RightCenter'")}}],
            },
            "visualContainerObjects": _bento_chrome(title, subtitle),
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
            "visualContainerObjects": _bento_chrome(title, subtitle),
        },
    }


def _make_header_banner(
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
                                                "fontSize": "8.5pt",
                                                "color": "#BFDBFE",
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
                            "color": {"solid": {"color": _lit(f"'{NAVY_HEX}'")}},
                        }
                    }
                ],
                "border": [
                    {
                        "properties": {
                            "show": _lit("true"),
                            "color": {"solid": {"color": _lit(f"'{NAVY_HEX}'")}},
                            "radius": _lit("14D"),
                        }
                    }
                ],
                "dropShadow": [
                    {
                        "properties": {
                            "show": _lit("true"),
                            "color": {"solid": {"color": _lit(f"'{NAVY_HEX}'")}},
                            "transparency": _lit("84D"),
                            "shadowBlur": _lit("10D"),
                            "shadowDistance": _lit("2D"),
                            "angle": _lit("90D"),
                        }
                    }
                ],
                "padding": [
                    {
                        "properties": {
                            "top": _lit("6D"),
                            "bottom": _lit("6D"),
                            "left": _lit("16D"),
                            "right": _lit("12D"),
                        }
                    }
                ],
            },
        },
    }


def _make_footer_note(name: str, text: str, y: float = 738) -> dict:
    return {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.0.0/schema.json",
        "name": name,
        "position": {"x": 16, "y": y, "z": 1900, "width": 1248, "height": 20, "tabOrder": 1900},
        "visual": {
            "visualType": "textbox",
            "objects": {
                "general": [
                    {
                        "properties": {
                            "paragraphs": [
                                {
                                    "horizontalTextAlignment": "center",
                                    "textRuns": [
                                        {
                                            "value": text,
                                            "textStyle": {"fontSize": "8.5pt", "color": "#475569"},
                                        }
                                    ],
                                }
                            ]
                        }
                    }
                ]
            },
            "visualContainerObjects": {
                "background": [{"properties": {"show": _lit("false")}}],
                "border": [{"properties": {"show": _lit("false")}}],
            },
        },
    }


def _write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def build_pbir_report() -> list[Path]:
    """Generate PBIP entry file, Bento icons, Bento Navy Theme, and 3 Vietnamese PBIR pages."""
    PBIP_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    shutil.rmtree(REPORT_DIR / "definition" / "pages", ignore_errors=True)
    icon_files = generate_bento_icons()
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

    # 4. Bento Navy-Ice Theme JSON
    theme_path = RESOURCES_DIR / "ExecutiveTheme.json"
    _write_json(
        theme_path,
        {
            "name": "BentoGridExecutiveVN",
            "dataColors": [
                "#0A2E5C",
                "#2E6BB2",
                "#7EB3E6",
                "#B8D6F4",
                "#D55E00",
                "#009E73",
                "#E69F00",
                "#64748B",
            ],
            "background": "#F4F8FC",
            "foreground": "#0F172A",
            "tableAccent": "#0A2E5C",
            "good": "#009E73",
            "neutral": "#E69F00",
            "bad": "#D55E00",
            "textClasses": {
                "title": {"fontFace": "Segoe UI Semibold", "fontSize": 10, "color": "#0A2E5C"},
                "header": {"fontFace": "Segoe UI Semibold", "fontSize": 9, "color": "#0A2E5C"},
                "label": {"fontFace": "Segoe UI", "fontSize": 8, "color": "#475569"},
                "callout": {"fontFace": "Segoe UI Semibold", "fontSize": 21, "color": "#0A2E5C"},
            },
            "visualStyles": {
                "*": {
                    "*": {
                        "background": [{"color": {"solid": {"color": "#FFFFFF"}}, "transparency": 0}],
                        "border": [{"show": True, "color": {"solid": {"color": "#D6E2F0"}}, "radius": 12}],
                    }
                },
                "page": {
                    "*": {
                        "background": [{"color": {"solid": {"color": "#F4F8FC"}}, "transparency": 0}],
                        "outspace": [{"color": {"solid": {"color": "#0A2E5C"}}, "transparency": 0}],
                    }
                },
            },
        },
    )
    created_files.append(theme_path)

    # 5. report.json registering Theme + 8 Bento Icon PNGs
    resource_items = [
        {"name": "BentoGridExecutiveVN", "path": "ExecutiveTheme.json", "type": "CustomTheme"}
    ] + [{"name": fn, "path": fn, "type": "Image"} for fn in icon_files]

    rep_path = REPORT_DIR / "definition" / "report.json"
    _write_json(
        rep_path,
        {
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/report/2.0.0/schema.json",
            "themeCollection": {
                "baseTheme": {"name": "CY24SU10", "reportVersionAtImport": "5.59", "type": "SharedResources"},
                "customTheme": {"name": "BentoGridExecutiveVN", "reportVersionAtImport": "5.59", "type": "RegisteredResources"},
            },
            "resourcePackages": [
                {
                    "name": "RegisteredResources",
                    "type": "RegisteredResources",
                    "items": resource_items,
                }
            ],
            "settings": {"useStylableVisualContainerHeader": True},
        },
    )
    created_files.append(rep_path)

    # 6. Build 3 Bento Grid Pages (1280x764):
    # Top y=12 h=56 | Row1 (4 KPIs) y=80 h=92 | Row2 (3 Charts) y=184 h=216
    # Row3 (3 Charts/Table) y=412 h=224 | Row4 (5 Mini-KPIs) y=648 h=82 | Footer y=738 h=20
    f_tbl = "fact_employee_snapshot"
    pages_spec = [
        (
            "execOverview",
            "1. Tổng Quan Bento",
            [
                _make_header_banner(
                    "hdr01", 16, 12, 608, 56, 100,
                    "BÁO CÁO PHÂN TÍCH NHÂN SỰ & RỦI RO NGHỈ VIỆC",
                    "Khối Sản Xuất & 2 Kênh Tuyển Dụng Chiếm 80% Ca Nghỉ  |  Dữ liệu chốt 28/02/2019",
                ),
                _make_slicer("slcDept1", 636, 12, 164, 56, 200, "dim_department", "department_name", "Phòng Ban", "Phòng Ban"),
                _make_slicer("slcSrc1", 812, 12, 164, 56, 300, "dim_recruitment_source", "recruitment_source", "Kênh Tuyển", "Kênh Tuyển"),
                _make_slicer("slcStat1", 988, 12, 160, 56, 400, "dim_employee", "employment_status", "Trạng Thái", "Trạng Thái"),
                _make_clear_slicers_btn("btnClear1", 1160, 12, 104, 56, 450),
                # Row 1: 4 Hero Bento KPI Cards (4 x 303px, 12px gaps)
                *_make_bento_kpi(
                    "kpiTotalHC", 16, 80, 303, 92, 500, f_tbl, "Total Historical Headcount",
                    "Tổng Nhân Sự", "TỔNG NHÂN SỰ (N)", "207 Đang làm · 104 Đã nghỉ", "icon_users.png",
                ),
                *_make_bento_kpi(
                    "kpiAttrRate", 331, 80, 303, 92, 520, f_tbl, "Overall Attrition Rate %",
                    "Tỷ Lệ Nghỉ Việc", "TỶ LỆ NGHỈ VIỆC", "KTC Wilson 95%: [28.4%–38.9%]", "icon_alert.png",
                    value_color="#D55E00", border_color="#FDBA74",
                ),
                *_make_bento_kpi(
                    "kpiActivePay", 646, 80, 303, 92, 540, f_tbl, "Active Annual Payroll (USD)",
                    "Quỹ Lương Đang Làm", "QUỸ LƯƠNG ĐANG LÀM", "68.2% trên tổng $21.47M", "icon_dollar.png",
                ),
                *_make_bento_kpi(
                    "kpiMedSal", 961, 80, 303, 92, 560, f_tbl, "Median Base Salary (USD)",
                    "Trung Vị Lương Năm", "TRUNG VỊ LƯƠNG NĂM", "IQR $16.5k · Lệch phải (3.31)", "icon_bars.png",
                ),
                # Row 2: 3-Column Bento Charts (Column | Line | Donut, 3 x 408px)
                _make_cartesian(
                    "chtHireTrend", "clusteredColumnChart", 16, 184, 408, 216, 700,
                    "dim_date", "year", "Năm Tuyển",
                    [(f_tbl, "Active Headcount", "Đang Làm"), (f_tbl, "Terminated Headcount", "Đã Nghỉ")],
                    "NHÂN SỰ ĐANG LÀM & ĐÃ NGHỈ THEO NĂM",
                    "Theo năm tuyển dụng (hire_date_sk)",
                    sort_desc_by_first_y=False,
                ),
                _make_cartesian(
                    "chtAttrLine", "lineChart", 436, 184, 408, 216, 750,
                    "dim_date", "year", "Năm Tuyển",
                    [(f_tbl, "Overall Attrition Rate %", "Tỷ Lệ Nghỉ (%)")],
                    "XU HƯỚNG TỶ LỆ NGHỈ VIỆC THEO NĂM",
                    "Nhóm tuyển sớm 55.3% vs. gần đây 13.0%",
                    sort_desc_by_first_y=False, bar_color=NAVY_HEX,
                ),
                _make_donut(
                    "chtStatusMix", 856, 184, 408, 216, 800,
                    "dim_employee", "employment_status", "Trạng Thái",
                    f_tbl, "Total Historical Headcount", "Số Nhân Sự",
                    "CƠ CẤU TRẠNG THÁI NHÂN SỰ",
                    "84.6% ca nghỉ việc là tự nguyện (88/104)",
                ),
                # Row 3: 3-Column Bento Grid (Horizontal Bar | Column | Ranked Table)
                _make_cartesian(
                    "chtSrcAttr", "clusteredBarChart", 16, 412, 408, 224, 900,
                    "dim_recruitment_source", "recruitment_source", "Kênh Tuyển",
                    [(f_tbl, "Overall Attrition Rate %", "Tỷ Lệ Nghỉ (%)")],
                    "TỶ LỆ NGHỈ THEO KÊNH TUYỂN DỤNG",
                    "Google Search (61.2%) & Div. Fair (55.2%) cao nhất",
                    bar_color=NAVY_HEX,
                ),
                _make_cartesian(
                    "chtDeptAttr", "clusteredColumnChart", 436, 412, 408, 224, 950,
                    "dim_department", "department_name", "Phòng Ban",
                    [(f_tbl, "Overall Attrition Rate %", "Tỷ Lệ Nghỉ (%)")],
                    "TỶ LỆ NGHỈ VIỆC THEO PHÒNG BAN",
                    "Production chiếm 79.8% tổng ca nghỉ (39.7%)",
                    bar_color="#2E6BB2",
                ),
                _make_table(
                    "tblTopReasons", 856, 412, 408, 224, 1000,
                    [
                        ("dim_employee", "term_reason", False, "Lý Do Nghỉ Việc"),
                        (f_tbl, "Terminated Headcount", True, "Số Ca"),
                        (f_tbl, "Terminated Salary Exposure (USD)", True, "Quỹ Lương Rời Đi"),
                    ],
                    "TOP LÝ DO NGHỈ VIỆC & CHI PHÍ",
                    "33 ca tự nguyện ('unhappy', 'more money', 'hours')",
                ),
                # Row 4: 5-Pill Bottom Bento Summary Strip (5 x 240px, 12px gaps)
                *_make_bento_kpi(
                    "kpiVolExit", 16, 648, 240, 82, 1100, f_tbl, "Voluntary Terminations",
                    "Nghỉ Tự Nguyện", "NGHỈ TỰ NGUYỆN", "28.3% tổng nhân sự", "icon_users.png",
                    font_size=18, icon_size=36,
                ),
                *_make_bento_kpi(
                    "kpiCauseExit", 268, 648, 240, 82, 1120, f_tbl, "For-Cause Terminations",
                    "Sa Thải (For Cause)", "SA THẢI (FOR CAUSE)", "5.1% tổng nhân sự", "icon_alert.png",
                    value_color="#D55E00", font_size=18, icon_size=36,
                ),
                *_make_bento_kpi(
                    "kpiRetRate", 520, 648, 240, 82, 1140, f_tbl, "Retention Rate %",
                    "Tỷ Lệ Giữ Chân", "TỶ LỆ GIỮ CHÂN", "Đang làm / Tổng nhân sự", "icon_shield.png",
                    value_color="#009E73", font_size=18, icon_size=36,
                ),
                *_make_bento_kpi(
                    "kpiAttrBench", 772, 648, 240, 82, 1160, f_tbl, "Attrition vs 25% Benchmark (pp)",
                    "Lệch Mục Tiêu 25%", "LỆCH MỤC TIÊU 25%", "So với chuẩn ngành", "icon_trend.png",
                    value_color="#D55E00", font_size=18, icon_size=36,
                ),
                *_make_bento_kpi(
                    "kpiReplExposure", 1024, 648, 240, 82, 1180, f_tbl, "Terminated Salary Exposure (USD)",
                    "Quỹ Lương Rời Đi", "QUỸ LƯƠNG RỜI ĐI", "Chi phí thay thế 50–150%", "icon_dollar.png",
                    font_size=17, icon_size=36,
                ),
                _make_footer_note(
                    "ftr01",
                    "Dashboard cung cấp góc nhìn toàn diện về nhân sự, rủi ro nghỉ việc & đòn bẩy giữ chân (Kimball Star Schema · Bùi Nhất Phong).",
                ),
            ],
        ),
        (
            "compPayEquity",
            "2. Lương & Công Bằng Bento",
            [
                _make_header_banner(
                    "hdr02", 16, 12, 608, 56, 100,
                    "PHÂN TÍCH LƯƠNG & CÔNG BẰNG THU NHẬP",
                    "Mincer HC3 OLS (Adj. R² = 0.535, Max VIF = 1.12): Không có chênh lệch giới tính",
                ),
                _make_slicer("slcRole2", 636, 12, 164, 56, 200, "dim_position", "role_family", "Nhóm Vai Trò", "Nhóm Vai Trò"),
                _make_slicer("slcSex2", 812, 12, 164, 56, 300, "dim_employee", "sex", "Giới Tính", "Giới Tính"),
                _make_slicer("slcDept2", 988, 12, 160, 56, 400, "dim_department", "department_name", "Phòng Ban", "Phòng Ban"),
                _make_clear_slicers_btn("btnClear2", 1160, 12, 104, 56, 450),
                # Row 1: 4 Hero Bento KPI Cards
                *_make_bento_kpi(
                    "kpiHistPay", 16, 80, 303, 92, 500, f_tbl, "Historical Total Payroll (USD)",
                    "Tổng Quỹ Lương", "TỔNG QUỸ LƯƠNG LỊCH SỬ", "Gini = 0.159 · Top 20% = 30.9%", "icon_dollar.png",
                ),
                *_make_bento_kpi(
                    "kpiMedSal2", 331, 80, 303, 92, 520, f_tbl, "Median Base Salary (USD)",
                    "Trung Vị Lương Năm", "TRUNG VỊ LƯƠNG NĂM", "Trung bình $69k bị kéo bởi CEO", "icon_bars.png",
                ),
                *_make_bento_kpi(
                    "kpiTermPay", 646, 80, 303, 92, 540, f_tbl, "Terminated Salary Exposure (USD)",
                    "Quỹ Lương Đã Nghỉ", "QUỸ LƯƠNG NHÓM ĐÃ NGHỈ", "Chiếm 31.8% tổng quỹ lương", "icon_alert.png",
                    value_color="#D55E00", border_color="#FDBA74",
                ),
                *_make_bento_kpi(
                    "kpiReplCost", 961, 80, 303, 92, 560, f_tbl, "Replacement Cost Mid (100% Salary USD)",
                    "Chi Phí Thay Thế", "CHI PHÍ THAY THẾ (100%)", "Biên độ 50–150%: $3.42M–$10.25M", "icon_shield.png",
                ),
                # Row 2: 3-Column Bento Charts
                _make_cartesian(
                    "chtDeptSexSal", "clusteredColumnChart", 16, 184, 408, 216, 700,
                    "dim_department", "department_name", "Phòng Ban",
                    [(f_tbl, "Median Base Salary (USD)", "Trung Vị Lương (USD)")],
                    "TRUNG VỊ LƯƠNG THEO PHÒNG BAN & GIỚI TÍNH",
                    "Chênh lệch thô -$1,287 (p=0.20) mất hết theo vai trò",
                    series=("dim_employee", "sex", "Giới Tính"),
                ),
                _make_cartesian(
                    "chtSalByYear", "lineChart", 436, 184, 408, 216, 750,
                    "dim_date", "year", "Năm Tuyển",
                    [(f_tbl, "Median Base Salary (USD)", "Trung Vị Lương (USD)")],
                    "TRUNG VỊ LƯƠNG THEO NĂM TUYỂN DỤNG",
                    "Hệ số thâm niên OLS: -0.4%/năm (p = 0.59)",
                    sort_desc_by_first_y=False, bar_color=NAVY_HEX,
                ),
                _make_donut(
                    "chtPayShare", 856, 184, 408, 216, 800,
                    "dim_employee", "is_active", "Trạng Thái Active",
                    f_tbl, "Historical Total Payroll (USD)", "Quỹ Lương (USD)",
                    "TỶ TRỌNG QUỸ LƯƠNG ACTIVE VS. ĐÃ NGHỈ",
                    "68.2% Active ($14.63M) vs 31.8% Rời đi ($6.83M)",
                ),
                # Row 3: 3-Column Bento Charts & Audit Table
                _make_cartesian(
                    "chtRoleMedSal", "clusteredBarChart", 16, 412, 408, 224, 900,
                    "dim_position", "role_family", "Nhóm Vai Trò",
                    [(f_tbl, "Median Base Salary (USD)", "Trung Vị Lương (USD)")],
                    "TRUNG VỊ LƯƠNG THEO NHÓM VAI TRÒ",
                    "Software Eng (+61.8%) & IT/Data (+58.0%) dẫn đầu",
                    bar_color=NAVY_HEX,
                ),
                _make_cartesian(
                    "chtExitPay", "clusteredBarChart", 436, 412, 408, 224, 950,
                    "dim_employee", "term_reason", "Lý Do Nghỉ",
                    [(f_tbl, "Terminated Salary Exposure (USD)", "Quỹ Lương Rời Đi")],
                    "QUỸ LƯƠNG MẤT ĐI THEO LÝ DO NGHỈ",
                    "33 ca tự nguyện kiểm soát được = $2.09M",
                    bar_color="#2E6BB2",
                ),
                _make_table(
                    "tblPayEquity", 856, 412, 408, 224, 1000,
                    [
                        ("dim_position", "role_family", False, "Vai Trò"),
                        ("dim_employee", "sex", False, "Giới"),
                        (f_tbl, "Total Historical Headcount", True, "NS"),
                        (f_tbl, "Median Base Salary (USD)", True, "Trung Vị Lương"),
                    ],
                    "KIỂM TOÁN CÔNG BẰNG LƯƠNG",
                    "Đối soát Nữ (n=176) vs Nam (n=135) theo vai trò",
                ),
                # Row 4: 5-Pill Bottom Bento Summary Strip
                *_make_bento_kpi(
                    "kpiActMedSal", 16, 648, 240, 82, 1100, f_tbl, "Active Median Salary (USD)",
                    "Trung Vị Active", "TRUNG VỊ LƯƠNG ACTIVE", "Nhóm đang làm (n=207)", "icon_bars.png",
                    font_size=18, icon_size=36,
                ),
                *_make_bento_kpi(
                    "kpiActShare", 268, 648, 240, 82, 1120, f_tbl, "Active Payroll Share %",
                    "Tỷ Trọng Active", "TỶ TRỌNG QUỸ ACTIVE", "Trên tổng quỹ lịch sử", "icon_shield.png",
                    value_color="#009E73", font_size=18, icon_size=36,
                ),
                *_make_bento_kpi(
                    "kpiTermShare", 520, 648, 240, 82, 1140, f_tbl, "Departed Payroll Share %",
                    "Tỷ Trọng Rời Đi", "TỶ TRỌNG QUỸ RỜI ĐI", "Phơi nhiễm ngân sách", "icon_alert.png",
                    value_color="#D55E00", font_size=18, icon_size=36,
                ),
                *_make_bento_kpi(
                    "kpiReplLow", 772, 648, 240, 82, 1160, f_tbl, "Replacement Cost Low (50% Salary USD)",
                    "Thay Thế Tối Thiểu", "THAY THẾ TỐI THIỂU (50%)", "Mức bảo thủ thấp nhất", "icon_dollar.png",
                    font_size=17, icon_size=36,
                ),
                *_make_bento_kpi(
                    "kpiActPay2", 1024, 648, 240, 82, 1180, f_tbl, "Active Annual Payroll (USD)",
                    "Quỹ Lương Đang Làm", "QUỸ LƯƠNG ĐANG LÀM", "Chi phí vận hành hiện tại", "icon_trend.png",
                    font_size=16, icon_size=36,
                ),
                _make_footer_note(
                    "ftr02",
                    "Kiểm toán công bằng thu nhập bằng Mincer OLS sai số vững HC3 & Bootstrap 95% CI (Bùi Nhất Phong).",
                ),
            ],
        ),
        (
            "mgrAttendanceRisk",
            "3. Quản Lý & Chuyên Cần Bento",
            [
                _make_header_banner(
                    "hdr03", 16, 12, 608, 56, 100,
                    "QUẢN LÝ, GẮN KẾT & RỦI RO CHUYÊN CẦN",
                    "3 Quản Lý Sản Xuất Vượt Ngưỡng Phễu 95%  |  Mọi đội nhóm n < 30 (luôn check Cảnh Báo)",
                ),
                _make_slicer("slcDept3", 636, 12, 164, 56, 200, "dim_department", "department_name", "Phòng Ban", "Phòng Ban"),
                _make_slicer("slcSpan3", 812, 12, 164, 56, 300, "dim_manager", "span_tier", "Quy Mô Đội", "Quy Mô Đội"),
                _make_slicer("slcPerf3", 988, 12, 160, 56, 400, "dim_employee", "performance_score", "Hiệu Suất", "Hiệu Suất"),
                _make_clear_slicers_btn("btnClear3", 1160, 12, 104, 56, 450),
                # Row 1: 4 Hero Bento KPI Cards
                *_make_bento_kpi(
                    "kpiMedEng", 16, 80, 303, 92, 500, f_tbl, "Median Engagement Score",
                    "Trung Vị Gắn Kết", "TRUNG VỊ GẮN KẾT (1–5)", "Tự nguyện 4.27 vs Sa thải 3.79", "icon_target.png",
                ),
                *_make_bento_kpi(
                    "kpiMedSat", 331, 80, 303, 92, 520, f_tbl, "Median Satisfaction Score",
                    "Trung Vị Hài Lòng", "TRUNG VỊ HÀI LÒNG (1–5)", "Active & Đã nghỉ tie 4.00 (q=0.89)", "icon_shield.png",
                ),
                *_make_bento_kpi(
                    "kpiMedAbs", 646, 80, 303, 92, 540, f_tbl, "Median Absences",
                    "Trung Vị Vắng Mặt", "TRUNG VỊ NGÀY VẮNG MẶT", "IQR 10 ngày (Nghỉ 11 vs Active 10)", "icon_clock.png",
                ),
                *_make_bento_kpi(
                    "kpiTardy", 961, 80, 303, 92, 560, f_tbl, "Tardiness Rate %",
                    "Tỷ Lệ Đi Muộn 30N", "TỶ LỆ ĐI MUỘN 30 NGÀY", "Nhân sự có days_late_last_30 > 0", "icon_alert.png",
                    value_color="#D55E00", border_color="#FDBA74",
                ),
                # Row 2: 3-Column Bento Charts
                _make_cartesian(
                    "chtPerfAttr", "clusteredColumnChart", 16, 184, 408, 216, 700,
                    "dim_employee", "performance_score", "Hiệu Suất",
                    [(f_tbl, "Active Headcount", "Đang Làm"), (f_tbl, "Terminated Headcount", "Đã Nghỉ")],
                    "81/104 CA NGHỈ THUỘC NHÓM ĐẠT CHUẨN",
                    "Chỉ 15 ca nghỉ thuộc PIP / Cần cải thiện",
                ),
                _make_cartesian(
                    "chtEngYear", "lineChart", 436, 184, 408, 216, 750,
                    "dim_date", "year", "Năm Tuyển",
                    [(f_tbl, "Median Engagement Score", "Trung Vị Gắn Kết")],
                    "XU HƯỚNG GẮN KẾT THEO NĂM TUYỂN",
                    "Điểm trung vị ổn định quanh mức 4.1–4.5",
                    sort_desc_by_first_y=False, bar_color=NAVY_HEX,
                ),
                _make_donut(
                    "chtSpanMix", 856, 184, 408, 216, 800,
                    "dim_manager", "span_tier", "Quy Mô Đội",
                    f_tbl, "Total Historical Headcount", "Tổng Nhân Sự",
                    "CƠ CẤU QUY MÔ ĐỘI NHÓM QUẢN LÝ",
                    "Phân tầng theo tổng số nhân sự báo cáo",
                ),
                # Row 3: 3-Column Bento Grid
                _make_cartesian(
                    "chtMgrAttr", "clusteredBarChart", 16, 412, 408, 224, 900,
                    "dim_manager", "manager_name", "Quản Lý",
                    [(f_tbl, "Overall Attrition Rate %", "Tỷ Lệ Nghỉ (%)")],
                    "TỶ LỆ NGHỈ VIỆC THEO QUẢN LÝ",
                    "Amy Dunn, Webster Butler (61.9%) & Kissy (54.5%)",
                    bar_color=NAVY_HEX,
                ),
                _make_cartesian(
                    "chtDeptAbs", "clusteredColumnChart", 436, 412, 408, 224, 950,
                    "dim_department", "department_name", "Phòng Ban",
                    [(f_tbl, "Median Absences", "Trung Vị Vắng Mặt")],
                    "TRUNG VỊ NGÀY VẮNG THEO PHÒNG BAN",
                    "Production & Sales dẫn đầu (11 ngày)",
                    bar_color="#2E6BB2",
                ),
                _make_table(
                    "tblMgrScorecard", 856, 412, 408, 224, 1000,
                    [
                        ("dim_manager", "manager_name", False, "Quản Lý"),
                        (f_tbl, "Total Historical Headcount", True, "NS"),
                        (f_tbl, "Overall Attrition Rate %", True, "Nghỉ %"),
                        (f_tbl, "Small Sample Warning", True, "Cảnh Báo n"),
                    ],
                    "SCORECARD QUẢN LÝ (SẴN SÀNG RLS)",
                    "Ưu tiên Stay-Interview 15% Holdout tại Production",
                ),
                # Row 4: 5-Pill Bottom Bento Summary Strip
                *_make_bento_kpi(
                    "kpiLateCnt", 16, 648, 240, 82, 1100, f_tbl, "Late-30d Employee Count",
                    "Số Người Đi Muộn", "SỐ NGƯỜI ĐI MUỘN (30N)", "days_late_last_30 > 0", "icon_clock.png",
                    font_size=18, icon_size=36,
                ),
                *_make_bento_kpi(
                    "kpiPipCnt", 268, 648, 240, 82, 1120, f_tbl, "PIP / Needs Improvement Count",
                    "Nhóm Hiệu Suất Thấp", "NHÓM PIP / CẦN CẢI THIỆN", "perf_score_num <= 2", "icon_alert.png",
                    value_color="#D55E00", font_size=18, icon_size=36,
                ),
                *_make_bento_kpi(
                    "kpiLowPerfShare", 520, 648, 240, 82, 1140, f_tbl, "Low Performance Share %",
                    "Tỷ Trọng PIP (%)", "TỶ TRỌNG HIỆU SUẤT THẤP", "Trên tổng nhân sự", "icon_bars.png",
                    font_size=18, icon_size=36,
                ),
                *_make_bento_kpi(
                    "kpiActHC3", 772, 648, 240, 82, 1160, f_tbl, "Active Headcount",
                    "Nhân Sự Đang Làm", "NHÂN SỰ ĐANG LÀM", "Đối tượng thí điểm Stay-Interview", "icon_users.png",
                    value_color="#009E73", font_size=18, icon_size=36,
                ),
                *_make_bento_kpi(
                    "kpiAttrRate3", 1024, 648, 240, 82, 1180, f_tbl, "Overall Attrition Rate %",
                    "Tỷ Lệ Nghỉ Chung", "TỶ LỆ NGHỈ VIỆC CHUNG", "Mục tiêu giảm về <= 25%", "icon_trend.png",
                    value_color="#D55E00", font_size=18, icon_size=36,
                ),
                _make_footer_note(
                    "ftr03",
                    "Bảng điểm quản lý kèm ngưỡng cảnh báo cỡ mẫu n < 30 & phân quyền Row-Level Security (Bùi Nhất Phong).",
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
                "height": 764,
                "objects": {
                    "background": [
                        {
                            "properties": {
                                "color": {"solid": {"color": _lit("'#F4F8FC'")}},
                                "transparency": _lit("0D"),
                            }
                        }
                    ],
                    "outspace": [
                        {
                            "properties": {
                                "color": {"solid": {"color": _lit(f"'{NAVY_HEX}'")}},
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
