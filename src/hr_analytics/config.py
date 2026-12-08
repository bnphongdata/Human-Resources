"""Project paths, snapshot constants, and PII hashing configuration.

Author: Bùi Nhất Phong
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_CSV_PATH = PROJECT_ROOT / "HRDataset_v14.csv"

DATA_DIR = PROJECT_ROOT / "data"
BRONZE_DIR = DATA_DIR / "bronze"
SILVER_DIR = DATA_DIR / "silver"
GOLD_DIR = DATA_DIR / "gold"
DUCKDB_PATH = GOLD_DIR / "hr_warehouse.duckdb"

DOCS_DIR = PROJECT_ROOT / "docs"
BI_DIR = PROJECT_ROOT / "bi"
REPORTS_DIR = PROJECT_ROOT / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"
OUTPUTS_DIR = REPORTS_DIR / "outputs"

# Snapshot cutoff right on max(LastPerformanceReview_Date) = 2019-02-28
SNAPSHOT_DATE = date(2019, 2, 28)
PII_HASH_SALT = "hr_v14_bnphongdata_2026_salt"

# Okabe-Ito / Executive Navy-Slate-Amber-Crimson colorblind-safe palette
PALETTE = {
    "navy": "#1B365D",
    "teal": "#0072B2",
    "amber": "#E69F00",
    "crimson": "#D55E00",
    "green": "#009E73",
    "slate": "#64748B",
    "light_gray": "#E2E8F0",
    "purple": "#CC79A7",
}
