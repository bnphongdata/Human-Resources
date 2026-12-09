# HR Workforce Analytics — Attrition Survival, Pay Equity & Kimball Star Schema (DuckDB & Polars)

![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
![Engine](https://img.shields.io/badge/Warehouse-DuckDB%20%2B%20Polars-FFF000?logo=duckdb&logoColor=black)
![BI](https://img.shields.io/badge/BI-Power%20BI%20DAX%20%7C%20Tableau%20%7C%20Streamlit-F2C811)
![QA](https://img.shields.io/badge/QA-Ruff%20%2B%20Pytest%20CI-009E73)
![License](https://img.shields.io/badge/License-MIT-1B365D)
![Author](https://img.shields.io/badge/Author-B%C3%B9i%20Nh%E1%BA%A5t%20Phong%20(bnphongdata)-0072B2)

> **TL;DR:** End-to-end **HR Workforce Analytics** pipeline analyzing **311 employees** (`2006-01-09` to `2019-02-28`, **$21.47M USD** payroll) using a **Medallion + Kimball Star Schema** in **DuckDB & ZSTD Parquet**, **Kaplan-Meier Survival Analysis**, **Mincer HC3 Pay Equity Regression**, and **Kitagawa Mix-Shift Decomposition**. Delivers Power BI DAX, Tableau formulas, an interactive Streamlit dashboard, and bilingual (EN & VI) CEO/CFO reports authored by **Bùi Nhất Phong** (`bnphongdata`).

---

## Table of Contents

- [Executive Summary & Key Metrics](#executive-summary--key-metrics)
- [Architecture & Star Schema](#architecture--star-schema)
- [Data Quality & Lineage Summary](#data-quality--lineage-summary)
- [Key Analytical Findings](#key-analytical-findings)
- [Visual Analytics Gallery](#visual-analytics-gallery)
- [Deliverables & BI Semantic Layer](#deliverables--bi-semantic-layer)
- [Repository Structure](#repository-structure)
- [Quickstart & Reproduction](#quickstart--reproduction)
- [Citation, Author & License](#citation-author--license)

---

## Executive Summary & Key Metrics

| Executive KPI | Verified Value | Statistical & Business Context |
|---|---|---|
| **Total Historical Headcount** | **311** (`207` Active / `104` Exits) | `0` duplicate IDs; `88` Voluntary + `16` For-Cause exits |
| **Overall Attrition Rate** | **33.4%** (Voluntary: **28.3%**) | Wilson 95% CI: `[28.4%, 38.9%]` |
| **Historical Payroll Exposure** | **$21,465,433 USD** | Active `$14,633,665` + Departed `$6,831,768` |
| **Est. Replacement Cost Range** | **$3.42M – $10.25M USD** | `50%–150%` annual salary benchmark (Mid: `$6,831,768`) |
| **Base Salary (Median / IQR)** | **$62,810 / $16,535** | Mean `$69,021`, Skew `3.31`, Gini `0.159`, `21` MAD outliers |
| **Production Attrition Share** | **79.8%** of all exits (`83/104`) | `39.7%` dept attrition rate; lowest median pay (`$59,472`) |
| **5-Year KM Retention Rate** | **72.4%** overall | `Diversity Job Fair` drops to **52.5%** vs. **74.7%** others (`Log-Rank p = 0.040`) |
| **Role-Adjusted Gender Pay Gap** | **+0.04%** (`HC3 p = 0.99`) | Mincer `log(Salary)` OLS (`Adj. R² = 0.535`, `Max VIF = 1.12`) |

---

## Architecture & Star Schema

```mermaid
flowchart LR
    RAW["HRDataset_v14.csv\n(311 rows, 36 cols)"] --> BRONZE["Bronze Parquet\nImmutable + Audit Metadata"]
    BRONZE --> SILVER["Silver Parquet\nTrimmed, Canonical IDs, PII Masked"]
    SILVER --> GOLD["Gold DuckDB & Parquet\nKimball Star Schema (6 Dims + 1 Fact)"]
    GOLD --> BI["Power BI DAX / Tableau / Streamlit"]
    GOLD --> STATS["Statistical Forensics & Bilingual CEO DOCX"]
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

| Layer / Tool | Role in Stack | Why Chosen |
|---|---|---|
| **Polars + DuckDB + ZSTD Parquet** | Medallion ETL & Kimball Star Schema | Zero-server SQL analytics, strict `dim [1] -> [*] fact` integrity, fast Parquet storage |
| **SciPy + Statsmodels + Scikit-Learn** | Statistical & Causal Forensics | Non-parametric tests (`Mann-Whitney`, `Cliff's δ`, `BH FDR`), `HC3` OLS, `Kaplan-Meier`, `Log-Rank` |
| **Matplotlib** | Executive 200-DPI Visuals | Publication-grade Action Titles, Wilson CI error bars, colorblind-safe Okabe-Ito palette |
| **Power BI DAX + Tableau + Streamlit** | BI Semantic Layer | Enforces `DIVIDE()`, Auto Date/Time OFF, and interactive KPI slicing |
| **python-docx + Ruff + Pytest** | Executive Delivery & QA | Automated bilingual CEO/CFO reports and full numeric reconciliation tests |

---

## Data Quality & Lineage Summary

Raw data profiling uncovered five real-world hygiene defects fixed deterministically in Silver before loading Gold:

| Audit Check | Raw CSV | Silver / Gold | Resolution Applied |
|---|---:|---:|---|
| **Row & Payroll Reconciliation** | `311` rows / `$21,465,433` | `311` rows / `$21,465,433` | `0` orphan FKs; `0` PK duplicates (`-1` sentinel rows used) |
| **Trailing Whitespace** | `209` Dept, `135` Sex, `1` Pos | `0` | Trimmed `'Production       '`, `'M '`, `'Data Analyst '` |
| **DOB Century Pivot Bug** | `YY` in `51..92` (`MM/DD/YY`) | `1951–1992` | Explicit rule `YY >= 30 -> 1900 + YY` prevented `2051–2068` dates |
| **Null & Split `ManagerID`** | `8` nulls (`Webster Butler`) | `0` nulls | Imputed to `39`; unified split IDs per manager |
| **ID-vs-Label Mismatches** | `2` DeptID, `2` PerfID, `2` StatusID | `0` mismatches | Canonicalized IDs from verified labels & logged flags |
| **PII & Privacy Guardrail** | Raw names, DOB, 5-digit ZIP | Hashed / Generalized | Salted SHA-256 `employee_name_hash`, `age_band`, `zip_3` |

Full rules and schema details: [`docs/data_lineage_and_cleaning.md`](docs/data_lineage_and_cleaning.md) · [`docs/data_dictionary.md`](docs/data_dictionary.md) · [`docs/kpi_framework.md`](docs/kpi_framework.md).

---

## Key Analytical Findings

1. **Attrition Is Concentrated in Production & Specific Hiring Channels:** Production accounts for **79.8%** (`83/104`) of exits (`39.7%` rate, Wilson 95% CI `[33.3%, 46.5%]`). Recruitment source strongly separates turnover (`Chi² = 42.20`, `p = 1.24e-06`, Cramér's `V = 0.332`): **Google Search (`61.2%`, `n=49`)** and **Diversity Job Fair (`55.2%`, `n=29*`)** experience over `3x` the attrition of **Employee Referrals (`16.1%`, `n=31`)**.
2. **Right-Censored Survival Exposes a 22.2 pp 5-Year Retention Gap:** Kaplan-Meier survival analysis (right-censored at `2019-02-28`) shows overall 5-year retention of **72.4%**, but **Diversity Job Fair** hires fall to **52.5%** at year 5 vs. **74.7%** for other channels (`Log-Rank p = 0.040`).
3. **Zero Pay Discrimination Once Role Family Is Controlled:** Raw median pay differs by `-$1,287` between Female (`$62,067`, `n=176`) and Male (`$63,353`, `n=135`) employees (`Mann-Whitney p = 0.199`, Cliff's `δ = -0.085`). In a Mincer `log(Salary)` OLS regression (`Adj. R² = 0.535`, `Max VIF = 1.12`, HC3 robust SEs), Role Family drives pay (`Software Eng +61.8%`, `IT & Data +58.0%`, `Ops & Prod Mgmt +36.3%` over `Production Technician`), while adjusted Gender (`+0.04%`, `p = 0.99`) and Non-White (`+3.6%`, `p = 0.13`) coefficients are statistically zero.
4. **The Engagement Survey Paradox:** Overall engagement medians are virtually identical between Active (`4.29`, `IQR = 0.94`) and Voluntary Exits (`4.27`), yet **33 of 88 voluntary departures** (`$2.09M` payroll) explicitly cited `'unhappy'` (`14`), `'more money'` (`11`), or `'hours'` (`8`). Engagement drops sharply only among **For-Cause Terminations** (`Med 3.79`, `n=16*`).
5. **Cohort & Manager Guardrails:** Kitagawa decomposition (`2006–2012` `55.3%` vs. `2013–2018` `13.0%`) attributes `-38.1 pp` to Pure Rate/Censoring effects and `-4.2 pp` to Departmental Mix-Shift. Three Production managers (`Amy Dunn`, `Webster Butler` at `13/21 = 61.9%`, `Kissy Sullivan` at `12/22 = 54.5%`) exceed the 95% binomial funnel upper bound, though all manager teams are `n < 30`.

---

## Visual Analytics Gallery

| Compensation & Workforce Structure | Department & Channel Attrition (Wilson 95% CI) |
|---|---|
| ![Right-skewed HR salary distribution with median $62,810, Gini 0.159, and department headcount breakdown](reports/figures/01_workforce_overview_salary_distribution.png) | ![Attrition rate by department and hiring channel with Wilson 95% confidence intervals and small-sample flags](reports/figures/02_attrition_by_department_and_source.png) |
| **Kaplan-Meier Survival Curves** | **Mincer Pay Equity & Role-Family Drivers** |
| ![Kaplan-Meier workforce retention curves by department group and Diversity Job Fair hiring channel](reports/figures/03_kaplan_meier_survival_curves.png) | ![Gender pay equity comparison and Mincer log-salary OLS HC3-robust coefficient forest plot](reports/figures/04_compensation_equity_and_drivers.png) |
| **Engagement Paradox & Exit Reasons** | **Kitagawa Cohort Bridge & Manager Funnel** |
| ![Engagement survey scores by termination status and top 10 recorded termination reasons Pareto chart](reports/figures/05_engagement_absences_performance_matrix.png) | ![Kitagawa cohort attrition decomposition waterfall and manager span-of-control binomial funnel plot](reports/figures/06_manager_and_tenure_risk_profile.png) |

---

## Deliverables & BI Semantic Layer

- **Executive DOCX Reports (Bilingual):**
  - English Brief: [`reports/HR_Workforce_Analytics_Executive_Report_EN.docx`](reports/HR_Workforce_Analytics_Executive_Report_EN.docx)
  - Vietnamese CEO Brief: [`reports/HR_Workforce_Analytics_Bao_Cao_CEO_VI.docx`](reports/HR_Workforce_Analytics_Bao_Cao_CEO_VI.docx)
- **BI Semantic Layer & Interactive App:**
  - **Power BI Project (`.pbip` — 3-Page Vietnamese Bento-Grid Dashboard + TMDL Star Schema):** [`bi/powerbi_project/HR_Workforce_Analytics.pbip`](bi/powerbi_project/HR_Workforce_Analytics.pbip) (`28` DAX measures, `27` KPI cards with custom Navy icons, `15` charts, `3` tables, `9` slicers & `ClearAllSlicers` buttons)
  - Power BI DAX Measures: [`bi/powerbi_dax_measures.dax`](bi/powerbi_dax_measures.dax)
  - Tableau Calculated Fields: [`bi/tableau_calculated_fields.md`](bi/tableau_calculated_fields.md)
  - Streamlit + Plotly Dashboard: [`app/dashboard.py`](app/dashboard.py)

---

## Repository Structure

```text
Human Resources/
├── .github/workflows/ci.yml        # Ruff lint + pipeline + pytest CI
├── app/dashboard.py                # Interactive Streamlit + Plotly HR dashboard
├── bi/
│   ├── powerbi_dax_measures.dax    # Power BI semantic measures (4 semantic laws)
│   └── tableau_calculated_fields.md
├── docs/
│   ├── data_dictionary.md          # Auto-generated Gold DuckDB schema dictionary
│   ├── data_lineage_and_cleaning.md
│   └── kpi_framework.md            # Single Source of Truth KPI definitions
├── reports/
│   ├── figures/                    # 6 publication-grade 200-DPI PNG charts
│   ├── outputs/                    # data_quality_audit.json & statistical_results.json
│   ├── HR_Workforce_Analytics_Executive_Report_EN.docx
│   └── HR_Workforce_Analytics_Bao_Cao_CEO_VI.docx
├── src/hr_analytics/
│   ├── charts.py                   # 200-DPI visual grammar generator
│   ├── config.py                   # Paths, snapshot cutoff & Okabe-Ito palette
│   ├── executive_docx.py           # Bilingual CEO/CFO DOCX generator
│   ├── pipeline.py                 # Bronze -> Silver -> Gold DuckDB Star Schema
│   ├── run_all.py                  # Single-command end-to-end runner
│   └── stats_rigor.py              # Veteran stats, KM survival, Kitagawa & Mincer OLS
├── tests/test_pipeline.py          # Automated quality gates & CFO reconciliation
├── HRDataset_v14.csv               # Source dataset (311 employees, synthetic)
├── LICENSE                         # MIT License (Bùi Nhất Phong)
└── pyproject.toml                  # uv / Python 3.12+ project specification
```

<details>
<summary>Experimentation & 90-Day Measurement Design Summary</summary>

- **Active Pool Constraint (`N = 207`):** With `103` employees per arm in a 50/50 split (`alpha = 0.05`, `Power = 80%`), a raw two-proportion RCT only detects large `>= 16.9 pp` turnover reductions.
- **Recommended Causal Strategy:** Pair a **15% Randomized Stay-Interview Holdout** with **CUPED** variance reduction (pre-period absences & engagement covariates) or a **Stepped-Wedge Difference-in-Differences (DiD)** rollout across Production teams.

</details>

---

## Quickstart & Reproduction

```bash
# 1. Install dependencies using uv
uv sync --python 3.12

# 2. Run the full Medallion ETL, Star Schema, Stats, Charts & Bilingual DOCX pipeline
uv run python -m hr_analytics.run_all

# 3. Launch the interactive Streamlit BI dashboard
uv run streamlit run app/dashboard.py

# 4. Run code quality lint & automated CFO reconciliation tests
uv run ruff check .
uv run pytest -v
```

---

## Citation, Author & License

- **Author:** **Bùi Nhất Phong** (`@bnphongdata`)
- **Dataset Attribution:** Dr. Rich Huebner & Carla Patalano — *Human Resources Data Set (`HRDataset_v14.csv`)*, synthetic workforce analytics benchmark.
- **License:** Distributed under the [MIT License](LICENSE).
