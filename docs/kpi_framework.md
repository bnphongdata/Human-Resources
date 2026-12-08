# HR Workforce Analytics — Single Source of Truth KPI Framework

**Author:** Bùi Nhất Phong (`bnphongdata`)  
**Snapshot Date:** `2019-02-28`  
**Fact Grain (`fact_employee_snapshot`):** `1 row = 1 unique employee (EmpID) at snapshot date 2019-02-28`

| KPI Name | Formula (Numerator / Denominator) | Exclusions / Guardrails | Grain & Owner |
|---|---|---|---|
| **Total Historical Headcount** | `COUNT(DISTINCT emp_id)` | Excludes `employee_sk = -1` sentinel row | `fact_employee_snapshot` / HR Ops |
| **Active Headcount** | `COUNT(DISTINCT emp_id)` where `is_terminated = FALSE` | None | `fact_employee_snapshot` / HR Ops |
| **Overall Attrition Rate (%)** | `Terminated Employees / Total Historical Headcount` | Report with **Wilson 95% CI**; flag cohorts with `n < 30` | `fact_employee_snapshot` / CHRO |
| **Voluntary Attrition Rate (%)** | `Voluntarily Terminated / Total Historical Headcount` | Excludes `Terminated for Cause` from numerator (kept in denominator) | `fact_employee_snapshot` / CHRO |
| **For-Cause Termination Rate (%)** | `Terminated for Cause / Total Historical Headcount` | Separated from voluntary turnover for root-cause clarity | `fact_employee_snapshot` / Legal & HR |
| **Total Annual Payroll (USD)** | `SUM(salary_usd)` | Filter `is_active = TRUE` for current run-rate payroll | `fact_employee_snapshot` / CFO |
| **Median Base Salary (USD)** | `PERCENTILE_CONT(0.50)` of `salary_usd` | Preferred over Mean due to right-skewed executive tail (`Skewness > 2.0`); pair with `IQR` | `fact_employee_snapshot` / Total Rewards |
| **Salary Gini Coefficient** | Lorenz inequality index across `salary_usd` | Computed across all 311 valid employees | `fact_employee_snapshot` / Total Rewards |
| **Estimated Replacement Cost (USD)** | `Terminated Payroll × Multiplier (0.50x / 1.00x / 1.50x)` | **Assumption Range**: SHRM/industry benchmark sensitivity (`50%–150%` of annual base salary) | Executive / CFO |
| **Median Tenure (Years)** | `PERCENTILE_CONT(0.50)` of `(end_date - hire_date) / 365.25` | Active employees right-censored at `2019-02-28`; use **Kaplan-Meier** for cohort survival | `fact_employee_snapshot` / People Analytics |
| **Engagement Survey Median** | `MEDIAN(engagement_survey)` (scale `1.0–5.0`) | Paired with `IQR`; Mann-Whitney U + Cliff's Delta for group tests | `fact_employee_snapshot` / HRBP |
| **Absence Burden (Median Days)** | `MEDIAN(absences)` | Cumulative absences recorded at snapshot | `fact_employee_snapshot` / Operations |
| **Tardiness Risk Rate (%)** | `COUNT(days_late_last_30 > 0) / Total Headcount` | Trailing 30-day lateness indicator | `fact_employee_snapshot` / Operations |
