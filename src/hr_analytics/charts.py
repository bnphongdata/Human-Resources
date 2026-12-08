"""Generate 200-DPI executive visualizations with strict Visual Grammar standards.

Author: Bùi Nhất Phong (bnphongdata)
"""

from __future__ import annotations

import json

import duckdb
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd

from hr_analytics.config import DUCKDB_PATH, FIGURES_DIR, OUTPUTS_DIR, PALETTE
from hr_analytics.stats_rigor import kaplan_meier_curve


def _style_setup() -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 10,
            "axes.titlesize": 12,
            "axes.titleweight": "bold",
            "axes.edgecolor": "#CBD5E1",
            "axes.linewidth": 0.8,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "grid.color": "#E2E8F0",
            "grid.linestyle": "--",
            "grid.linewidth": 0.6,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
        }
    )


def _load_fact_and_stats() -> tuple[pd.DataFrame, dict]:
    con = duckdb.connect(str(DUCKDB_PATH), read_only=True)
    df = con.execute("""
        SELECT
            f.*,
            e.sex, e.race_desc, e.employment_status, e.performance_score,
            e.term_reason, e.is_active, e.hire_cohort,
            d.department_name, p.position_title, p.role_family,
            m.manager_name, r.recruitment_source, r.is_diversity_job_fair
        FROM fact_employee_snapshot f
        JOIN dim_employee e ON f.employee_sk = e.employee_sk
        JOIN dim_department d ON f.dept_sk = d.dept_sk
        JOIN dim_position p ON f.position_sk = p.position_sk
        JOIN dim_manager m ON f.manager_sk = m.manager_sk
        JOIN dim_recruitment_source r ON f.source_sk = r.source_sk
    """).fetchdf()
    con.close()
    stats_data = json.loads((OUTPUTS_DIR / "statistical_results.json").read_text(encoding="utf-8"))
    return df, stats_data


