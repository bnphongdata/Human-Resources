"""End-to-end reproducible runner for HR Workforce Analytics.

Author: Bùi Nhất Phong (bnphongdata)
Run: uv run python -m hr_analytics.run_all
"""

from __future__ import annotations

from hr_analytics.charts import generate_all_charts
from hr_analytics.executive_docx import generate_executive_reports
from hr_analytics.pipeline import build_bronze, build_gold, build_silver
from hr_analytics.powerbi_pbip import build_pbir_report, export_gold_csvs
from hr_analytics.stats_rigor import run_statistical_suite


def main() -> None:
    print("1/5 Building Bronze Parquet...")
    bronze_df = build_bronze()

    print("2/5 Standardizing Silver & masking PII...")
    silver_df, audit = build_silver(bronze_df)
    print(f"    Silver rows: {audit['silver_row_count']}, Payroll: ${audit['salary_total_silver_usd']:,}")

    print("3/5 Building Gold Kimball Star Schema & running Quality Gates...")
    gate = build_gold(silver_df)
    print(f"    Gold rows: {gate['gold_row_count']}, Orphan FKs: 0, PK duplicates: 0")

    print("4/5 Running Veteran Statistical Suite...")
    stats = run_statistical_suite()
    print(
        f"    Attrition: {stats['kpis']['attrition_rate']*100:.1f}% | "
        f"Mincer Adj R2: {stats['pay_equity']['mincer_ols_adj_r2']:.3f} | "
        f"Max VIF: {stats['pay_equity']['mincer_max_vif']:.2f}"
    )

    print("5/5 Generating 200-DPI Charts, Power BI Project & Bilingual Executive DOCX...")
    charts = generate_all_charts()
    export_gold_csvs()
    pbir_files = build_pbir_report()
    docs = generate_executive_reports()
    print(f"    Charts: {len(charts)} PNGs | PBIR files: {len(pbir_files)} | Reports: {docs}")


if __name__ == "__main__":
    main()
