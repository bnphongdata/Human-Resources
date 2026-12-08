# Gold Layer Data Dictionary (`hr_warehouse.duckdb`)

**Author:** Bùi Nhất Phong (`bnphongdata`)  
**Snapshot Cutoff:** `2019-02-28`  
**Star Schema Grain (`fact_employee_snapshot`):** `1 row = 1 unique employee (EmpID) at snapshot date 2019-02-28`.

## `dim_date` (4,809 rows)

| Column | DuckDB Type | Null % | SCD / Role | Business Definition |
|---|---|---:|---|---|
| `date_sk` | `INTEGER` | 0.0% | Static | Surrogate key (`YYYYMMDD`, `-1` for Active/N/A) |
| `full_date` | `DATE` | 0.0% | Static | Calendar date (`1900-01-01` for `-1` sentinel) |
| `year` | `INTEGER` | 0.0% | Type 1 | Standardized `year` attribute |
| `quarter` | `INTEGER` | 0.0% | Type 1 | Standardized `quarter` attribute |
| `month_num` | `INTEGER` | 0.0% | Type 1 | Standardized `month_num` attribute |
| `month_name` | `VARCHAR` | 0.0% | Type 1 | Standardized `month_name` attribute |
| `year_month` | `VARCHAR` | 0.0% | Type 1 | Standardized `year_month` attribute |
| `day_of_week` | `INTEGER` | 0.0% | Type 1 | Standardized `day_of_week` attribute |
| `is_weekend` | `BOOLEAN` | 0.0% | Type 1 | Standardized `is_weekend` attribute |

## `dim_department` (7 rows)

| Column | DuckDB Type | Null % | SCD / Role | Business Definition |
|---|---|---:|---|---|
| `dept_sk` | `BIGINT` | 0.0% | Type 1 | Department surrogate key (`-1` Unknown) |
| `dept_id` | `BIGINT` | 0.0% | Type 1 | Canonical department ID (1–6) |
| `department_name` | `VARCHAR` | 0.0% | Type 1 | Standardized department name (whitespace trimmed) |

## `dim_position` (32 rows)

| Column | DuckDB Type | Null % | SCD / Role | Business Definition |
|---|---|---:|---|---|
| `position_sk` | `BIGINT` | 0.0% | Type 1 | Position surrogate key (`-1` Unknown) |
| `position_id` | `BIGINT` | 0.0% | Type 1 | Canonical 1-to-1 position ID |
| `position_title` | `VARCHAR` | 0.0% | Type 1 | Standardized job title |
| `role_family` | `VARCHAR` | 0.0% | Type 1 | Analytical role grouping for pay equity controls |

## `dim_manager` (22 rows)

| Column | DuckDB Type | Null % | SCD / Role | Business Definition |
|---|---|---:|---|---|
| `manager_sk` | `BIGINT` | 0.0% | Type 1 | Manager surrogate key (`-1` Unknown) |
| `manager_id` | `BIGINT` | 0.0% | Type 1 | Canonical manager ID (Webster Butler nulls imputed to 39) |
| `manager_name` | `VARCHAR` | 0.0% | Type 1 | Manager full name |
| `team_headcount` | `INTEGER` | 0.0% | Snapshot | Total employees historically reporting to manager |
| `span_tier` | `VARCHAR` | 0.0% | Snapshot | Manager span of control tier (Small/Medium/Large) |

## `dim_recruitment_source` (10 rows)

| Column | DuckDB Type | Null % | SCD / Role | Business Definition |
|---|---|---:|---|---|
| `source_sk` | `INTEGER` | 0.0% | Type 1 | Recruitment source surrogate key (`-1` Unknown) |
| `recruitment_source` | `VARCHAR` | 0.0% | Type 1 | Hiring channel name |
| `is_diversity_job_fair` | `BOOLEAN` | 0.0% | Type 1 | TRUE if hired via Diversity Job Fair |

## `dim_employee` (312 rows)