def _plot_01_salary_and_dept(df: pd.DataFrame, stats_data: dict) -> None:
    sal_dist = stats_data["distributions"]["salary_usd"]
    conc = stats_data["distributions"]["salary_concentration"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.5, 5.6), dpi=200)
    fig.subplots_adjust(wspace=0.42, top=0.82, bottom=0.14)

    # Panel 1: Salary Histogram + Robust Estimators
    bins = np.arange(40000, 260000, 10000)
    ax1.hist(df["salary_usd"], bins=bins, color=PALETTE["teal"], alpha=0.82, edgecolor="white")
    ax1.axvline(sal_dist["median"], color=PALETTE["navy"], lw=2.2, ls="-", label=f"Median: ${sal_dist['median']:,.0f}")
    ax1.axvline(sal_dist["winsorized_mean_5pct"], color=PALETTE["green"], lw=2.0, ls="--", label=f"5% Wins. Mean: ${sal_dist['winsorized_mean_5pct']:,.0f}")
    ax1.axvline(sal_dist["mean"], color=PALETTE["amber"], lw=2.0, ls="-.", label=f"Mean: ${sal_dist['mean']:,.0f}")
    ax1.axvline(sal_dist["p90"], color=PALETTE["crimson"], lw=1.8, ls=":", label=f"P90: ${sal_dist['p90']:,.0f}")
    ax1.xaxis.set_major_formatter(mtick.FuncFormatter(lambda x, _: f"${int(x/1000)}k"))
    ax1.set_xlabel("Annual Base Salary (USD)")
    ax1.set_ylabel("Employee Headcount")
    ax1.set_title("Right-Skewed Salary Distribution (Skew = 3.31)", loc="left", pad=8)
    ax1.grid(axis="y", alpha=0.6)
    ax1.legend(loc="upper right", frameon=True, facecolor="white", edgecolor="#CBD5E1", fontsize=8.5)
    ax1.text(
        0.97,
        0.54,
        f"n = 311 | IQR = ${sal_dist['iqr']:,.0f}\nGini = {conc['gini']:.3f}\nTop 20% Share = {conc['top_20pct_share']*100:.1f}%\nMAD Outliers = {conc['mad_outlier_count']}",
        transform=ax1.transAxes,
        ha="right",
        va="top",
        fontsize=8.5,
        parse_math=False,
        bbox=dict(boxstyle="round,pad=0.4", facecolor="#F8FAFC", edgecolor="#CBD5E1"),
    )

    # Panel 2: Department Headcount (Active vs Terminated)
    dept_df = pd.DataFrame(stats_data["department_attrition"]).sort_values("n", ascending=True)
    dept_df["active"] = dept_df["n"] - dept_df["terminated"]
    y_pos = np.arange(len(dept_df))
    ax2.barh(y_pos, dept_df["active"], color=PALETTE["navy"], label="Active (n=207)")
    ax2.barh(
        y_pos,
        dept_df["terminated"],
        left=dept_df["active"],
        color=PALETTE["crimson"],
        alpha=0.85,
        label="Terminated (n=104)",
    )
    ax2.set_yticks(y_pos)
    ax2.set_yticklabels(dept_df["department"])
    ax2.set_xlabel("Total Historical Headcount")
    ax2.set_xlim(0, 265)
    ax2.set_title("Headcount & Median Pay by Department", loc="left", pad=8)
    ax2.grid(axis="x", alpha=0.6)
    ax2.legend(loc="lower right", frameon=True, facecolor="white", edgecolor="#CBD5E1", fontsize=8.5)

    for idx, row in enumerate(dept_df.itertuples()):
        ax2.text(
            row.n + 3,
            idx,
            f"n={row.n} | Med ${row.median_salary/1000:.1f}k ({row.attrition_rate*100:.0f}% term)",
            va="center",
            fontsize=8.3,
            color="#1E293B",
        )

    fig.suptitle(
        "Production Holds 67% of Workforce at Lowest Median Pay ($59.5k) While Executive Tail Skews Mean",
        fontsize=13.5,
        fontweight="bold",
        x=0.06,
        ha="left",
        y=0.95,
    )
    fig.text(
        0.06,
        0.895,
        "Workforce compensation forensics (n = 311, total payroll $21.47M USD, snapshot 2019-02-28).",
        fontsize=10,
        color="#475569",
    )
    fig.savefig(FIGURES_DIR / "01_workforce_overview_salary_distribution.png", bbox_inches="tight", dpi=200)
    plt.close(fig)


