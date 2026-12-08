# Data Lineage, Cleaning Rules & Kimball Star Schema

**Author:** Bùi Nhất Phong (`bnphongdata`)  
**Source File:** `HRDataset_v14.csv` (311 rows, 36 columns, snapshot cutoff `2019-02-28`)

---

## 1. Medallion Architecture & Star Schema

```mermaid
flowchart LR
    RAW["HRDataset_v14.csv\n(311 rows, 36 cols)"] --> BRONZE["Bronze Parquet\nImmutable + _ingested_at, _batch_id"]
    BRONZE --> SILVER["Silver Parquet\nTrimmed, Canonical IDs, PII Masked"]
    SILVER --> GOLD["Gold DuckDB & ZSTD Parquet\nKimball Star Schema (6 dims + 1 fact)"]
    GOLD --> BI["Power BI DAX / Tableau / Streamlit"]
    GOLD --> STATS["Veteran Stats & Bilingual CEO DOCX"]
```

```mermaid
erDiagram
    dim_date ||--o{ fact_employee_snapshot : "hire_date_sk / termination_date_sk / last_review_date_sk"
    dim_employee ||--o{ fact_employee_snapshot : "employee_sk"
    dim_department ||--o{ fact_employee_snapshot : "dept_sk"
    dim_position ||--o{ fact_employee_snapshot : "position_sk"
    dim_manager ||--o{ fact_employee_snapshot : "manager_sk"
    dim_recruitment_source ||--o{ fact_employee_snapshot : "source_sk"
```

---

## 2. Raw Data Audit & Cleaning Rules Applied (Bronze → Silver)

| Rule ID | Column(s) Affected | Issue Detected in Raw Data | Cleaning / Standardization Action | Rows Impacted |
|---|---|---|---|---:|
| **CLN-01** | `Sex`, `Department`, `Position`, `Employee_Name` | Trailing whitespace (`'M '`, `'Production       '`, `'Data Analyst '`) | Applied `.str.strip()` across all text attributes | 209 (`Department`), 135 (`Sex`), 1 (`Position`), 70 (`Employee_Name`) |
| **CLN-02** | `HispanicLatino` | Mixed case (`'no'`: 1, `'yes'`: 1 vs `'No'`: 282, `'Yes'`: 27) | Normalized to Title Case (`'No'`: 283, `'Yes'`: 28) | 2 |
| **CLN-03** | `DOB` | Two-digit year `MM/DD/YY` (`YY` in `51..92`); naive `%y` pivots `51..68` to `2051..2068` | Explicit century rule: `YY >= 30 -> 1900 + YY` else `2000 + YY` | 311 |
| **CLN-04** | `DateofHire`, `DateofTermination`, `LastPerformanceReview_Date` | String `M/D/YYYY` dates (`DateofTermination` null for 207 Active staff) | Parsed explicitly with `%m/%d/%Y`; Active staff right-censored at `2019-02-28` | 311 |
| **CLN-05** | `ManagerID` | 8 rows for `Webster Butler` have `NULL` `ManagerID`; `Brandon R. LeBlanc` (`1, 3`) & `Michael Albert` (`22, 30`) split IDs | Imputed `Webster Butler -> 39`; canonicalized 1-to-1 `ManagerName -> MIN(ManagerID)` | 8 imputed |
| **CLN-06** | `DeptID` vs `Department` | `EmpID 10311` (`Production Tech I`, `Production`) had `DeptID=6`; `EmpID 10131` (`Software Eng`) had `DeptID=1` | Canonicalized `canonical_dept_id` from verified `Department` + `Position`; flagged `has_dept_id_mismatch` | 2 |
| **CLN-07** | `PerfScoreID` vs `PerformanceScore` | `EmpID 10311` (`Fully Meets`, `PerfScoreID=1`); `EmpID 10305` (`PIP`, `PerfScoreID=3`) | Canonicalized `canonical_perf_score_id` (`PIP=1..Exceeds=4`); flagged `has_perf_id_mismatch` | 2 |
| **CLN-08** | `EmpStatusID` vs `EmploymentStatus` | `EmpID 10305` & `10182` had `EmpStatusID=1` despite `Terminated for Cause` (`Termd=1`) | Canonicalized `canonical_emp_status_id` from `EmploymentStatus`; flagged `has_status_id_mismatch` | 2 |
| **CLN-09** | `PositionID` vs `Position` | Shared `PositionID=13` across 3 IT Manager roles, `23` shared, `17/18` split | Built canonical 1-to-1 `canonical_position_id` + `role_family` grouping | 311 |
| **PII-01** | `Employee_Name`, `DOB`, `Zip` | Direct PII (`Employee_Name`) and quasi-identifiers (`DOB`, 5-digit `Zip`) | Hashed `Employee_Name` via salted SHA-256 (`employee_name_hash`), generalized `DOB -> birth_year / age_band`, `Zip -> zip_3`, dropped raw PII from Silver & Gold | 311 |

---

## 3. Reconciliation & Quality Gates (Silver → Gold)

| Check | Raw CSV | Silver Parquet | Gold DuckDB (`fact_employee_snapshot`) | Status |
|---|---:|---:|---:|---|
| **Employee Row Count (`EmpID`)** | 311 | 311 | 311 | PASS (`delta = 0`) |
| **Terminated Employees (`Termd = 1`)** | 104 | 104 | 104 | PASS (`delta = 0`) |
| **Total Historical Payroll (USD)** | `$21,465,433.00` | `$21,465,433.00` | `$21,465,433.00` | PASS (`delta = $0.00`) |
| **Dimension PK Duplicates** | — | — | 0 across all 6 `dim_*` + fact | PASS |
| **Orphan Foreign Keys** | — | — | 0 across all 8 FK joins (`-1` sentinel used) | PASS |
