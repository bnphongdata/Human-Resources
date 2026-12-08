"""Interactive Streamlit + Plotly Executive HR Workforce Dashboard.

Author: Bùi Nhất Phong (bnphongdata)
Run: uv run streamlit run app/dashboard.py
"""

from __future__ import annotations

import json
from pathlib import Path

import duckdb
import pandas as pd
import plotly.express as px
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DUCKDB_PATH = PROJECT_ROOT / "data" / "gold" / "hr_warehouse.duckdb"
STATS_JSON = PROJECT_ROOT / "reports" / "outputs" / "statistical_results.json"

st.set_page_config(
    page_title="HR Workforce Analytics | Bùi Nhất Phong",
    page_icon="📊",
    layout="wide",
)


@st.cache_data
def load_warehouse() -> tuple[pd.DataFrame, dict]:
    con = duckdb.connect(str(DUCKDB_PATH), read_only=True)
    df = con.execute("""
        SELECT
            f.*,
            e.sex, e.race_desc, e.age_band, e.age_at_snapshot,
            e.employment_status, e.performance_score, e.term_reason,
            e.is_active, e.hire_cohort,
            d.department_name, p.position_title, p.role_family,
            m.manager_name, m.span_tier, r.recruitment_source, r.is_diversity_job_fair
        FROM fact_employee_snapshot f
        JOIN dim_employee e ON f.employee_sk = e.employee_sk
        JOIN dim_department d ON f.dept_sk = d.dept_sk
        JOIN dim_position p ON f.position_sk = p.position_sk
        JOIN dim_manager m ON f.manager_sk = m.manager_sk
        JOIN dim_recruitment_source r ON f.source_sk = r.source_sk
    """).fetchdf()
    con.close()
    stats = json.loads(STATS_JSON.read_text(encoding="utf-8"))
    return df, stats