def _plot_02_attrition_dept_source(stats_data: dict) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.5, 5.8), dpi=200)
    fig.subplots_adjust(wspace=0.38, top=0.81, bottom=0.14)

    # Panel 1: Department Attrition with Wilson 95% CI
    d_df = pd.DataFrame(stats_data["department_attrition"]).sort_values("attrition_rate", ascending=True)
    y1 = np.arange(len(d_df))
    colors1 = [PALETTE["slate"] if flag else PALETTE["crimson"] if r > 0.35 else PALETTE["teal"]
               for flag, r in zip(d_df["small_sample_flag"], d_df["attrition_rate"], strict=True)]
    ax1.barh(y1, d_df["attrition_rate"] * 100, color=colors1, alpha=0.88)
    err_low1 = (d_df["attrition_rate"] - d_df["wilson_low"]) * 100
    err_hi1 = (d_df["wilson_high"] - d_df["attrition_rate"]) * 100
    ax1.errorbar(
        d_df["attrition_rate"] * 100,
        y1,
        xerr=[err_low1, err_hi1],
        fmt="none",
        ecolor="#0F172A",
        elinewidth=1.3,
        capsize=3,
    )
    ax1.axvline(33.44, color="#334155", ls="--", lw=1.2, label="Company Avg (33.4%)")
    ax1.set_yticks(y1)
    ax1.set_yticklabels([f"{r.department} (n={r.n}{'*' if r.small_sample_flag else ''})" for r in d_df.itertuples()])
    ax1.set_xlim(0, 95)
    ax1.set_xlabel("Attrition Rate (%) with Wilson 95% CI")
    ax1.set_title("By Department (Chi² p = 0.024, Cramér's V = 0.16)", loc="left", pad=8)
    ax1.grid(axis="x", alpha=0.6)
    ax1.legend(loc="lower right", fontsize=8.5)
    for idx, r in enumerate(d_df.itertuples()):
        ax1.text(r.wilson_high * 100 + 1.5, idx, f"{r.attrition_rate*100:.1f}%", va="center", fontsize=8.5)

    # Panel 2: Recruitment Source Attrition with Wilson 95% CI
    s_df = pd.DataFrame(stats_data["recruitment_source_attrition"])
    # Exclude n <= 2 tiny noise channels or keep and annotate clearly? Keep all, sort ascending!
    s_df = s_df.sort_values("attrition_rate", ascending=True)
    y2 = np.arange(len(s_df))
    colors2 = [PALETTE["slate"] if flag else (PALETTE["crimson"] if r > 0.45 else PALETTE["navy"])
               for flag, r in zip(s_df["small_sample_flag"], s_df["attrition_rate"], strict=True)]
    ax2.barh(y2, s_df["attrition_rate"] * 100, color=colors2, alpha=0.88)
    err_low2 = (s_df["attrition_rate"] - s_df["wilson_low"]) * 100
    err_hi2 = (s_df["wilson_high"] - s_df["attrition_rate"]) * 100
    ax2.errorbar(
        s_df["attrition_rate"] * 100,
        y2,
        xerr=[err_low2, err_hi2],
        fmt="none",
        ecolor="#0F172A",
        elinewidth=1.3,
        capsize=3,
    )
    ax2.axvline(33.44, color="#334155", ls="--", lw=1.2, label="Company Avg (33.4%)")
    ax2.set_yticks(y2)
    ax2.set_yticklabels([f"{r.recruitment_source} (n={r.n}{'*' if r.small_sample_flag else ''})" for r in s_df.itertuples()])
    ax2.set_xlim(0, 118)
    ax2.set_xlabel("Attrition Rate (%) with Wilson 95% CI")
    ax2.set_title("By Hiring Channel (Chi² p < 0.001, Cramér's V = 0.33)", loc="left", pad=8)
    ax2.grid(axis="x", alpha=0.6)
    ax2.legend(loc="lower right", fontsize=8.5)
    for idx, r in enumerate(s_df.itertuples()):
        pos_x = 102.0 if r.attrition_rate >= 0.99 else min(105.0, r.wilson_high * 100 + 1.5)
        ax2.text(pos_x, idx, f"{r.attrition_rate*100:.1f}%", va="center", fontsize=8.5)

    fig.suptitle(
        "Attrition Spikes in Production (39.7%) and Google Search / Diversity Fair Channels (>55%)",
        fontsize=13.5,
        fontweight="bold",
        x=0.06,
        ha="left",
        y=0.95,
    )
    fig.text(
        0.06,
        0.895,
        "*Gray bars indicate n < 30 small-sample cohorts with wide Wilson 95% confidence bounds; avoid over-interpreting point rates.",
        fontsize=9.5,
        color="#475569",
    )
    fig.savefig(FIGURES_DIR / "02_attrition_by_department_and_source.png", bbox_inches="tight", dpi=200)
    plt.close(fig)


