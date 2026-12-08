"""Automated QA & Skeptical CFO Reconciliation Tests for HR Workforce Analytics.

Author: Bùi Nhất Phong (bnphongdata)
"""

from __future__ import annotations

import json
import re
from math import isclose
from pathlib import Path

import duckdb

from hr_analytics.config import BI_DIR, DUCKDB_PATH, OUTPUTS_DIR, SILVER_DIR
from hr_analytics.pipeline import build_bronze, build_gold, build_silver
from hr_analytics.stats_rigor import (
    benjamini_hochberg_fdr,
    gini_coefficient,
    kaplan_meier_curve,
    kitagawa_mix_shift,
    mad_modified_zscore,
    mann_whitney_with_effect,
    robust_summary,
    run_statistical_suite,
    wilson_ci,
)


def test_statistical_helpers_core() -> None:
    arr = [10, 12, 14, 15, 18, 20, 100]
    summ = robust_summary(arr)
    assert summ["n"] == 7.0
    assert summ["median"] == 15.0
    assert summ["mean"] > summ["median"]

    _, outliers = mad_modified_zscore(arr, threshold=3.5)
    assert bool(outliers[-1]) is True

    gini = gini_coefficient([100, 100, 100, 100])
    assert isclose(gini, 0.0, abs_tol=1e-9)

    mw = mann_whitney_with_effect([10, 11, 12, 13], [1, 2, 3, 4])
    assert mw["cliffs_delta"] == 1.0
    assert mw["effect_magnitude"] == "large"

    rate, lo, hi = wilson_ci(16, 29)
    assert 0.0 < lo < rate < hi < 1.0

    qvals, rej = benjamini_hochberg_fdr([0.001, 0.04, 0.50], alpha=0.05)
    assert bool(rej[0]) is True
    assert bool(rej[2]) is False
    assert qvals[0] <= qvals[1] <= qvals[2]

    kt = kitagawa_mix_shift([0.5, 0.5], [0.4, 0.2], [0.2, 0.8], [0.4, 0.2])
    assert isclose(kt["pure_rate_effect"], 0.0, abs_tol=1e-9)
    assert isclose(kt["total_change"], kt["pure_rate_effect"] + kt["mix_shift_effect"], abs_tol=1e-9)

    km = kaplan_meier_curve([1.0, 2.0, 3.0, 4.0], [1, 0, 1, 0])
    assert isclose(float(km["survival"].iloc[-1]), 0.375, abs_tol=1e-9)


def test_end_to_end_pipeline_and_cfo_reconciliation() -> None:
    bronze = build_bronze()
    silver, audit = build_silver(bronze)
    gate = build_gold(silver)
    stats = run_statistical_suite()

    # Silver PII & Hygiene checks
    assert "Employee_Name" not in silver.columns
    assert "DOB" not in silver.columns
    assert "Zip" not in silver.columns
    assert set(silver["Sex"].unique()) == {"F", "M"}
    assert set(silver["HispanicLatino"].unique()) == {"No", "Yes"}
    assert silver["canonical_manager_id"].isna().sum() == 0
    assert silver["birth_year"].between(1950, 1995).all()
    assert audit["negative_tenure_rows"] == 0

    # Gold Star Schema checks
    assert gate["gold_row_count"] == 311
    assert gate["gold_terminated_count"] == 104
    assert isclose(gate["gold_payroll_usd"], 21465433.0, abs_tol=1e-2)
    assert all(v == 0 for v in gate["pk_duplicates"].values())
    assert all(v == 0 for v in gate["orphan_fks"].values())

    con = duckdb.connect(str(DUCKDB_PATH), read_only=True)
    active_cnt, term_cnt, vol_cnt, cause_cnt = con.execute("""
        SELECT
            SUM(CASE WHEN NOT is_terminated THEN 1 ELSE 0 END),
            SUM(CASE WHEN is_terminated THEN 1 ELSE 0 END),
            SUM(CASE WHEN is_voluntary_term THEN 1 ELSE 0 END),
            SUM(CASE WHEN is_cause_term THEN 1 ELSE 0 END)
        FROM fact_employee_snapshot
    """).fetchone()
    con.close()

    assert active_cnt == 207
    assert term_cnt == 104
    assert vol_cnt + cause_cnt == term_cnt

    # CFO / Statistical JSON Reconciliation
    k = stats["kpis"]
    assert isclose(k["active_payroll_usd"] + k["terminated_salary_exposure_usd"], k["total_payroll_usd"], abs_tol=1e-2)
    assert sum(r["n"] for r in stats["department_attrition"]) == 311
    assert sum(r["terminated"] for r in stats["department_attrition"]) == 104
    assert sum(r["n"] for r in stats["recruitment_source_attrition"]) == 311
    assert sum(r["count"] for r in stats["termination_reasons"]) == 104
    assert stats["pay_equity"]["mincer_max_vif"] < 5.0

    kt = stats["kitagawa_mix_shift"]
    assert isclose(kt["total_change"], kt["pure_rate_effect"] + kt["mix_shift_effect"], abs_tol=1e-9)
    assert (SILVER_DIR / "hr_clean.parquet").exists()
    assert json.loads((OUTPUTS_DIR / "data_quality_audit.json").read_text(encoding="utf-8"))["raw_row_count"] == 311


def test_powerbi_pbip_tmdl_and_pbir_integrity() -> None:
    pbip_dir = BI_DIR / "powerbi_project"
    tmdl_dir = pbip_dir / "HR_Workforce_Analytics.SemanticModel" / "definition"
    report_dir = pbip_dir / "HR_Workforce_Analytics.Report"

    assert (pbip_dir / "HR_Workforce_Analytics.pbip").exists()
    assert (pbip_dir / "HR_Workforce_Analytics.SemanticModel" / "definition.pbism").exists()
    assert (report_dir / "definition.pbir").exists()

    entities: dict[str, dict[str, set[str]]] = {}
    for p in (tmdl_dir / "tables").glob("*.tmdl"):
        txt = p.read_text(encoding="utf-8")
        cols = {
            c.strip().strip("'")
            for c in re.findall(r"^\tcolumn\s+([^\r\n]+)", txt, re.M)
        }
        msrs = {
            m.strip().strip("'")
            for m in re.findall(r"^\tmeasure\s+'?([^\r\n'=]+?)'?\s*=", txt, re.M)
        }
        entities[p.stem] = {"cols": cols, "msrs": msrs}

    assert len(entities) == 7
    assert len(entities["fact_employee_snapshot"]["msrs"]) == 25

    checked = 0
    for vp in report_dir.rglob("visual.json"):
        doc = json.loads(vp.read_text(encoding="utf-8"))
        qs = doc.get("visual", {}).get("query", {}).get("queryState", {})
        for rdef in qs.values():
            for proj in rdef.get("projections", []):
                fld = proj["field"]
                if "Column" in fld:
                    ent = fld["Column"]["Expression"]["SourceRef"]["Entity"]
                    prop = fld["Column"]["Property"]
                    assert ent in entities and prop in entities[ent]["cols"], f"Missing column {ent}.{prop}"
                    checked += 1
                elif "Measure" in fld:
                    ent = fld["Measure"]["Expression"]["SourceRef"]["Entity"]
                    prop = fld["Measure"]["Property"]
                    assert ent in entities and prop in entities[ent]["msrs"], f"Missing measure {ent}.{prop}"
                    checked += 1

    assert checked >= 30
    assert isinstance(Path(pbip_dir), Path)