def main() -> None:
    st.title("HR Workforce Analytics, Attrition Survival & Pay Equity")
    st.caption(
        "Kimball Star Schema (DuckDB) • Snapshot 2019-02-28 • Author: Bùi Nhất Phong (`bnphongdata`)"
    )

    if not DUCKDB_PATH.exists():
        st.error("Gold warehouse not found. Run `uv run python -m hr_analytics.run_all` first.")
        return

    df, stats = load_warehouse()

    # Sidebar filters
    st.sidebar.header("Executive Filters")
    depts = sorted(df["department_name"].unique())
    selected_depts = st.sidebar.multiselect("Department", depts, default=depts)
    sources = sorted(df["recruitment_source"].unique())
    selected_sources = st.sidebar.multiselect("Recruitment Source", sources, default=sources)
    status_filter = st.sidebar.radio("Employment Status", ["All", "Active Only", "Terminated Only"])

    fdf = df[
        df["department_name"].isin(selected_depts)
        & df["recruitment_source"].isin(selected_sources)
    ]
    if status_filter == "Active Only":
        fdf = fdf[fdf["is_active"]]
    elif status_filter == "Terminated Only":
        fdf = fdf[fdf["is_terminated"]]

    # KPI Row
    total_n = len(fdf)
    active_n = int(fdf["is_active"].sum())
    term_n = int(fdf["is_terminated"].sum())
    attr_pct = (term_n / total_n * 100.0) if total_n else 0.0
    med_sal = float(fdf["salary_usd"].median()) if total_n else 0.0
    term_pay = float(fdf.loc[fdf["is_terminated"], "salary_usd"].sum())

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Filtered Headcount", f"{total_n:,}", f"{active_n} Active")
    c2.metric("Attrition Rate", f"{attr_pct:.1f}%", f"{term_n} Exits")
    c3.metric("Median Base Salary", f"${med_sal:,.0f}", "IQR Robust")
    c4.metric("Departed Salary Exposure", f"${term_pay:,.0f}", "50%-150% Repl. Cost")
    c5.metric("Median Engagement", f"{fdf['engagement_survey'].median():.2f} / 5.0" if total_n else "N/A")

    tab1, tab2, tab3 = st.tabs(["Attrition & Channels", "Compensation & Pay Equity", "Statistical Forensics"])

    with tab1:
        col_a, col_b = st.columns(2)
        dept_summary = (
            fdf.groupby("department_name")
            .agg(headcount=("emp_id", "count"), terminated=("is_terminated", "sum"), median_salary=("salary_usd", "median"))
            .reset_index()
        )
        dept_summary["attrition_pct"] = dept_summary["terminated"] / dept_summary["headcount"] * 100.0
        fig_dept = px.bar(
            dept_summary.sort_values("attrition_pct", ascending=True),
            x="attrition_pct",
            y="department_name",
            orientation="h",
            text=dept_summary.sort_values("attrition_pct", ascending=True).apply(
                lambda r: f"{r['attrition_pct']:.1f}% ({int(r['terminated'])}/{int(r['headcount'])})", axis=1
            ),
            title="Attrition Rate by Department",
            color_discrete_sequence=["#1B365D"],
        )
        fig_dept.update_layout(xaxis_title="Attrition Rate (%)", yaxis_title="", xaxis_range=[0, 100])
        col_a.plotly_chart(fig_dept, use_container_width=True)

        src_summary = (
            fdf.groupby("recruitment_source")
            .agg(headcount=("emp_id", "count"), terminated=("is_terminated", "sum"))
            .reset_index()
        )
        src_summary["attrition_pct"] = src_summary["terminated"] / src_summary["headcount"] * 100.0
        fig_src = px.bar(
            src_summary.sort_values("attrition_pct", ascending=True),
            x="attrition_pct",
            y="recruitment_source",
            orientation="h",
            text=src_summary.sort_values("attrition_pct", ascending=True).apply(
                lambda r: f"{r['attrition_pct']:.1f}% (n={int(r['headcount'])})", axis=1
            ),
            title="Attrition Rate by Recruitment Source",
            color_discrete_sequence=["#D55E00"],
        )
        fig_src.update_layout(xaxis_title="Attrition Rate (%)", yaxis_title="", xaxis_range=[0, 115])
        col_b.plotly_chart(fig_src, use_container_width=True)

    with tab2:
        col_c, col_d = st.columns(2)
        fig_sal = px.box(
            fdf,
            x="role_family",
            y="salary_usd",
            color="sex",
            title="Salary Distribution by Role Family & Sex",
            color_discrete_map={"F": "#0072B2", "M": "#1B365D"},
        )
        fig_sal.update_layout(xaxis_title="", yaxis_title="Base Salary (USD)")
        col_c.plotly_chart(fig_sal, use_container_width=True)

        pe = stats["pay_equity"]
        st.subheader("Mincer OLS Pay Equity Summary (HC3 Robust SEs)")
        st.markdown(
            f"- **Adjusted R²**: `{pe['mincer_ols_adj_r2']:.3f}` | **Max VIF**: `{pe['mincer_max_vif']:.2f}` (< 5.0)\n"
            f"- **Female vs. Male (Role-Adjusted)**: `{pe['mincer_coefficients'][0]['pct_effect']:+.2f}%` "
            f"(HC3 `p = {pe['mincer_coefficients'][0]['p_value_hc3']:.3f}`)"
        )
        coef_df = pd.DataFrame(pe["mincer_coefficients"])
        col_d.dataframe(
            coef_df[["term", "pct_effect", "ci_low_pct", "ci_high_pct", "p_value_hc3", "vif"]].round(3),
            use_container_width=True,
        )

    with tab3:
        st.subheader("Active vs. Terminated Hypothesis Tests (Mann-Whitney U + Cliff's Delta + BH FDR)")
        st.dataframe(pd.DataFrame(stats["active_vs_terminated_tests"]).round(4), use_container_width=True)
        st.subheader("Top Recorded Exit Reasons")
        st.dataframe(pd.DataFrame(stats["termination_reasons"]), use_container_width=True)


if __name__ == "__main__":
    main()