def _plot_03_kaplan_meier(df: pd.DataFrame, stats_data: dict) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.5), dpi=200)
    fig.subplots_adjust(wspace=0.25, top=0.81, bottom=0.14)

    df["survival_dept_group"] = np.where(
        df["department_name"] == "Production",
        "Production",
        np.where(df["department_name"] == "Sales", "Sales", "IT / Eng / Admin"),
    )
    dept_colors = {
        "Production": PALETTE["crimson"],
        "IT / Eng / Admin": PALETTE["teal"],
        "Sales": PALETTE["green"],
    }
    for grp_name, col in dept_colors.items():
        sub = df[df["survival_dept_group"] == grp_name]
        km = kaplan_meier_curve(sub["tenure_years"], sub["is_terminated"])
        ax1.step(km["time"], km["survival"] * 100, where="post", lw=2.2, color=col, label=f"{grp_name} (n={len(sub)})")
        if grp_name == "Production":
            ax1.fill_between(km["time"], km["ci_low"] * 100, km["ci_high"] * 100, step="post", color=col, alpha=0.12)

    lr_d = stats_data["survival_km_summary"]["logrank_dept_group"]
    ax1.set_ylim(30, 103)
    ax1.set_xlim(0, 10.5)
    ax1.set_xlabel("Tenure (Years from Hire Date)")
    ax1.set_ylabel("Retention Probability S(t) (%)")
    ax1.set_title(f"KM Retention by Dept Group (Log-Rank p = {lr_d['p_value']:.3f})", loc="left", pad=8)
    ax1.grid(True, alpha=0.5)
    ax1.legend(loc="lower left", frameon=True, facecolor="white", edgecolor="#CBD5E1")

    # Panel 2: Diversity Job Fair vs Other Channels
    div_colors = {
        "Other Channels": PALETTE["navy"],
        "Diversity Job Fair": PALETTE["amber"],
    }
    df["channel_group"] = np.where(df["is_diversity_job_fair"], "Diversity Job Fair", "Other Channels")
    for grp_name, col in div_colors.items():
        sub = df[df["channel_group"] == grp_name]
        km = kaplan_meier_curve(sub["tenure_years"], sub["is_terminated"])
        ax2.step(km["time"], km["survival"] * 100, where="post", lw=2.3, color=col, label=f"{grp_name} (n={len(sub)})")
        ax2.fill_between(km["time"], km["ci_low"] * 100, km["ci_high"] * 100, step="post", color=col, alpha=0.14)

    lr_c = stats_data["survival_km_summary"]["logrank_diversity_fair"]
    ax2.axvline(5.0, color="#64748B", ls=":", lw=1.2)
    ax2.annotate(
        "5-Yr Retention Gap:\n74.7% vs. 52.5% (-22.2 pp)",
        xy=(5.0, 52.5),
        xytext=(5.4, 42.0),
        arrowprops=dict(arrowstyle="->", color="#334155"),
        fontsize=9,
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#FFFBEB", edgecolor=PALETTE["amber"]),
    )
    ax2.set_ylim(30, 103)
    ax2.set_xlim(0, 10.5)
    ax2.set_xlabel("Tenure (Years from Hire Date)")
    ax2.set_ylabel("Retention Probability S(t) (%)")
    ax2.set_title(f"KM Retention by Hiring Channel (Log-Rank p = {lr_c['p_value']:.3f})", loc="left", pad=8)
    ax2.grid(True, alpha=0.5)
    ax2.legend(loc="lower left", frameon=True, facecolor="white", edgecolor="#CBD5E1")

    fig.suptitle(
        "Right-Censored Survival Curves Confirm Steeper 5-Year Attrition in Production & Diversity Fair Hires",
        fontsize=13.5,
        fontweight="bold",
        x=0.06,
        ha="left",
        y=0.95,
    )
    fig.text(
        0.06,
        0.895,
        "Kaplan-Meier survival estimates right-censored at snapshot 2019-02-28 (n = 311, 104 termination events).",
        fontsize=10,
        color="#475569",
    )
    fig.savefig(FIGURES_DIR / "03_kaplan_meier_survival_curves.png", bbox_inches="tight", dpi=200)
    plt.close(fig)


