# Tableau Calculated Fields — HR Workforce Analytics

**Author:** Bùi Nhất Phong (`bnphongdata`)  
**Data Source:** Gold Star Schema (`fact_employee_snapshot` joined to `dim_*`)

```text
// 1. Active Headcount
COUNTD(IF NOT [is_terminated] THEN [emp_id] END)

// 2. Terminated Headcount
COUNTD(IF [is_terminated] THEN [emp_id] END)

// 3. Overall Attrition Rate (%)
SUM(INT([is_terminated])) / COUNTD([emp_id])

// 4. Voluntary Attrition Rate (%)
SUM(INT([is_voluntary_term])) / COUNTD([emp_id])

// 5. Active Annual Payroll (USD)
SUM(IF NOT [is_terminated] THEN [salary_usd] ELSE 0 END)

// 6. Terminated Salary Exposure (USD)
SUM(IF [is_terminated] THEN [salary_usd] ELSE 0 END)

// 7. Department Share of Terminations (LOD)
SUM(INT([is_terminated])) / ATTR({ FIXED : SUM(INT([is_terminated])) })

// 8. Salary Gap vs. Role Family Median (LOD)
[salary_usd] - { FIXED [role_family] : MEDIAN([salary_usd]) }

// 9. Small-Sample Guardrail (n >= 30)
IF COUNTD([emp_id]) < 30 THEN "Caution: n < 30" ELSE "Sufficient (n >= 30)" END
```
