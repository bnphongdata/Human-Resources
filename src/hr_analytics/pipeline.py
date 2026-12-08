"""Medallion ETL Pipeline (Bronze -> Silver -> Gold Kimball Star Schema) in DuckDB & Polars.

Author: Bùi Nhất Phong (bnphongdata)
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, date, datetime
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import polars as pl

from hr_analytics.config import (
    BRONZE_DIR,
    DOCS_DIR,
    DUCKDB_PATH,
    GOLD_DIR,
    OUTPUTS_DIR,
    PII_HASH_SALT,
    RAW_CSV_PATH,
    SILVER_DIR,
    SNAPSHOT_DATE,
)


def _hash_pii(value: str, salt: str = PII_HASH_SALT) -> str:
    """Return a salted SHA-256 16-char digest for PII masking."""
    return hashlib.sha256(f"{salt}:{value}".encode()).hexdigest()[:16]


def _parse_dob_two_digit(dob_str: str) -> date:
    """Parse MM/DD/YY avoiding 2051-2068 pivot bugs (YY >= 30 -> 19xx)."""
    month, day, yy = (int(part) for part in dob_str.strip().split("/"))
    year = (1900 + yy) if yy >= 30 else (2000 + yy)
    return date(year, month, day)


def _classify_role_family(position: str) -> str:
    """Map granular position titles into analytical role families."""
    p = position.strip()
    if "Production Technician" in p:
        return "Production Technician"
    if "Production Manager" in p or "Director of Operations" in p:
        return "Operations & Prod Mgmt"
    if "Sales" in p:
        return "Sales"
    if "Software" in p:
        return "Software Engineering"
    if any(k in p for k in ("IT", "Data", "BI", "DBA", "Database", "Network", "Enterprise", "CIO")):
        return "IT & Data"
    if "President" in p or "CEO" in p:
        return "Executive"
    return "Admin & Finance"


def _age_band(age: float) -> str:
    if age < 30:
        return "<30"
    if age < 40:
        return "30-39"
    if age < 50:
        return "40-49"
    return "50+"


def build_bronze(raw_path: Path = RAW_CSV_PATH) -> pl.DataFrame:
    """Ingest raw CSV into immutable Bronze Parquet with audit metadata."""
    BRONZE_DIR.mkdir(parents=True, exist_ok=True)
    df_pd = pd.read_csv(raw_path, encoding="utf-8-sig")
    batch_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    df_pd["_ingested_at"] = datetime.now(UTC).isoformat()
    df_pd["_source_file"] = raw_path.name
    df_pd["_batch_id"] = batch_id

    df_pl = pl.from_pandas(df_pd)
    df_pl.write_parquet(BRONZE_DIR / "hr_raw.parquet", compression="zstd")
    return df_pl


def build_silver(bronze_df: pl.DataFrame | None = None) -> tuple[pd.DataFrame, dict]:
    """Clean, canonicalize IDs, mask PII, and log every transformation & anomaly."""
    SILVER_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

    if bronze_df is None:
        bronze_df = pl.read_parquet(BRONZE_DIR / "hr_raw.parquet")

    raw_pd = bronze_df.to_pandas()
    df = raw_pd.copy()

    # 1. Trim whitespace across all string columns
    str_cols = df.select_dtypes(include=["object", "string"]).columns.tolist()
    trailing_ws_counts: dict[str, int] = {}
    for col in str_cols:
        if col.startswith("_"):
            continue
        non_null = df[col].dropna().astype(str)
        ws_diff = int((non_null != non_null.str.strip()).sum())
        if ws_diff > 0:
            trailing_ws_counts[col] = ws_diff
        df[col] = df[col].apply(lambda x: x.strip() if isinstance(x, str) else x)

    # 2. Standardize casing on HispanicLatino
    hl_before = df["HispanicLatino"].value_counts().to_dict()
    df["HispanicLatino"] = df["HispanicLatino"].str.strip().str.title()
    hl_after = df["HispanicLatino"].value_counts().to_dict()

    # 3. Parse Dates explicitly (preventing 2-digit DOB century pivot bug)
    dob_dates = df["DOB"].apply(_parse_dob_two_digit)
    hire_dates = pd.to_datetime(df["DateofHire"], format="%m/%d/%Y").dt.date
    term_dates = pd.to_datetime(df["DateofTermination"], format="%m/%d/%Y", errors="coerce").dt.date
    review_dates = pd.to_datetime(df["LastPerformanceReview_Date"], format="%m/%d/%Y").dt.date

    df["dob_date"] = dob_dates
    df["hire_date"] = hire_dates
    df["termination_date"] = term_dates
    df["last_review_date"] = review_dates

    # 4. Canonicalize IDs & log mismatches
    # 4a. ManagerID: fill Webster Butler (8 nulls) & unify multi-ID managers deterministically
    null_mgr_id_count = int(df["ManagerID"].isna().sum())
    mgr_canonical_map = (
        df.dropna(subset=["ManagerID"])
        .groupby("ManagerName")["ManagerID"]
        .min()
        .astype(int)
        .to_dict()
    )
    df["raw_manager_id"] = df["ManagerID"]
    df["canonical_manager_id"] = df["ManagerName"].map(mgr_canonical_map).astype(int)

    # 4b. DeptID mismatch check
    dept_canonical_map = {
        "Admin Offices": 1,
        "Executive Office": 2,
        "IT/IS": 3,
        "Software Engineering": 4,
        "Production": 5,
        "Sales": 6,
    }
    df["canonical_dept_id"] = df["Department"].map(dept_canonical_map).astype(int)
    df["has_dept_id_mismatch"] = df["DeptID"] != df["canonical_dept_id"]

    # 4c. PerfScoreID mismatch check
    perf_canonical_map = {
        "PIP": 1,
        "Needs Improvement": 2,
        "Fully Meets": 3,
        "Exceeds": 4,
    }
    df["canonical_perf_score_id"] = df["PerformanceScore"].map(perf_canonical_map).astype(int)
    df["has_perf_id_mismatch"] = df["PerfScoreID"] != df["canonical_perf_score_id"]

    # 4d. EmpStatusID mismatch check
    status_canonical_map = {
        "Active": 1,
        "Terminated for Cause": 4,
        "Voluntarily Terminated": 5,
    }
    df["canonical_emp_status_id"] = df["EmploymentStatus"].map(status_canonical_map).astype(int)
    df["has_status_id_mismatch"] = (df["Termd"] == 1) & (df["EmpStatusID"] == 1)

    # 4e. Canonical Position ID (clean 1-to-1 with trimmed Position title)
    unique_positions = sorted(df["Position"].unique())
    pos_canonical_map = {pos: idx + 1 for idx, pos in enumerate(unique_positions)}
    df["canonical_position_id"] = df["Position"].map(pos_canonical_map).astype(int)
    df["role_family"] = df["Position"].apply(_classify_role_family)

    # 5. PII Masking & Quasi-Identifier Generalization
    df["employee_name_hash"] = df["Employee_Name"].astype(str).apply(_hash_pii)
    df["birth_year"] = df["dob_date"].apply(lambda d: d.year)
    df["age_at_snapshot"] = df["dob_date"].apply(
        lambda d: round((SNAPSHOT_DATE - d).days / 365.25, 2)
    )
    df["age_band"] = df["age_at_snapshot"].apply(_age_band)
    df["zip_3"] = df["Zip"].astype(str).str.zfill(5).str[:3]

    # 6. Derived Workforce & Survival Metrics
    df["end_date"] = df["termination_date"].apply(
        lambda d: d if pd.notna(d) and d is not None else SNAPSHOT_DATE
    )
    df["tenure_days"] = [
        (end - start).days for start, end in zip(df["hire_date"], df["end_date"], strict=True)
    ]
    df["tenure_years"] = (df["tenure_days"] / 365.25).round(3)
    df["hire_year"] = df["hire_date"].apply(lambda d: d.year)
    df["hire_cohort"] = np.where(df["hire_year"] <= 2012, "2006-2012 (Early)", "2013-2018 (Recent)")
    df["is_terminated"] = df["Termd"] == 1
    df["is_voluntary_term"] = df["EmploymentStatus"] == "Voluntarily Terminated"
    df["is_cause_term"] = df["EmploymentStatus"] == "Terminated for Cause"
    df["is_active"] = df["Termd"] == 0
    df["is_diversity_job_fair"] = df["FromDiversityJobFairID"] == 1

    # Salary MAD outlier flag
    sal = df["Salary"].to_numpy(dtype=float)
    med_sal = float(np.median(sal))
    mad_sal = float(np.median(np.abs(sal - med_sal)))
    mod_z = 0.6745 * (sal - med_sal) / mad_sal if mad_sal > 0 else np.zeros_like(sal)
    df["salary_mod_z"] = np.round(mod_z, 3)
    df["is_salary_mad_outlier"] = np.abs(mod_z) > 3.5

    # Drop direct PII columns before saving Silver
    silver_df = df.drop(columns=["Employee_Name", "DOB", "Zip", "dob_date"])
    silver_df.to_parquet(SILVER_DIR / "hr_clean.parquet", index=False)

    audit = {
        "raw_row_count": int(len(raw_pd)),
        "silver_row_count": int(len(silver_df)),
        "exact_duplicate_rows": int(raw_pd.duplicated().sum()),
        "unique_emp_ids": int(raw_pd["EmpID"].nunique()),
        "snapshot_date": SNAPSHOT_DATE.isoformat(),
        "date_bounds": {
            "hire_min": min(hire_dates).isoformat(),
            "hire_max": max(hire_dates).isoformat(),
            "term_min": min(d for d in term_dates if pd.notna(d)).isoformat(),
            "term_max": max(d for d in term_dates if pd.notna(d)).isoformat(),
            "last_review_min": min(review_dates).isoformat(),
            "last_review_max": max(review_dates).isoformat(),
        },
        "trailing_whitespace_fixed": trailing_ws_counts,
        "hispanic_latino_before": hl_before,
        "hispanic_latino_after": hl_after,
        "null_manager_id_imputed": null_mgr_id_count,
        "dept_id_mismatches": int(df["has_dept_id_mismatch"].sum()),
        "perf_id_mismatches": int(df["has_perf_id_mismatch"].sum()),
        "status_id_mismatches": int(df["has_status_id_mismatch"].sum()),
        "negative_tenure_rows": int((df["tenure_days"] < 0).sum()),
        "salary_mad_outliers": int(df["is_salary_mad_outlier"].sum()),
        "salary_total_raw_usd": int(raw_pd["Salary"].sum()),
        "salary_total_silver_usd": int(silver_df["Salary"].sum()),
        "terminated_count_raw": int(raw_pd["Termd"].sum()),
        "terminated_count_silver": int(silver_df["is_terminated"].sum()),
        "pii_actions": [
            "Employee_Name hashed to 16-char salted SHA-256 (employee_name_hash) and dropped",
            "DOB parsed with explicit century rule (YY>=30 -> 19xx), generalized to birth_year + age_band, and dropped",
            "Zip zero-padded to 5 digits, generalized to zip_3 prefix, and exact Zip dropped",
        ],
    }
    (OUTPUTS_DIR / "data_quality_audit.json").write_text(
        json.dumps(audit, indent=2), encoding="utf-8"
    )
    return silver_df, audit


def build_gold(silver_df: pd.DataFrame | None = None) -> dict:
    """Build Kimball Star Schema in DuckDB + ZSTD Parquet and enforce Quality Gates."""
    GOLD_DIR.mkdir(parents=True, exist_ok=True)
    DOCS_DIR.mkdir(parents=True, exist_ok=True)

    if silver_df is None:
        silver_df = pd.read_parquet(SILVER_DIR / "hr_clean.parquet")

    if DUCKDB_PATH.exists():
        DUCKDB_PATH.unlink()

    con = duckdb.connect(str(DUCKDB_PATH))
    con.register("stg_silver", silver_df)

    # 1. dim_date (contiguous calendar 2006-01-01 to 2019-03-01 + -1 Unknown row)
    con.execute("""
        CREATE OR REPLACE TABLE dim_date AS
        SELECT
            -1 AS date_sk,
            DATE '1900-01-01' AS full_date,
            1900 AS year,
            1 AS quarter,
            1 AS month_num,
            'Unk' AS month_name,
            'Unknown / Active' AS year_month,
            1 AS day_of_week,
            FALSE AS is_weekend
        UNION ALL
        SELECT
            CAST(strftime(d, '%Y%m%d') AS INT) AS date_sk,
            d::DATE AS full_date,
            EXTRACT('year' FROM d)::INT AS year,
            EXTRACT('quarter' FROM d)::INT AS quarter,
            EXTRACT('month' FROM d)::INT AS month_num,
            strftime(d, '%b') AS month_name,
            strftime(d, '%Y-%m') AS year_month,
            EXTRACT('isodow' FROM d)::INT AS day_of_week,
            (EXTRACT('isodow' FROM d) IN (6, 7)) AS is_weekend
        FROM generate_series(DATE '2006-01-01', DATE '2019-03-01', INTERVAL '1 day') AS t(d);
    """)

    # 2. dim_department (Type 1 standardized + -1 Unknown)
    con.execute("""
        CREATE OR REPLACE TABLE dim_department AS
        SELECT -1 AS dept_sk, -1 AS dept_id, 'Unknown' AS department_name
        UNION ALL
        SELECT
            canonical_dept_id AS dept_sk,
            canonical_dept_id AS dept_id,
            Department AS department_name
        FROM (
            SELECT DISTINCT canonical_dept_id, Department
            FROM stg_silver
        )
        ORDER BY dept_sk;
    """)

    # 3. dim_position (Type 1 standardized + -1 Unknown)
    con.execute("""
        CREATE OR REPLACE TABLE dim_position AS
        SELECT -1 AS position_sk, -1 AS position_id, 'Unknown' AS position_title, 'Unknown' AS role_family
        UNION ALL
        SELECT
            canonical_position_id AS position_sk,
            canonical_position_id AS position_id,
            Position AS position_title,
            role_family
        FROM (
            SELECT DISTINCT canonical_position_id, Position, role_family
            FROM stg_silver
        )
        ORDER BY position_sk;
    """)

    # 4. dim_manager (Type 1 + span of control tier + -1 Unknown)
    con.execute("""
        CREATE OR REPLACE TABLE dim_manager AS
        SELECT
            -1 AS manager_sk,
            -1 AS manager_id,
            'Unknown' AS manager_name,
            0 AS team_headcount,
            'Unknown' AS span_tier
        UNION ALL
        SELECT
            canonical_manager_id AS manager_sk,
            canonical_manager_id AS manager_id,
            ManagerName AS manager_name,
            COUNT(*)::INT AS team_headcount,
            CASE
                WHEN COUNT(*) >= 20 THEN 'Large (>=20)'
                WHEN COUNT(*) >= 10 THEN 'Medium (10-19)'
                ELSE 'Small (<10)'
            END AS span_tier
        FROM stg_silver
        GROUP BY canonical_manager_id, ManagerName
        ORDER BY manager_sk;
    """)

    # 5. dim_recruitment_source (-1 Unknown)
    con.execute("""
        CREATE OR REPLACE TABLE dim_recruitment_source AS
        SELECT -1 AS source_sk, 'Unknown' AS recruitment_source, FALSE AS is_diversity_job_fair
        UNION ALL
        SELECT
            ROW_NUMBER() OVER (ORDER BY RecruitmentSource)::INT AS source_sk,
            RecruitmentSource AS recruitment_source,
            BOOL_OR(is_diversity_job_fair) AS is_diversity_job_fair
        FROM stg_silver
        GROUP BY RecruitmentSource
        ORDER BY source_sk;
    """)

    # 6. dim_employee (Conformed Employee attributes, PII masked, SCD metadata + -1 Unknown)
    con.execute("""
        CREATE OR REPLACE TABLE dim_employee AS
        SELECT
            -1 AS employee_sk,
            -1 AS emp_id,
            '0000000000000000' AS employee_name_hash,
            'U' AS sex,
            'Unknown' AS marital_desc,
            'Unknown' AS citizen_desc,
            'Unknown' AS hispanic_latino,
            'Unknown' AS race_desc,
            'UN' AS state,
            '000' AS zip_3,
            1900 AS birth_year,
            'Unknown' AS age_band,
            0.0::DOUBLE AS age_at_snapshot,
            'Unknown' AS employment_status,
            'Unknown' AS performance_score,
            'Unknown' AS term_reason,
            FALSE AS is_active,
            'Unknown' AS hire_cohort,
            DATE '1900-01-01' AS effective_from,
            DATE '9999-12-31' AS effective_to,
            TRUE AS is_current
        UNION ALL
        SELECT
            ROW_NUMBER() OVER (ORDER BY EmpID)::INT AS employee_sk,
            EmpID::INT AS emp_id,
            employee_name_hash,
            Sex AS sex,
            MaritalDesc AS marital_desc,
            CitizenDesc AS citizen_desc,
            HispanicLatino AS hispanic_latino,
            RaceDesc AS race_desc,
            State AS state,
            zip_3,
            birth_year::INT AS birth_year,
            age_band,
            age_at_snapshot::DOUBLE AS age_at_snapshot,
            EmploymentStatus AS employment_status,
            PerformanceScore AS performance_score,
            TermReason AS term_reason,
            is_active,
            hire_cohort,
            hire_date::DATE AS effective_from,
            COALESCE(termination_date::DATE, DATE '9999-12-31') AS effective_to,
            is_active AS is_current
        FROM stg_silver
        ORDER BY employee_sk;
    """)

    # 7. fact_employee_snapshot (Grain: 1 row = 1 employee at snapshot 2019-02-28)
    con.execute("""
        CREATE OR REPLACE TABLE fact_employee_snapshot AS
        SELECT
            COALESCE(e.employee_sk, -1) AS employee_sk,
            COALESCE(d.dept_sk, -1) AS dept_sk,
            COALESCE(p.position_sk, -1) AS position_sk,
            COALESCE(m.manager_sk, -1) AS manager_sk,
            COALESCE(r.source_sk, -1) AS source_sk,
            CAST(strftime(s.hire_date::DATE, '%Y%m%d') AS INT) AS hire_date_sk,
            CASE
                WHEN s.termination_date IS NULL THEN -1
                ELSE CAST(strftime(s.termination_date::DATE, '%Y%m%d') AS INT)
            END AS termination_date_sk,
            CAST(strftime(s.last_review_date::DATE, '%Y%m%d') AS INT) AS last_review_date_sk,
            s.EmpID::INT AS emp_id,
            s.Salary::DOUBLE AS salary_usd,
            s.EngagementSurvey::DOUBLE AS engagement_survey,
            s.EmpSatisfaction::INT AS emp_satisfaction,
            s.SpecialProjectsCount::INT AS special_projects_count,
            s.DaysLateLast30::INT AS days_late_last_30,
            s.Absences::INT AS absences,
            s.tenure_days::INT AS tenure_days,
            s.tenure_years::DOUBLE AS tenure_years,
            s.canonical_perf_score_id::INT AS perf_score_num,
            s.is_terminated::BOOLEAN AS is_terminated,
            s.is_voluntary_term::BOOLEAN AS is_voluntary_term,
            s.is_cause_term::BOOLEAN AS is_cause_term,
            s.is_salary_mad_outlier::BOOLEAN AS is_salary_mad_outlier
        FROM stg_silver s
        LEFT JOIN dim_employee e ON s.EmpID = e.emp_id
        LEFT JOIN dim_department d ON s.canonical_dept_id = d.dept_id
        LEFT JOIN dim_position p ON s.canonical_position_id = p.position_id
        LEFT JOIN dim_manager m ON s.canonical_manager_id = m.manager_id
        LEFT JOIN dim_recruitment_source r ON s.RecruitmentSource = r.recruitment_source;
    """)

    # Export Gold tables to ZSTD Parquet
    gold_tables = [
        "dim_date",
        "dim_department",
        "dim_position",
        "dim_manager",
        "dim_recruitment_source",
        "dim_employee",
        "fact_employee_snapshot",
    ]
    for tbl in gold_tables:
        con.execute(f"COPY {tbl} TO '{(GOLD_DIR / f'{tbl}.parquet').as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD);")

    # 8. Data Quality Gates
    pk_checks = {
        "dim_date": con.execute("SELECT COUNT(*) - COUNT(DISTINCT date_sk) FROM dim_date").fetchone()[0],
        "dim_department": con.execute("SELECT COUNT(*) - COUNT(DISTINCT dept_sk) FROM dim_department").fetchone()[0],
        "dim_position": con.execute("SELECT COUNT(*) - COUNT(DISTINCT position_sk) FROM dim_position").fetchone()[0],
        "dim_manager": con.execute("SELECT COUNT(*) - COUNT(DISTINCT manager_sk) FROM dim_manager").fetchone()[0],
        "dim_recruitment_source": con.execute("SELECT COUNT(*) - COUNT(DISTINCT source_sk) FROM dim_recruitment_source").fetchone()[0],
        "dim_employee": con.execute("SELECT COUNT(*) - COUNT(DISTINCT employee_sk) FROM dim_employee").fetchone()[0],
        "fact_employee_snapshot": con.execute("SELECT COUNT(*) - COUNT(DISTINCT emp_id) FROM fact_employee_snapshot").fetchone()[0],
    }

    orphan_checks = {
        "employee_sk": con.execute("SELECT COUNT(*) FROM fact_employee_snapshot f LEFT JOIN dim_employee d ON f.employee_sk = d.employee_sk WHERE d.employee_sk IS NULL").fetchone()[0],
        "dept_sk": con.execute("SELECT COUNT(*) FROM fact_employee_snapshot f LEFT JOIN dim_department d ON f.dept_sk = d.dept_sk WHERE d.dept_sk IS NULL").fetchone()[0],
        "position_sk": con.execute("SELECT COUNT(*) FROM fact_employee_snapshot f LEFT JOIN dim_position d ON f.position_sk = d.position_sk WHERE d.position_sk IS NULL").fetchone()[0],
        "manager_sk": con.execute("SELECT COUNT(*) FROM fact_employee_snapshot f LEFT JOIN dim_manager d ON f.manager_sk = d.manager_sk WHERE d.manager_sk IS NULL").fetchone()[0],
        "source_sk": con.execute("SELECT COUNT(*) FROM fact_employee_snapshot f LEFT JOIN dim_recruitment_source d ON f.source_sk = d.source_sk WHERE d.source_sk IS NULL").fetchone()[0],
        "hire_date_sk": con.execute("SELECT COUNT(*) FROM fact_employee_snapshot f LEFT JOIN dim_date d ON f.hire_date_sk = d.date_sk WHERE d.date_sk IS NULL").fetchone()[0],
        "termination_date_sk": con.execute("SELECT COUNT(*) FROM fact_employee_snapshot f LEFT JOIN dim_date d ON f.termination_date_sk = d.date_sk WHERE d.date_sk IS NULL").fetchone()[0],
        "last_review_date_sk": con.execute("SELECT COUNT(*) FROM fact_employee_snapshot f LEFT JOIN dim_date d ON f.last_review_date_sk = d.date_sk WHERE d.date_sk IS NULL").fetchone()[0],
    }

    gold_rows, gold_salary, gold_termd = con.execute(
        "SELECT COUNT(*), SUM(salary_usd), SUM(CASE WHEN is_terminated THEN 1 ELSE 0 END) FROM fact_employee_snapshot"
    ).fetchone()

    assert all(v == 0 for v in pk_checks.values()), f"PK uniqueness failed: {pk_checks}"
    assert all(v == 0 for v in orphan_checks.values()), f"Orphan FK failed: {orphan_checks}"
    assert gold_rows == len(silver_df), "Row count mismatch between Silver and Gold"
    assert abs(gold_salary - float(silver_df["Salary"].sum())) < 1e-2, "Payroll reconciliation failed"
    assert gold_termd == int(silver_df["is_terminated"].sum()), "Terminated count mismatch"

    # 9. Auto-generate Data Dictionary from DuckDB metadata
    _generate_data_dictionary(con, gold_tables)
    con.close()

    return {
        "pk_duplicates": pk_checks,
        "orphan_fks": orphan_checks,
        "gold_row_count": int(gold_rows),
        "gold_payroll_usd": float(gold_salary),
        "gold_terminated_count": int(gold_termd),
    }


def _generate_data_dictionary(con: duckdb.DuckDBPyConnection, tables: list[str]) -> None:
    """Auto-generate docs/data_dictionary.md from DuckDB Gold schema."""
    definitions = {
        "date_sk": ("Surrogate key (`YYYYMMDD`, `-1` for Active/N/A)", "Static"),
        "full_date": ("Calendar date (`1900-01-01` for `-1` sentinel)", "Static"),
        "dept_sk": ("Department surrogate key (`-1` Unknown)", "Type 1"),
        "dept_id": ("Canonical department ID (1–6)", "Type 1"),
        "department_name": ("Standardized department name (whitespace trimmed)", "Type 1"),
        "position_sk": ("Position surrogate key (`-1` Unknown)", "Type 1"),
        "position_id": ("Canonical 1-to-1 position ID", "Type 1"),
        "position_title": ("Standardized job title", "Type 1"),
        "role_family": ("Analytical role grouping for pay equity controls", "Type 1"),
        "manager_sk": ("Manager surrogate key (`-1` Unknown)", "Type 1"),
        "manager_id": ("Canonical manager ID (Webster Butler nulls imputed to 39)", "Type 1"),
        "manager_name": ("Manager full name", "Type 1"),
        "team_headcount": ("Total employees historically reporting to manager", "Snapshot"),
        "span_tier": ("Manager span of control tier (Small/Medium/Large)", "Snapshot"),
        "source_sk": ("Recruitment source surrogate key (`-1` Unknown)", "Type 1"),
        "recruitment_source": ("Hiring channel name", "Type 1"),
        "is_diversity_job_fair": ("TRUE if hired via Diversity Job Fair", "Type 1"),
        "employee_sk": ("Employee surrogate key (`-1` Unknown)", "Type 2 Ready"),
        "emp_id": ("Natural employee identifier (`EmpID`)", "Key"),
        "employee_name_hash": ("16-char salted SHA-256 hash of Employee_Name (PII masked)", "Type 1"),
        "sex": ("Standardized sex (`F` / `M`, trailing whitespace removed)", "Type 1"),
        "age_band": ("Generalized age bracket at 2019-02-28 snapshot", "Snapshot"),
        "zip_3": ("3-digit US ZIP prefix (generalized quasi-identifier)", "Type 1"),
        "salary_usd": ("Annual base salary in USD", "Measure"),
        "engagement_survey": ("Latest engagement survey score (1.0–5.0)", "Measure"),
        "emp_satisfaction": ("Employee satisfaction rating (1–5 ordinal)", "Measure"),
        "special_projects_count": ("Count of special projects assigned in past 6 months", "Measure"),
        "days_late_last_30": ("Number of days late in the last 30 days", "Measure"),
        "absences": ("Cumulative absences count", "Measure"),
        "tenure_days": ("Days from hire date to termination date or 2019-02-28 snapshot", "Measure"),
        "tenure_years": ("Tenure in years (`tenure_days / 365.25`)", "Measure"),
        "perf_score_num": ("Canonical performance rating (1=PIP to 4=Exceeds)", "Measure"),
        "is_terminated": ("TRUE if terminated (`Voluntarily` or `For Cause`)", "Flag"),
        "is_voluntary_term": ("TRUE if Voluntarily Terminated", "Flag"),
        "is_cause_term": ("TRUE if Terminated for Cause", "Flag"),
        "is_salary_mad_outlier": ("TRUE if Salary Modified Z-Score (MAD) > 3.5", "Flag"),
    }

    lines = [
        "# Gold Layer Data Dictionary (`hr_warehouse.duckdb`)",
        "",
        "**Author:** Bùi Nhất Phong (`bnphongdata`)  ",
        f"**Snapshot Cutoff:** `{SNAPSHOT_DATE.isoformat()}`  ",
        "**Star Schema Grain (`fact_employee_snapshot`):** `1 row = 1 unique employee (EmpID) at snapshot date 2019-02-28`.",
        "",
    ]

    for tbl in tables:
        row_cnt = con.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
        lines.append(f"## `{tbl}` ({row_cnt:,} rows)")
        lines.append("")
        lines.append("| Column | DuckDB Type | Null % | SCD / Role | Business Definition |")
        lines.append("|---|---|---:|---|---|")
        cols = con.execute(f"DESCRIBE {tbl}").fetchall()
        for col_name, col_type, *_ in cols:
            null_cnt = con.execute(
                f"SELECT COUNT(*) FROM {tbl} WHERE {col_name} IS NULL"
            ).fetchone()[0]
            null_pct = (null_cnt / row_cnt * 100.0) if row_cnt else 0.0
            defn, scd = definitions.get(col_name, (f"Standardized `{col_name}` attribute", "Type 1"))
            lines.append(f"| `{col_name}` | `{col_type}` | {null_pct:.1f}% | {scd} | {defn} |")
        lines.append("")

    (DOCS_DIR / "data_dictionary.md").write_text("\n".join(lines), encoding="utf-8")