def _plot_04_pay_equity(df: pd.DataFrame, stats_data: dict) -> None:
    pe = stats_data["pay_equity"]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.5, 5.6), dpi=200)
    fig.subplots_adjust(wspace=0.35, top=0.81, bottom=0.14)

    # Panel 1: Boxplots of Salary by Sex (capped x/y at 150k for visibility, annotate Executive)
    f_sal = df.loc[df["sex"] == "F", "salary_usd"]
    m_sal = df.loc[df["sex"] == "M", "salary_usd"]
    bp = ax1.boxplot(
        [f_sal, m_sal],
        positions=[1, 2],
        widths=0.45,
        patch_artist=True,
        showfliers=True,
        flierprops=dict(marker="o", markersize=4, alpha=0.45, markerfacecolor=PALETTE["slate"]),
        medianprops=dict(color="#0F172A", linewidth=2.2),
    )
    bp["boxes"][0].set_facecolor(PALETTE["teal"])
    bp["boxes"][0].set_alpha(0.75)
    bp["boxes"][1].set_facecolor(PALETTE["navy"])
    bp["boxes"][1].set_alpha(0.75)
    ax1.set_xticks([1, 2])
    ax1.set_xticklabels([f"Female (n={pe['raw_gender_female_n']})", f"Male (n={pe['raw_gender_male_n']})"])
    ax1.yaxis.set_major_formatter(mtick.FuncFormatter(lambda y, _: f"${int(y/1000)}k"))
    ax1.set_ylabel("Annual Base Salary (USD)")
    ax1.set_title(
        f"Raw Gender Comparison (MW p = {pe['gender_mann_whitney']['p_value']:.3f}, Cliff's δ = {pe['gender_mann_whitney']['cliffs_delta']:.3f})",
        loc="left",
        pad=8,
    )
    ax1.grid(axis="y", alpha=0.5)
    ax1.text(1, pe["female_median_salary"] + 6000, f"Med: ${pe['female_median_salary']:,.0f}", ha="center", fontsize=8.8, fontweight="bold")
    ax1.text(2, pe["male_median_salary"] + 6000, f"Med: ${pe['male_median_salary']:,.0f}", ha="center", fontsize=8.8, fontweight="bold")
    ax1.text(
        0.5,
        0.93,
        f"Raw Median Diff (F - M): -${abs(pe['raw_median_diff_f_minus_m']):,.0f}\n95% Boot CI: [-${abs(pe['raw_median_diff_95ci'][0]):,.0f}, +${pe['raw_median_diff_95ci'][1]:,.0f}]",
        transform=ax1.transAxes,
        ha="center",
        va="top",
        fontsize=8.5,
        parse_math=False,
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#F8FAFC", edgecolor="#CBD5E1"),
    )

    # Panel 2: Mincer OLS HC3 Forest Plot (exclude Executive n=1 extreme CI for clean scale, note it)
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
    terms = [c for c in pe["mincer_coefficients"] if c["term"] in label_map]
    terms = sorted(terms, key=lambda x: x["pct_effect"])
    y_pos = np.arange(len(terms))
    pcts = [t["pct_effect"] for t in terms]
    lo_err = [t["pct_effect"] - t["ci_low_pct"] for t in terms]
    hi_err = [t["ci_high_pct"] - t["pct_effect"] for t in terms]
    cols = [PALETTE["green"] if t["p_value_hc3"] < 0.05 else PALETTE["slate"] for t in terms]

    ax2.axvline(0, color="#0F172A", lw=1.1, ls="--")
    for idx, (pct, le, he, col) in enumerate(zip(pcts, lo_err, hi_err, cols, strict=True)):
        ax2.errorbar(pct, idx, xerr=[[le], [he]], fmt="o", color=col, ecolor=col, elinewidth=1.8, capsize=3.5, markersize=6.5)
    ax2.set_yticks(y_pos)
    ax2.set_yticklabels([label_map[t["term"]] for t in terms])
    ax2.set_xlabel("Adjusted Salary Effect (% vs. Baseline, HC3 95% CI)")
    ax2.set_xlim(-25, 165)
    ax2.set_title(f"Mincer log(Salary) OLS (Adj. R² = {pe['mincer_ols_adj_r2']:.2f}, Max VIF = {pe['mincer_max_vif']:.2f})", loc="left", pad=8)
    ax2.grid(axis="x", alpha=0.5)
    for idx, t in enumerate(terms):
        sig_lbl = f"p={t['p_value_hc3']:.2f}" if t["p_value_hc3"] >= 0.01 else "p<0.001"
        ax2.text(t["ci_high_pct"] + 3, idx, f"{t['pct_effect']:+.1f}% ({sig_lbl})", va="center", fontsize=8.2)

    gender_coef = next(c for c in pe["mincer_coefficients"] if "sex" in c["term"])
    race_coef = next(c for c in pe["mincer_coefficients"] if c["term"] == "is_nonwhite")
    fig.suptitle(
        f"Zero Statistically Significant Gender ({gender_coef['pct_effect']:+.1f}%) or Race ({race_coef['pct_effect']:+.1f}%) Pay Gap After Role-Family Controls",
        fontsize=13.5,
        fontweight="bold",
        x=0.06,
        ha="left",
        y=0.95,
    )
    fig.text(
        0.06,
        0.895,
        "Role family explains >53% of salary variance (vs. Production Technician baseline); Executive (n=1, $250k) omitted from right-panel axis.",
        fontsize=9.5,
        color="#475569",
    )
    fig.savefig(FIGURES_DIR / "04_compensation_equity_and_drivers.png", bbox_inches="tight", dpi=200)
    plt.close(fig)


