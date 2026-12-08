"""Interactive Streamlit + Plotly Executive HR Dashboard (dashboard-design-mastery).

Applies 60-30-10 color architecture, Okabe-Ito colorblind-safe palette, 8px spacing,
5-Second BLUF BANs with context badges, Action Titles, Wilson 95% CIs, KM survival,
and Mincer HC3 pay-equity forest plot.

Author: Bùi Nhất Phong (bnphongdata)
Run: uv run streamlit run app/dashboard.py
"""

from __future__ import annotations

import json
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from hr_analytics.stats_rigor import kaplan_meier_curve, wilson_ci

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DUCKDB_PATH = PROJECT_ROOT / "data" / "gold" / "hr_warehouse.duckdb"
STATS_JSON = PROJECT_ROOT / "reports" / "outputs" / "statistical_results.json"

PAL = {
    "canvas": "#F8FAFC",
    "card": "#FFFFFF",
    "border": "#E2E8F0",
    "text": "#0F172A",
    "muted": "#475569",
    "navy": "#1B365D",
    "blue": "#0072B2",
    "vermilion": "#D55E00",
    "amber": "#E69F00",
    "green": "#009E73",
    "slate": "#94A3B8",
}

st.set_page_config(
    page_title="HR Workforce Analytics | Bùi Nhất Phong",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# 60-30-10 CSS Styling + 8px Spacing Rhythm
st.markdown(
    f"""
    <style>
        .stApp {{
            background-color: {PAL["canvas"]};
            color: {PAL["text"]};
        }}
        .block-container {{
            padding-top: 1.25rem;
            padding-bottom: 1.5rem;
            max-width: 1380px;
        }}
        .hero-banner {{
            background: linear-gradient(90deg, #1B365D 0%, #0F294A 100%);
            color: #FFFFFF;
            padding: 16px 24px;
            border-radius: 8px;
            margin-bottom: 16px;
        }}
        .hero-banner h1 {{
            margin: 0;
            font-size: 1.35rem;
            font-weight: 700;
            color: #FFFFFF;
        }}
        .hero-banner p {{
            margin: 4px 0 0 0;
            font-size: 0.88rem;
            color: #CBD5E1;
        }}
        .ban-card {{
            background: {PAL["card"]};
            border: 1px solid {PAL["border"]};
            border-radius: 8px;
            padding: 14px 16px;
            height: 118px;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
        }}
        .ban-label {{
            font-size: 0.78rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.03em;
            color: {PAL["muted"]};
        }}
        .ban-value {{
            font-size: 1.75rem;
            font-weight: 700;
            color: {PAL["text"]};
            line-height: 1.15;
        }}
        .ban-ctx {{
            font-size: 0.78rem;
            font-weight: 500;
            padding: 2px 8px;
            border-radius: 999px;
            display: inline-block;
            width: fit-content;
        }}
        .ctx-neutral {{ background: #F1F5F9; color: #334155; }}
        .ctx-warn {{ background: #FEF2F2; color: #991B1B; }}
        .ctx-good {{ background: #ECFDF5; color: #065F46; }}
        .ctx-info {{ background: #EFF6FF; color: #1E40AF; }}
    </style>
    """,
    unsafe_allow_html=True,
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


def _plotly_layout(fig: go.Figure, title: str, subtitle: str, height: int = 360) -> go.Figure:
    fig.update_layout(
        title=dict(
            text=f"<b>{title}</b><br><span style='font-size:11px;color:#475569'>{subtitle}</span>",
            x=0.01,
            xanchor="left",
            font=dict(size=14, color=PAL["text"]),
        ),
        paper_bgcolor=PAL["card"],
        plot_bgcolor=PAL["card"],
        height=height,
        margin=dict(l=16, r=24, t=64, b=24),
        font=dict(family="Segoe UI, DejaVu Sans, sans-serif", size=11, color=PAL["text"]),
        legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="right", x=1.0),
    )
    fig.update_xaxes(showgrid=True, gridcolor="#E2E8F0", gridwidth=0.6, zeroline=True, zerolinecolor="#CBD5E1")
    fig.update_yaxes(showgrid=False)
    return fig


def _ban_card(label: str, value: str, context: str, tone: str = "neutral") -> str:
    return f"""
    <div class="ban-card">
        <div class="ban-label">{label}</div>
        <div class="ban-value">{value}</div>
        <div class="ban-ctx ctx-{tone}">{context}</div>
    </div>
    """


def main() -> None:
    if not DUCKDB_PATH.exists():
        st.error("Gold warehouse not found. Run `uv run python -m hr_analytics.run_all` first.")
        return

    df, stats = load_warehouse()

    # F-Pattern Left Sidebar Global Filters
    depts = sorted(df["department_name"].unique())
    sources = sorted(df["recruitment_source"].unique())
    cohorts = sorted(df["hire_cohort"].unique())

    with st.sidebar:
        st.header("Executive Filters")
        st.caption("Cross-filters all BANs, charts, and scorecards")
        if st.button("🔄 Xóa toàn bộ bộ lọc", use_container_width=True):
            st.session_state["f_depts"] = depts
            st.session_state["f_sources"] = sources
            st.session_state["f_cohorts"] = cohorts
            st.session_state["f_status"] = "All"
        sel_depts = st.multiselect("Department", depts, default=depts, key="f_depts")
        sel_sources = st.multiselect("Hiring Channel", sources, default=sources, key="f_sources")
        sel_cohorts = st.multiselect("Hire Cohort", cohorts, default=cohorts, key="f_cohorts")
        status_opt = st.radio("Employment Status", ["All", "Active Only", "Terminated Only"], key="f_status")
        st.divider()
        st.caption("Snapshot: `2019-02-28` · Warehouse: DuckDB Gold\nAuthor: **Bùi Nhất Phong** (`bnphongdata`)")

    fdf = df[
        df["department_name"].isin(sel_depts)
        & df["recruitment_source"].isin(sel_sources)
        & df["hire_cohort"].isin(sel_cohorts)
    ]
    if status_opt == "Active Only":
        fdf = fdf[fdf["is_active"]]
    elif status_opt == "Terminated Only":
        fdf = fdf[fdf["is_terminated"]]

    # 5-Second Executive Hero Banner
    st.markdown(
        """
        <div class="hero-banner">
            <h1>HR Workforce Analytics: Production & Hiring Channels Drive 80% of Attrition Risk</h1>
            <p>Kimball Star Schema (DuckDB) · Right-Censored Survival & HC3 Pay Equity · Snapshot 2019-02-28 · Author: Bùi Nhất Phong</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if fdf.empty:
        st.warning("No employees match the current filter selection.")
        return

    # Row 1: 5 Contextual BANs (Macro Zone)
    n_tot = len(fdf)
    n_act = int(fdf["is_active"].sum())
    n_trm = int(fdf["is_terminated"].sum())
    n_vol = int(fdf["is_voluntary_term"].sum())
    attr_r, attr_lo, attr_hi = wilson_ci(n_trm, n_tot)
    delta_pp = (attr_r - 0.25) * 100.0
    med_sal = float(fdf["salary_usd"].median())
    iqr_sal = float(fdf["salary_usd"].quantile(0.75) - fdf["salary_usd"].quantile(0.25))
    trm_pay = float(fdf.loc[fdf["is_terminated"], "salary_usd"].sum())
    km_all = kaplan_meier_curve(fdf["tenure_years"], fdf["is_terminated"])
    s_5yr_sub = km_all[km_all["time"] <= 5.0]
    s_5yr = float(s_5yr_sub["survival"].iloc[-1]) if not s_5yr_sub.empty else 1.0

    b1, b2, b3, b4, b5 = st.columns(5)
    b1.markdown(
        _ban_card("Filtered Workforce (n)", f"{n_tot:,}", f"{n_act} Active · {n_trm} Exits", "info"),
        unsafe_allow_html=True,
    )
    b2.markdown(
        _ban_card(
            "Attrition Rate (Wilson 95% CI)",
            f"{attr_r*100:.1f}%",
            f"{'▲' if delta_pp > 0 else '▼'} {delta_pp:+.1f} pp vs 25% Target [{attr_lo*100:.1f}–{attr_hi*100:.1f}%]",
            "warn" if attr_r > 0.25 else "good",
        ),
        unsafe_allow_html=True,
    )
    b3.markdown(
        _ban_card(
            "Departed Salary Exposure",
            f"${trm_pay/1e6:.2f}M",
            f"Repl. Cost (50–150%): ${trm_pay*0.5/1e6:.2f}M–${trm_pay*1.5/1e6:.2f}M",
            "warn" if trm_pay > 0 else "neutral",
        ),
        unsafe_allow_html=True,
    )
    b4.markdown(
        _ban_card(
            "Median Base Salary (IQR)",
            f"${med_sal:,.0f}",
            f"IQR ${iqr_sal:,.0f} · {n_vol} Voluntary exits",
            "neutral",
        ),
        unsafe_allow_html=True,
    )
    b5.markdown(
        _ban_card(
            "5-Year Retention (KM)",
            f"{s_5yr*100:.1f}%",
            "Right-censored at 2019-02-28",
            "good" if s_5yr >= 0.75 else "warn",
        ),
        unsafe_allow_html=True,
    )

    st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)

    tab1, tab2, tab3 = st.tabs(
        ["1. Attrition & Survival Forensics", "2. Compensation & Pay Equity", "3. Manager Funnel & Attendance"]
    )

    with tab1:
        c1, c2 = st.columns(2)
        # Dept bar with Wilson 95% CI + Gray-out n<30 + Highlight Production
        dept_rows = []
        for dept, grp in fdf.groupby("department_name"):
            nt = len(grp)
            kt = int(grp["is_terminated"].sum())
            r, lo, hi = wilson_ci(kt, nt)
            dept_rows.append({"dept": dept, "n": nt, "k": kt, "rate": r * 100, "lo": (r - lo) * 100, "hi": (hi - r) * 100})
        ddf = pd.DataFrame(dept_rows).sort_values("rate", ascending=True)
        d_cols = [
            PAL["slate"] if r.n < 30 else (PAL["vermilion"] if r.rate > 35 else PAL["blue"])
            for r in ddf.itertuples()
        ]
        fig_d = go.Figure(
            go.Bar(
                x=ddf["rate"],
                y=[f"{r.dept} (n={r.n}{'*' if r.n < 30 else ''})" for r in ddf.itertuples()],
                orientation="h",
                marker_color=d_cols,
                error_x=dict(type="data", symmetric=False, array=ddf["hi"], arrayminus=ddf["lo"], color="#0F172A", thickness=1.3),
                text=[f"{r.rate:.1f}% ({r.k}/{r.n})" for r in ddf.itertuples()],
                textposition="outside",
            )
        )
        fig_d.add_vline(x=attr_r * 100, line_dash="dash", line_color="#334155")
        fig_d.update_xaxes(range=[0, 102], title="Attrition Rate (%) with Wilson 95% CI")
        _plotly_layout(
            fig_d,
            "Production Concentrates 79.8% of Exits at 39.7% Attrition",
            "Gray bars flag n < 30 small-sample cohorts with wide Wilson bounds",
        )
        c1.plotly_chart(fig_d, use_container_width=True)

        # Recruitment source bar with Wilson 95% CI
        src_rows = []
        for src, grp in fdf.groupby("recruitment_source"):
            nt = len(grp)
            kt = int(grp["is_terminated"].sum())
            r, lo, hi = wilson_ci(kt, nt)
            src_rows.append({"src": src, "n": nt, "k": kt, "rate": r * 100, "lo": (r - lo) * 100, "hi": (hi - r) * 100})
        sdf = pd.DataFrame(src_rows).sort_values("rate", ascending=True)
        s_cols = [
            PAL["slate"] if r.n < 30 else (PAL["vermilion"] if r.rate > 45 else (PAL["green"] if r.rate < 20 else PAL["navy"]))
            for r in sdf.itertuples()
        ]
        fig_s = go.Figure(
            go.Bar(
                x=sdf["rate"],
                y=[f"{r.src} (n={r.n}{'*' if r.n < 30 else ''})" for r in sdf.itertuples()],
                orientation="h",
                marker_color=s_cols,
                error_x=dict(type="data", symmetric=False, array=sdf["hi"], arrayminus=sdf["lo"], color="#0F172A", thickness=1.3),
                text=[f"{r.rate:.1f}%" for r in sdf.itertuples()],
                textposition="outside",
            )
        )
        fig_s.add_vline(x=attr_r * 100, line_dash="dash", line_color="#334155")
        fig_s.update_xaxes(range=[0, 118], title="Attrition Rate (%) with Wilson 95% CI")
        _plotly_layout(
            fig_s,
            "Google Search (61.2%) & Diversity Fair (55.2%) Triple Referral Risk",
            "Chi² = 42.20, p < 0.001, Cramér's V = 0.332 | Employee Referral is lowest (16.1%)",
        )
        c2.plotly_chart(fig_s, use_container_width=True)

        # Row 2: Kaplan-Meier Survival + Exit Reason Pareto
        c3, c4 = st.columns(2)
        fig_km = go.Figure()
        for label, mask, col in [
            ("Other Channels", ~fdf["is_diversity_job_fair"], PAL["navy"]),
            ("Diversity Job Fair", fdf["is_diversity_job_fair"], PAL["amber"]),
        ]:
            sub = fdf[mask]
            if len(sub) > 0:
                km = kaplan_meier_curve(sub["tenure_years"], sub["is_terminated"])
                fig_km.add_trace(
                    go.Scatter(
                        x=km["time"],
                        y=km["survival"] * 100,
                        mode="lines",
                        line_shape="hv",
                        line=dict(color=col, width=2.8),
                        name=f"{label} (n={len(sub)})",
                    )
                )
        fig_km.add_vline(x=5.0, line_dash="dot", line_color="#64748B")
        fig_km.update_yaxes(range=[30, 104], showgrid=True, gridcolor="#E2E8F0", title="Retention S(t) %")
        fig_km.update_xaxes(range=[0, 10.5], title="Tenure (Years from Hire Date)")
        _plotly_layout(
            fig_km,
            "Diversity Fair 5-Yr Retention Drops to 52.5% vs. 74.7% Others",
            "Right-censored Kaplan-Meier curves (Full dataset Log-Rank p = 0.040)",
        )
        c3.plotly_chart(fig_km, use_container_width=True)

        tr_df = (
            fdf[fdf["is_terminated"]]
            .groupby("term_reason")
            .agg(exits=("emp_id", "count"), payroll=("salary_usd", "sum"))
            .reset_index()
            .sort_values("exits", ascending=False)
            .head(10)
            .sort_values("exits", ascending=True)
        )
        ctrl = {"unhappy", "more money", "hours"}
        tr_cols = [PAL["vermilion"] if r in ctrl else PAL["slate"] for r in tr_df["term_reason"]]
        fig_tr = go.Figure(
            go.Bar(
                x=tr_df["exits"],
                y=tr_df["term_reason"],
                orientation="h",
                marker_color=tr_cols,
                text=[f"{r.exits} (${r.payroll/1000:.0f}k)" for r in tr_df.itertuples()],
                textposition="outside",
            )
        )
        fig_tr.update_xaxes(range=[0, max(tr_df["exits"].max() * 1.28, 5)] if not tr_df.empty else [0, 10], title="Terminated Employees")
        _plotly_layout(
            fig_tr,
            "33 Voluntary Exits Cited Controllable Pay, Hours, or Unhappiness",
            "Vermilion bars highlight directly addressable retention levers ($2.09M payroll)",
        )
        c4.plotly_chart(fig_tr, use_container_width=True)

    with tab2:
        c5, c6 = st.columns(2)
        fig_hist = go.Figure(
            go.Histogram(x=fdf["salary_usd"], nbinsx=24, marker_color=PAL["blue"], opacity=0.85, name="Employees")
        )
        fig_hist.add_vline(x=med_sal, line_color=PAL["navy"], line_width=2.2, annotation_text=f"Median ${med_sal:,.0f}", annotation_position="top right")
        fig_hist.add_vline(x=float(fdf["salary_usd"].mean()), line_color=PAL["amber"], line_dash="dash", annotation_text=f"Mean ${fdf['salary_usd'].mean():,.0f}", annotation_position="top left")
        fig_hist.update_xaxes(title="Annual Base Salary (USD)", tickprefix="$")
        fig_hist.update_yaxes(showgrid=True, gridcolor="#E2E8F0", title="Headcount")
        _plotly_layout(
            fig_hist,
            "Executive Right-Tail Skews Mean Above Median (Skew = 3.31)",
            "Report Median + IQR instead of Mean; Gini = 0.159 across full cohort",
        )
        c5.plotly_chart(fig_hist, use_container_width=True)

        pe = stats["pay_equity"]
        label_map = {
            "C(sex, Treatment('M'))[T.F]": "Female (vs. Male)",
            "is_nonwhite": "Non-White (vs. White)",
            "tenure_years": "Tenure (+1 Year)",
            "perf_score_num": "Perf Score (+1 Tier)",
            "C(role_family, Treatment('Production Technician'))[T.Sales]": "Role: Sales",
            "C(role_family, Treatment('Production Technician'))[T.Admin & Finance]": "Role: Admin & Finance",
            "C(role_family, Treatment('Production Technician'))[T.Operations & Prod Mgmt]": "Role: Ops & Prod Mgmt",
            "C(role_family, Treatment('Production Technician'))[T.Software Engineering]": "Role: Software Eng",
            "C(role_family, Treatment('Production Technician'))[T.IT & Data]": "Role: IT & Data",
        }
        coefs = sorted([c for c in pe["mincer_coefficients"] if c["term"] in label_map], key=lambda x: x["pct_effect"])
        fig_fp = go.Figure(
            go.Scatter(
                x=[c["pct_effect"] for c in coefs],
                y=[label_map[c["term"]] for c in coefs],
                mode="markers+text",
                marker=dict(
                    size=10,
                    color=[PAL["green"] if c["p_value_hc3"] < 0.05 else PAL["slate"] for c in coefs],
                ),
                error_x=dict(
                    type="data",
                    symmetric=False,
                    array=[c["ci_high_pct"] - c["pct_effect"] for c in coefs],
                    arrayminus=[c["pct_effect"] - c["ci_low_pct"] for c in coefs],
                    thickness=1.8,
                ),
                text=[f"{c['pct_effect']:+.1f}%" for c in coefs],
                textposition="top right",
            )
        )
        fig_fp.add_vline(x=0, line_dash="dash", line_color="#0F172A")
        fig_fp.update_xaxes(range=[-22, 135], title="Adjusted Salary Effect % vs. Production Tech (HC3 95% CI)")
        _plotly_layout(
            fig_fp,
            "Zero Residual Gender (+0.04%) or Race (+3.6%) Gap After Role Controls",
            f"Mincer log(Salary) OLS (Adj. R² = {pe['mincer_ols_adj_r2']:.3f}, Max VIF = {pe['mincer_max_vif']:.2f})",
        )
        c6.plotly_chart(fig_fp, use_container_width=True)

        st.subheader("Role Family & Sex Compensation Audit")
        pay_tbl = (
            fdf.groupby(["role_family", "sex"])
            .agg(
                headcount=("emp_id", "count"),
                median_salary=("salary_usd", "median"),
                p25=("salary_usd", lambda s: s.quantile(0.25)),
                p75=("salary_usd", lambda s: s.quantile(0.75)),
                total_payroll=("salary_usd", "sum"),
            )
            .reset_index()
        )
        pay_tbl["iqr"] = pay_tbl["p75"] - pay_tbl["p25"]
        st.dataframe(
            pay_tbl[["role_family", "sex", "headcount", "median_salary", "iqr", "total_payroll"]].round(0),
            use_container_width=True,
            hide_index=True,
        )

    with tab3:
        c7, c8 = st.columns(2)
        mgr_tbl = (
            fdf.groupby(["manager_name", "span_tier"])
            .agg(
                n=("emp_id", "count"),
                exits=("is_terminated", "sum"),
                median_engagement=("engagement_survey", "median"),
                median_absences=("absences", "median"),
            )
            .reset_index()
        )
        mgr_tbl["attr_pct"] = mgr_tbl["exits"] / mgr_tbl["n"] * 100.0
        mgr_tbl["sample_guardrail"] = np.where(mgr_tbl["n"] < 30, "Caution: n < 30", "Sufficient")

        p_ref = attr_r
        n_grid = np.linspace(1, max(25, int(mgr_tbl["n"].max()) + 2), 80)
        se_grid = np.sqrt(p_ref * (1 - p_ref) / n_grid)
        fig_fn = go.Figure()
        fig_fn.add_trace(go.Scatter(x=n_grid, y=np.minimum(1.0, p_ref + 1.96 * se_grid) * 100, mode="lines", line=dict(width=0), showlegend=False))
        fig_fn.add_trace(
            go.Scatter(
                x=n_grid,
                y=np.maximum(0.0, p_ref - 1.96 * se_grid) * 100,
                mode="lines",
                fill="tonexty",
                fillcolor="rgba(226, 232, 240, 0.55)",
                line=dict(width=0),
                name="95% Binomial Funnel",
            )
        )
        fig_fn.add_hline(y=p_ref * 100, line_dash="dash", line_color="#334155")
        m_cols = [
            PAL["vermilion"] if r.attr_pct > (p_ref + 1.96 * np.sqrt(p_ref * (1 - p_ref) / r.n)) * 100 else PAL["navy"]
            for r in mgr_tbl.itertuples()
        ]
        fig_fn.add_trace(
            go.Scatter(
                x=mgr_tbl["n"],
                y=mgr_tbl["attr_pct"],
                mode="markers",
                marker=dict(size=9 + mgr_tbl["n"] * 0.4, color=m_cols, line=dict(color="#FFFFFF", width=1)),
                text=[f"{r.manager_name}: {r.exits}/{r.n} ({r.attr_pct:.1f}%)" for r in mgr_tbl.itertuples()],
                hoverinfo="text",
                name="Managers",
            )
        )
        fig_fn.update_xaxes(title="Manager Headcount (n)")
        fig_fn.update_yaxes(range=[-4, 102], showgrid=True, gridcolor="#E2E8F0", title="Attrition Rate (%)")
        _plotly_layout(
            fig_fn,
            "3 Production Managers Exceed 95% Funnel (All Teams n < 30)",
            "Hover markers for manager details; orange markers exceed upper 95% binomial bound",
        )
        c7.plotly_chart(fig_fn, use_container_width=True)

        fig_eng = go.Figure()
        for status_val, col in [
            ("Active", PAL["navy"]),
            ("Voluntarily Terminated", PAL["amber"]),
            ("Terminated for Cause", PAL["vermilion"]),
        ]:
            sub_e = fdf.loc[fdf["employment_status"] == status_val, "engagement_survey"]
            if len(sub_e) > 0:
                fig_eng.add_trace(go.Box(y=sub_e, name=f"{status_val} (n={len(sub_e)})", marker_color=col, boxmean=False))
        fig_eng.update_yaxes(range=[0.8, 5.4], showgrid=True, gridcolor="#E2E8F0", title="Engagement Survey (1.0–5.0)")
        _plotly_layout(
            fig_eng,
            "Survey Scores Drop Only in For-Cause Exits (Med 3.79 vs. 4.29)",
            "Voluntary exits match Active engagement (Med 4.27) — proving annual surveys miss flight risk",
        )
        c8.plotly_chart(fig_eng, use_container_width=True)

        st.subheader("Manager Retention & Attendance Scorecard")
        st.dataframe(
            mgr_tbl.sort_values("attr_pct", ascending=False).round(1),
            use_container_width=True,
            hide_index=True,
        )


if __name__ == "__main__":
    main()