| Column | DuckDB Type | Null % | SCD / Role | Business Definition |
|---|---|---:|---|---|
| `employee_sk` | `INTEGER` | 0.0% | Type 2 Ready | Employee surrogate key (`-1` Unknown) |
| `emp_id` | `INTEGER` | 0.0% | Key | Natural employee identifier (`EmpID`) |
| `employee_name_hash` | `VARCHAR` | 0.0% | Type 1 | 16-char salted SHA-256 hash of Employee_Name (PII masked) |
| `sex` | `VARCHAR` | 0.0% | Type 1 | Standardized sex (`F` / `M`, trailing whitespace removed) |
| `marital_desc` | `VARCHAR` | 0.0% | Type 1 | Standardized `marital_desc` attribute |
| `citizen_desc` | `VARCHAR` | 0.0% | Type 1 | Standardized `citizen_desc` attribute |
| `hispanic_latino` | `VARCHAR` | 0.0% | Type 1 | Standardized `hispanic_latino` attribute |
| `race_desc` | `VARCHAR` | 0.0% | Type 1 | Standardized `race_desc` attribute |
| `state` | `VARCHAR` | 0.0% | Type 1 | Standardized `state` attribute |
| `zip_3` | `VARCHAR` | 0.0% | Type 1 | 3-digit US ZIP prefix (generalized quasi-identifier) |
| `birth_year` | `INTEGER` | 0.0% | Type 1 | Standardized `birth_year` attribute |
| `age_band` | `VARCHAR` | 0.0% | Snapshot | Generalized age bracket at 2019-02-28 snapshot |
| `age_at_snapshot` | `DOUBLE` | 0.0% | Type 1 | Standardized `age_at_snapshot` attribute |
| `employment_status` | `VARCHAR` | 0.0% | Type 1 | Standardized `employment_status` attribute |
| `performance_score` | `VARCHAR` | 0.0% | Type 1 | Standardized `performance_score` attribute |
| `term_reason` | `VARCHAR` | 0.0% | Type 1 | Standardized `term_reason` attribute |
| `is_active` | `BOOLEAN` | 0.0% | Type 1 | Standardized `is_active` attribute |
| `hire_cohort` | `VARCHAR` | 0.0% | Type 1 | Standardized `hire_cohort` attribute |
| `effective_from` | `DATE` | 0.0% | Type 1 | Standardized `effective_from` attribute |
| `effective_to` | `DATE` | 0.0% | Type 1 | Standardized `effective_to` attribute |
| `is_current` | `BOOLEAN` | 0.0% | Type 1 | Standardized `is_current` attribute |

## `fact_employee_snapshot` (311 rows)

| Column | DuckDB Type | Null % | SCD / Role | Business Definition |
|---|---|---:|---|---|
| `employee_sk` | `INTEGER` | 0.0% | Type 2 Ready | Employee surrogate key (`-1` Unknown) |
| `dept_sk` | `BIGINT` | 0.0% | Type 1 | Department surrogate key (`-1` Unknown) |
| `position_sk` | `BIGINT` | 0.0% | Type 1 | Position surrogate key (`-1` Unknown) |
| `manager_sk` | `BIGINT` | 0.0% | Type 1 | Manager surrogate key (`-1` Unknown) |
| `source_sk` | `INTEGER` | 0.0% | Type 1 | Recruitment source surrogate key (`-1` Unknown) |
| `hire_date_sk` | `INTEGER` | 0.0% | Type 1 | Standardized `hire_date_sk` attribute |
| `termination_date_sk` | `INTEGER` | 0.0% | Type 1 | Standardized `termination_date_sk` attribute |
| `last_review_date_sk` | `INTEGER` | 0.0% | Type 1 | Standardized `last_review_date_sk` attribute |
| `emp_id` | `INTEGER` | 0.0% | Key | Natural employee identifier (`EmpID`) |
| `salary_usd` | `DOUBLE` | 0.0% | Measure | Annual base salary in USD |
| `engagement_survey` | `DOUBLE` | 0.0% | Measure | Latest engagement survey score (1.0–5.0) |
| `emp_satisfaction` | `INTEGER` | 0.0% | Measure | Employee satisfaction rating (1–5 ordinal) |
| `special_projects_count` | `INTEGER` | 0.0% | Measure | Count of special projects assigned in past 6 months |
| `days_late_last_30` | `INTEGER` | 0.0% | Measure | Number of days late in the last 30 days |
| `absences` | `INTEGER` | 0.0% | Measure | Cumulative absences count |
| `tenure_days` | `INTEGER` | 0.0% | Measure | Days from hire date to termination date or 2019-02-28 snapshot |
| `tenure_years` | `DOUBLE` | 0.0% | Measure | Tenure in years (`tenure_days / 365.25`) |
| `perf_score_num` | `INTEGER` | 0.0% | Measure | Canonical performance rating (1=PIP to 4=Exceeds) |
| `is_terminated` | `BOOLEAN` | 0.0% | Flag | TRUE if terminated (`Voluntarily` or `For Cause`) |
| `is_voluntary_term` | `BOOLEAN` | 0.0% | Flag | TRUE if Voluntarily Terminated |
| `is_cause_term` | `BOOLEAN` | 0.0% | Flag | TRUE if Terminated for Cause |
| `is_salary_mad_outlier` | `BOOLEAN` | 0.0% | Flag | TRUE if Salary Modified Z-Score (MAD) > 3.5 |