def _plot_05_engagement_and_reasons(df: pd.DataFrame, stats_data: dict) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.5, 5.6), dpi=200)
    fig.subplots_adjust(wspace=0.38, top=0.81, bottom=0.14)

    # Panel 1: Engagement Survey by Employment Status
    statuses = ["Active", "Voluntarily Terminated", "Terminated for Cause"]
    data_eng = [df.loc[df["employment_status"] == st, "engagement_survey"] for st in statuses]
    bp = ax1.boxplot(
        data_eng,
        positions=[1, 2, 3],
        widths=0.45,
        patch_artist=True,
        medianprops=dict(color="#0F172A", linewidth=2.2),
    )
    st_cols = [PALETTE["navy"], PALETTE["amber"], PALETTE["crimson"]]
    for box, col in zip(bp["boxes"], st_cols, strict=True):
        box.set_facecolor(col)
        box.set_alpha(0.78)
    ax1.set_xticks([1, 2, 3])
    ax1.set_xticklabels(["Active\n(n=207)", "Voluntarily Term.\n(n=88)", "Term. for Cause\n(n=16*)"])
    ax1.set_ylabel("Engagement Survey Score (1.0 - 5.0)")
    ax1.set_ylim(0.8, 5.5)
    ax1.set_title("Engagement Drops Only in For-Cause Exits", loc="left", pad=8)
    ax1.grid(axis="y", alpha=0.5)
    for i, s_vals in enumerate(data_eng, start=1):
        med = float(s_vals.median())
        ax1.text(i, med + 0.12, f"Med: {med:.2f}", ha="center", fontsize=8.8, fontweight="bold")

    # Panel 2: Top 10 Termination Reasons
    tr = pd.DataFrame(stats_data["termination_reasons"]).head(10).sort_values("count", ascending=True)
    y_pos = np.arange(len(tr))
    highlight = {"unhappy", "more money", "hours"}
    bar_cols = [PALETTE["crimson"] if r in highlight else PALETTE["teal"] for r in tr["term_reason"]]
    ax2.barh(y_pos, tr["count"], color=bar_cols, alpha=0.88)
    ax2.set_yticks(y_pos)
    ax2.set_yticklabels(tr["term_reason"])
    ax2.set_xlabel("Terminated Employees (Count)")
    ax2.set_xlim(0, 26)
    ax2.set_title("Top 10 Recorded Exit Reasons (n = 104 Total Exits)", loc="left", pad=8)
    ax2.grid(axis="x", alpha=0.5)
    for idx, r in enumerate(tr.itertuples()):
        ax2.text(r.count + 0.4, idx, f"{r.count} (${r.payroll_usd/1000:.0f}k)", va="center", fontsize=8.4)

    fig.suptitle(
        "Aggregate Survey Scores Mask Voluntary Attrition: 33 Exits Cited Pay, Hours, or Unhappiness",
        fontsize=13.5,
        fontweight="bold",
        x=0.06,
        ha="left",
        y=0.95,
    )
    fig.text(
        0.06,
        0.895,
        "Red bars highlight controllable dissatisfaction reasons ('unhappy' + 'more money' + 'hours' = 33 of 88 voluntary exits, $2.09M payroll).",
        fontsize=9.5,
        color="#475569",
    )
    fig.savefig(FIGURES_DIR / "05_engagement_absences_performance_matrix.png", bbox_inches="tight", dpi=200)
    plt.close(fig)


def _plot_06_kitagawa_and_managers(stats_data: dict) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.5, 5.6), dpi=200)
    fig.subplots_adjust(wspace=0.28, top=0.81, bottom=0.14)

    # Panel 1: Kitagawa Mix-Shift Waterfall / Bridge
    kt = stats_data["kitagawa_mix_shift"]
    labels = ["Early Cohort\n(2006-2012, n=150)", "Pure Rate\nEffect", "Dept Mix-Shift\nEffect", "Recent Cohort\n(2013-2018, n=161)"]
    v0 = kt["agg_period_0"] * 100
    rate_eff = kt["pure_rate_effect"] * 100
    mix_eff = kt["mix_shift_effect"] * 100
    v1 = kt["agg_period_1"] * 100

    bottoms = [0.0, v0 + rate_eff, v1, 0.0]
    heights = [v0, abs(rate_eff), abs(mix_eff), v1]
    cols = [PALETTE["navy"], PALETTE["green"], PALETTE["teal"], PALETTE["amber"]]
    x = np.arange(len(labels))
    ax1.bar(x, heights, bottom=bottoms, color=cols, width=0.55, alpha=0.88)
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, fontsize=9)
    ax1.set_ylabel("Cohort Attrition Rate (%)")
    ax1.set_ylim(0, 68)
    ax1.set_title("Kitagawa Cohort Shift: Rate vs. Composition", loc="left", pad=8)
    ax1.grid(axis="y", alpha=0.5)
    ax1.text(0, v0 + 1.5, f"{v0:.1f}%", ha="center", fontweight="bold", fontsize=9.5)
    ax1.text(1, v0 + 1.5, f"{rate_eff:+.1f} pp", ha="center", fontweight="bold", fontsize=9.5, color=PALETTE["green"])
    ax1.text(2, v0 + rate_eff + 1.5, f"{mix_eff:+.1f} pp", ha="center", fontweight="bold", fontsize=9.5, color=PALETTE["teal"])
    ax1.text(3, v1 + 1.5, f"{v1:.1f}%", ha="center", fontweight="bold", fontsize=9.5)

    # Panel 2: Manager Span vs Attrition Rate Funnel Plot
    mgr_df = pd.DataFrame(stats_data["manager_scorecard"])
    p_bar = stats_data["kpis"]["attrition_rate"]
    n_grid = np.linspace(2, 25, 100)
    se_grid = np.sqrt(p_bar * (1 - p_bar) / n_grid)
    upper_95 = np.minimum(1.0, p_bar + 1.96 * se_grid) * 100
    lower_95 = np.maximum(0.0, p_bar - 1.96 * se_grid) * 100

    ax2.fill_between(n_grid, lower_95, upper_95, color="#E2E8F0", alpha=0.65, label="95% Binomial Funnel Band")
    ax2.axhline(p_bar * 100, color="#334155", ls="--", lw=1.2, label=f"Company Avg ({p_bar*100:.1f}%)")

    # Identify points outside or high-volume outliers
    for row in mgr_df.itertuples():
        se = np.sqrt(p_bar * (1 - p_bar) / row.n)
        is_high = row.attrition_rate > (p_bar + 1.96 * se)
        col = PALETTE["crimson"] if is_high else (PALETTE["green"] if row.attrition_rate < max(0.0, p_bar - 1.96 * se) else PALETTE["navy"])
        ax2.scatter(row.n, row.attrition_rate * 100, s=55 + row.n * 4, color=col, alpha=0.85, edgecolors="white", zorder=4)

    # Custom collision-free annotations for key managers
    ax2.annotate(
        "Amy Dunn & Webster Butler\n(each 13/21 = 61.9%)",
        xy=(21, 61.9),
        xytext=(13.2, 68.0),
        arrowprops=dict(arrowstyle="->", color="#334155", lw=0.9),
        fontsize=8.0,
        bbox=dict(boxstyle="round,pad=0.25", facecolor="#FFF7ED", edgecolor=PALETTE["crimson"], alpha=0.9),
    )
    ax2.annotate(
        "Kissy Sullivan (12/22 = 54.5%)",
        xy=(22, 54.5),
        xytext=(11.5, 51.5),
        arrowprops=dict(arrowstyle="->", color="#334155", lw=0.9),
        fontsize=8.0,
    )
    ax2.annotate(
        "Lynn Daneault (1/13)",
        xy=(13, 7.7),
        xytext=(6.2, 11.5),
        arrowprops=dict(arrowstyle="->", color="#334155", lw=0.9),
        fontsize=8.0,
    )
    ax2.annotate(
        "Peter Monroe (1/14)",
        xy=(14, 7.1),
        xytext=(15.5, 2.0),
        arrowprops=dict(arrowstyle="->", color="#334155", lw=0.9),
        fontsize=8.0,
    )

    ax2.set_xlim(1, 24.5)
    ax2.set_ylim(-5, 95)
    ax2.set_xlabel("Manager Team Size (Historical Headcount n)")
    ax2.set_ylabel("Manager Attrition Rate (%)")
    ax2.set_title("Manager Attrition Funnel (All Managers n < 30)", loc="left", pad=8)
    ax2.grid(True, alpha=0.5)
    ax2.legend(loc="upper right", fontsize=8.5)

    fig.suptitle(
        "90% of Cohort Attrition Drop Is Rate/Censoring Effect; 3 Production Managers Exceed 95% Funnel",
        fontsize=13.5,
        fontweight="bold",
        x=0.06,
        ha="left",
        y=0.95,
    )
    fig.text(
        0.06,
        0.895,
        "Left: Recent hires (2013-2018) reflect both lower hazard & shorter observation window. Right: Red markers exceed 95% binomial bounds.",
        fontsize=9.5,
        color="#475569",
    )
    fig.savefig(FIGURES_DIR / "06_manager_and_tenure_risk_profile.png", bbox_inches="tight", dpi=200)
    plt.close(fig)


def generate_all_charts() -> list[str]:
    """Build all 6 executive 200-DPI PNG charts in reports/figures/."""
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    _style_setup()
    df, stats_data = _load_fact_and_stats()
    _plot_01_salary_and_dept(df, stats_data)
    _plot_02_attrition_dept_source(stats_data)
    _plot_03_kaplan_meier(df, stats_data)
    _plot_04_pay_equity(df, stats_data)
    _plot_05_engagement_and_reasons(df, stats_data)
    _plot_06_kitagawa_and_managers(stats_data)
    return sorted(p.name for p in FIGURES_DIR.glob("*.png"))
