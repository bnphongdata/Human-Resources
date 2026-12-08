"""Veteran-grade statistical forensics, survival analysis, and pay equity modeling.

Author: Bùi Nhất Phong (bnphongdata)
"""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from math import sqrt

import duckdb
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy import stats
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.preprocessing import StandardScaler
from statsmodels.stats.outliers_influence import variance_inflation_factor

from hr_analytics.config import DUCKDB_PATH, OUTPUTS_DIR


def robust_summary(values: Sequence[float] | np.ndarray) -> dict[str, float]:
    """Compute parametric and non-parametric distribution diagnostics."""
    arr = np.asarray(values, dtype=float)
    arr = arr[~np.isnan(arr)]
    if arr.size == 0:
        raise ValueError("Input array contains no non-NaN values.")

    q25, median, q75, p90, p99 = np.percentile(arr, [25, 50, 75, 90, 99])
    winsorized = stats.mstats.winsorize(arr, limits=(0.05, 0.05))
    return {
        "n": float(arr.size),
        "mean": float(np.mean(arr)),
        "std": float(np.std(arr, ddof=1)) if arr.size > 1 else 0.0,
        "median": float(median),
        "p25": float(q25),
        "p75": float(q75),
        "iqr": float(q75 - q25),
        "p90": float(p90),
        "p99": float(p99),
        "skewness": float(stats.skew(arr, bias=False)) if arr.size > 2 else 0.0,
        "winsorized_mean_5pct": float(np.mean(winsorized)),
    }


def mad_modified_zscore(
    values: Sequence[float] | np.ndarray, threshold: float = 3.5
) -> tuple[np.ndarray, np.ndarray]:
    """Return (modified_z_scores, is_outlier_mask) using Median Absolute Deviation."""
    arr = np.asarray(values, dtype=float)
    med = np.nanmedian(arr)
    mad = np.nanmedian(np.abs(arr - med))
    if mad == 0:
        z = np.zeros_like(arr, dtype=float)
        return z, np.zeros_like(arr, dtype=bool)
    mod_z = 0.6745 * (arr - med) / mad
    return mod_z, np.abs(mod_z) > threshold


def gini_coefficient(values: Sequence[float] | np.ndarray) -> float:
    """Compute Gini concentration index (0 = equality, 1 = total concentration)."""
    arr = np.asarray(values, dtype=float)
    arr = arr[~np.isnan(arr)]
    if arr.size == 0 or np.all(arr == 0):
        return 0.0
    if np.any(arr < 0):
        arr = arr - np.min(arr)
    arr = np.sort(arr)
    n = arr.size
    index = np.arange(1, n + 1, dtype=float)
    return float((2.0 * np.sum(index * arr)) / (n * np.sum(arr)) - (n + 1.0) / n)


def cliffs_delta(x: Sequence[float] | np.ndarray, y: Sequence[float] | np.ndarray) -> float:
    """Compute Cliff's Delta non-parametric effect size in [-1, 1] using rank U-stat."""
    a = np.asarray(x, dtype=float)
    b = np.asarray(y, dtype=float)
    a = a[~np.isnan(a)]
    b = b[~np.isnan(b)]
    if a.size == 0 or b.size == 0:
        raise ValueError("Both samples must be non-empty.")
    u_stat, _ = stats.mannwhitneyu(a, b, alternative="two-sided")
    return float((2.0 * u_stat) / (a.size * b.size) - 1.0)


def mann_whitney_with_effect(
    x: Sequence[float] | np.ndarray, y: Sequence[float] | np.ndarray
) -> dict[str, float | str]:
    """Run Mann-Whitney U test paired with Cliff's Delta effect size."""
    a = np.asarray(x, dtype=float)
    b = np.asarray(y, dtype=float)
    a = a[~np.isnan(a)]
    b = b[~np.isnan(b)]
    u_stat, p_val = stats.mannwhitneyu(a, b, alternative="two-sided")
    delta = float((2.0 * u_stat) / (a.size * b.size) - 1.0)
    abs_d = abs(delta)
    if abs_d < 0.147:
        mag = "negligible"
    elif abs_d < 0.33:
        mag = "small"
    elif abs_d < 0.474:
        mag = "medium"
    else:
        mag = "large"
    return {
        "u_statistic": float(u_stat),
        "p_value": float(p_val),
        "cliffs_delta": delta,
        "effect_magnitude": mag,
    }


def wilson_ci(successes: int, total: int, z: float = 1.96) -> tuple[float, float, float]:
    """Compute (rate, lower, upper) Wilson score confidence interval for proportions."""
    if total <= 0:
        return 0.0, 0.0, 0.0
    p = successes / total
    denom = 1.0 + (z**2) / total
    center = (p + (z**2) / (2.0 * total)) / denom
    half_width = (z * sqrt((p * (1.0 - p) + (z**2) / (4.0 * total)) / total)) / denom
    return p, max(0.0, center - half_width), min(1.0, center + half_width)


def benjamini_hochberg_fdr(
    p_values: Sequence[float], alpha: float = 0.05
) -> tuple[np.ndarray, np.ndarray]:
    """Return (adjusted_q_values, rejected_null_mask) via Benjamini-Hochberg FDR."""
    p = np.asarray(p_values, dtype=float)
    m = p.size
    if m == 0:
        return np.array([]), np.array([], dtype=bool)
    order = np.argsort(p)
    ranked_p = p[order]
    ranks = np.arange(1, m + 1, dtype=float)
    q_sorted = np.minimum.accumulate((ranked_p * m / ranks)[::-1])[::-1]
    q_sorted = np.clip(q_sorted, 0.0, 1.0)
    q_vals = np.empty_like(q_sorted)
    q_vals[order] = q_sorted
    return q_vals, q_vals <= alpha


def bootstrap_diff_ci(
    x: Sequence[float] | np.ndarray,
    y: Sequence[float] | np.ndarray,
    stat_fn: Callable[[np.ndarray], float] = np.median,
    n_boot: int = 3000,
    ci: float = 0.95,
    seed: int = 42,
) -> dict[str, float]:
    """Compute bootstrap confidence interval for stat_fn(x) - stat_fn(y)."""
    a = np.asarray(x, dtype=float)
    b = np.asarray(y, dtype=float)
    a = a[~np.isnan(a)]
    b = b[~np.isnan(b)]
    rng = np.random.default_rng(seed)
    diffs = np.empty(n_boot, dtype=float)
    for i in range(n_boot):
        boot_a = rng.choice(a, size=a.size, replace=True)
        boot_b = rng.choice(b, size=b.size, replace=True)
        diffs[i] = float(stat_fn(boot_a)) - float(stat_fn(boot_b))
    alpha = (1.0 - ci) / 2.0
    low, high = np.percentile(diffs, [100 * alpha, 100 * (1.0 - alpha)])
    observed = float(stat_fn(a)) - float(stat_fn(b))
    return {"observed_diff": observed, "ci_low": float(low), "ci_high": float(high)}


def kitagawa_mix_shift(
    weights_0: Sequence[float] | np.ndarray,
    rates_0: Sequence[float] | np.ndarray,
    weights_1: Sequence[float] | np.ndarray,
    rates_1: Sequence[float] | np.ndarray,
) -> dict[str, float]:
    """Decompose aggregate rate change into Pure Rate Effect vs. Mix-Shift Effect."""
    w0 = np.asarray(weights_0, dtype=float)
    r0 = np.asarray(rates_0, dtype=float)
    w1 = np.asarray(weights_1, dtype=float)
    r1 = np.asarray(rates_1, dtype=float)
    w0 = w0 / np.sum(w0)
    w1 = w1 / np.sum(w1)

    agg_0 = float(np.sum(w0 * r0))
    agg_1 = float(np.sum(w1 * r1))
    rate_effect = float(np.sum(0.5 * (w0 + w1) * (r1 - r0)))
    mix_effect = float(np.sum(0.5 * (r0 + r1) * (w1 - w0)))
    return {
        "agg_period_0": agg_0,
        "agg_period_1": agg_1,
        "total_change": agg_1 - agg_0,
        "pure_rate_effect": rate_effect,
        "mix_shift_effect": mix_effect,
    }


def kaplan_meier_curve(
    durations: Sequence[float] | np.ndarray, events: Sequence[bool | int] | np.ndarray
) -> pd.DataFrame:
    """Compute right-censored Kaplan-Meier survival curve with Greenwood 95% CI."""
    t = np.asarray(durations, dtype=float)
    e = np.asarray(events, dtype=int)
    order = np.argsort(t)
    t = t[order]
    e = e[order]

    unique_event_times = np.unique(t[e == 1])
    rows = [{"time": 0.0, "at_risk": int(t.size), "events": 0, "survival": 1.0, "ci_low": 1.0, "ci_high": 1.0}]
    surv = 1.0
    greenwood_sum = 0.0

    for tj in unique_event_times:
        n_risk = int(np.sum(t >= tj))
        d_events = int(np.sum((t == tj) & (e == 1)))
        if n_risk <= 0:
            continue
        surv *= 1.0 - d_events / n_risk
        if n_risk > d_events:
            greenwood_sum += d_events / (n_risk * (n_risk - d_events))
        se = surv * sqrt(greenwood_sum) if greenwood_sum > 0 else 0.0
        rows.append(
            {
                "time": float(tj),
                "at_risk": n_risk,
                "events": d_events,
                "survival": float(surv),
                "ci_low": float(max(0.0, surv - 1.96 * se)),
                "ci_high": float(min(1.0, surv + 1.96 * se)),
            }
        )
    return pd.DataFrame(rows)


def logrank_test_multigroup(
    durations: Sequence[float] | np.ndarray,
    events: Sequence[bool | int] | np.ndarray,
    groups: Sequence[str] | np.ndarray,
) -> dict[str, float]:
    """Compute k-sample Mantel-Cox Log-Rank chi-square statistic and p-value."""
    t = np.asarray(durations, dtype=float)
    e = np.asarray(events, dtype=int)
    g = np.asarray(groups)
    levels = np.unique(g)
    if levels.size < 2:
        return {"chi2": 0.0, "df": 0, "p_value": 1.0}

    event_times = np.unique(t[e == 1])
    k = levels.size
    observed = np.zeros(k, dtype=float)
    expected = np.zeros(k, dtype=float)
    cov = np.zeros((k, k), dtype=float)

    for tj in event_times:
        at_risk_total = float(np.sum(t >= tj))
        d_total = float(np.sum((t == tj) & (e == 1)))
        if at_risk_total <= 1.0:
            continue
        n_g = np.array([float(np.sum((t >= tj) & (g == lv))) for lv in levels])
        d_g = np.array([float(np.sum((t == tj) & (e == 1) & (g == lv))) for lv in levels])
        observed += d_g
        exp_g = d_total * (n_g / at_risk_total)
        expected += exp_g

        factor = d_total * (at_risk_total - d_total) / (at_risk_total**2 * (at_risk_total - 1.0))
        for i in range(k):
            for j in range(k):
                if i == j:
                    cov[i, j] += factor * n_g[i] * (at_risk_total - n_g[i])
                else:
                    cov[i, j] -= factor * n_g[i] * n_g[j]

    diff = observed[:-1] - expected[:-1]
    cov_sub = cov[:-1, :-1]
    chi2 = float(diff.T @ np.linalg.pinv(cov_sub) @ diff)
    df_val = int(k - 1)
    p_val = float(stats.chi2.sf(chi2, df_val))
    return {"chi2": chi2, "df": df_val, "p_value": p_val}


def cramers_v(contingency: np.ndarray) -> tuple[float, float, float]:
    """Return (chi2, p_value, bias_corrected_cramers_v) for a contingency table."""
    chi2, p_val, _, _ = stats.chi2_contingency(contingency)
    n = np.sum(contingency)
    r, k = contingency.shape
    phi2 = chi2 / n
    phi2_corr = max(0.0, phi2 - ((k - 1) * (r - 1)) / (n - 1))
    r_corr = r - ((r - 1) ** 2) / (n - 1)
    k_corr = k - ((k - 1) ** 2) / (n - 1)
    denom = min(k_corr - 1, r_corr - 1)
    v = sqrt(phi2_corr / denom) if denom > 0 else 0.0
    return float(chi2), float(p_val), float(v)


def run_statistical_suite() -> dict:
    """Execute full HR statistical suite on Gold DuckDB warehouse and export JSON."""
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DUCKDB_PATH), read_only=True)
    df = con.execute("""
        SELECT
            f.*,
            e.sex,
            e.marital_desc,
            e.citizen_desc,
            e.hispanic_latino,
            e.race_desc,
            e.state,
            e.age_band,
            e.age_at_snapshot,
            e.employment_status,
            e.performance_score,
            e.term_reason,
            e.is_active,
            e.hire_cohort,
            d.department_name,
            p.position_title,
            p.role_family,
            m.manager_name,
            m.team_headcount,
            m.span_tier,
            r.recruitment_source,
            r.is_diversity_job_fair
        FROM fact_employee_snapshot f
        JOIN dim_employee e ON f.employee_sk = e.employee_sk
        JOIN dim_department d ON f.dept_sk = d.dept_sk
        JOIN dim_position p ON f.position_sk = p.position_sk
        JOIN dim_manager m ON f.manager_sk = m.manager_sk
        JOIN dim_recruitment_source r ON f.source_sk = r.source_sk
    """).fetchdf()
    con.close()

    # 1. Distribution Forensics & Concentration
    dist_metrics = {
        "salary_usd": robust_summary(df["salary_usd"]),
        "tenure_years": robust_summary(df["tenure_years"]),
        "absences": robust_summary(df["absences"]),
        "engagement_survey": robust_summary(df["engagement_survey"]),
        "emp_satisfaction": robust_summary(df["emp_satisfaction"]),
        "days_late_last_30": robust_summary(df["days_late_last_30"]),
    }
    sal_sorted = np.sort(df["salary_usd"].to_numpy())
    n_emp = len(sal_sorted)
    total_payroll = float(np.sum(sal_sorted))
    dist_metrics["salary_concentration"] = {
        "gini": gini_coefficient(sal_sorted),
        "top_10pct_share": float(np.sum(sal_sorted[-max(1, int(0.10 * n_emp)) :]) / total_payroll),
        "top_20pct_share": float(np.sum(sal_sorted[-max(1, int(0.20 * n_emp)) :]) / total_payroll),
        "mad_outlier_count": int(df["is_salary_mad_outlier"].sum()),
        "total_payroll_usd": total_payroll,
    }

    # 2. Core Workforce KPIs
    n_total = len(df)
    n_term = int(df["is_terminated"].sum())
    n_vol = int(df["is_voluntary_term"].sum())
    n_cause = int(df["is_cause_term"].sum())
    n_active = int(df["is_active"].sum())
    attr_rate, attr_lo, attr_hi = wilson_ci(n_term, n_total)
    vol_rate, vol_lo, vol_hi = wilson_ci(n_vol, n_total)

    # Replacement cost sensitivity (transparent 50%, 100%, 150% salary range)
    termed_payroll = float(df.loc[df["is_terminated"], "salary_usd"].sum())
    active_payroll = float(df.loc[df["is_active"], "salary_usd"].sum())
    vol_payroll = float(df.loc[df["is_voluntary_term"], "salary_usd"].sum())

    kpis = {
        "total_employees": n_total,
        "active_employees": n_active,
        "terminated_employees": n_term,
        "voluntary_terminations": n_vol,
        "cause_terminations": n_cause,
        "attrition_rate": attr_rate,
        "attrition_wilson_95ci": [attr_lo, attr_hi],
        "voluntary_attrition_rate": vol_rate,
        "voluntary_wilson_95ci": [vol_lo, vol_hi],
        "total_payroll_usd": total_payroll,
        "active_payroll_usd": active_payroll,
        "terminated_salary_exposure_usd": termed_payroll,
        "voluntary_salary_exposure_usd": vol_payroll,
        "replacement_cost_low_50pct_usd": termed_payroll * 0.50,
        "replacement_cost_mid_100pct_usd": termed_payroll * 1.00,
        "replacement_cost_high_150pct_usd": termed_payroll * 1.50,
    }

    # 3. Department & Recruitment Source Attrition Breakdown + Wilson CI + Chi2/Cramer's V
    dept_rows = []
    for dept, grp in df.groupby("department_name"):
        nt = int(len(grp))
        kt = int(grp["is_terminated"].sum())
        kv = int(grp["is_voluntary_term"].sum())
        rate, lo, hi = wilson_ci(kt, nt)
        dept_rows.append(
            {
                "department": dept,
                "n": nt,
                "small_sample_flag": nt < 30,
                "terminated": kt,
                "voluntary": kv,
                "cause": kt - kv,
                "attrition_rate": rate,
                "wilson_low": lo,
                "wilson_high": hi,
                "median_salary": float(grp["salary_usd"].median()),
                "iqr_salary": float(grp["salary_usd"].quantile(0.75) - grp["salary_usd"].quantile(0.25)),
                "median_engagement": float(grp["engagement_survey"].median()),
                "median_absences": float(grp["absences"].median()),
            }
        )
    dept_ct = pd.crosstab(df["department_name"], df["is_terminated"]).to_numpy()
    dept_chi2, dept_p, dept_v = cramers_v(dept_ct)

    src_rows = []
    for src, grp in df.groupby("recruitment_source"):
        nt = int(len(grp))
        kt = int(grp["is_terminated"].sum())
        rate, lo, hi = wilson_ci(kt, nt)
        src_rows.append(
            {
                "recruitment_source": src,
                "n": nt,
                "small_sample_flag": nt < 30,
                "terminated": kt,
                "attrition_rate": rate,
                "wilson_low": lo,
                "wilson_high": hi,
                "median_tenure_years": float(grp["tenure_years"].median()),
                "median_salary": float(grp["salary_usd"].median()),
            }
        )
    src_ct = pd.crosstab(df["recruitment_source"], df["is_terminated"]).to_numpy()
    src_chi2, src_p, src_v = cramers_v(src_ct)

    # 4. Active vs Terminated Hypothesis Tests + BH FDR
    active_df = df[df["is_active"]]
    term_df = df[df["is_terminated"]]
    vol_df = df[df["is_voluntary_term"]]
    cause_df = df[df["is_cause_term"]]

    metrics_to_compare = [
        "salary_usd",
        "tenure_years",
        "engagement_survey",
        "emp_satisfaction",
        "absences",
        "days_late_last_30",
        "special_projects_count",
        "age_at_snapshot",
    ]
    raw_pvals = []
    group_tests = []
    for col in metrics_to_compare:
        mw = mann_whitney_with_effect(term_df[col], active_df[col])
        boot = bootstrap_diff_ci(term_df[col], active_df[col], stat_fn=np.median, n_boot=3000)
        raw_pvals.append(float(mw["p_value"]))
        group_tests.append(
            {
                "metric": col,
                "active_median": float(active_df[col].median()),
                "active_iqr": float(active_df[col].quantile(0.75) - active_df[col].quantile(0.25)),
                "terminated_median": float(term_df[col].median()),
                "terminated_iqr": float(term_df[col].quantile(0.75) - term_df[col].quantile(0.25)),
                "voluntary_median": float(vol_df[col].median()),
                "cause_median": float(cause_df[col].median()),
                "median_diff_term_minus_active": boot["observed_diff"],
                "boot_95ci_low": boot["ci_low"],
                "boot_95ci_high": boot["ci_high"],
                **mw,
            }
        )
    qvals, rejected = benjamini_hochberg_fdr(raw_pvals, alpha=0.05)
    for row, qv, rej in zip(group_tests, qvals, rejected, strict=True):
        row["fdr_q_value"] = float(qv)
        row["fdr_significant"] = bool(rej)

    # 5. Pay Equity Forensics (Raw Non-Parametric + Mincer OLS with HC3 SEs + VIF)
    f_sal = df.loc[df["sex"] == "F", "salary_usd"]
    m_sal = df.loc[df["sex"] == "M", "salary_usd"]
    gender_mw = mann_whitney_with_effect(f_sal, m_sal)
    gender_boot_med = bootstrap_diff_ci(f_sal, m_sal, stat_fn=np.median, n_boot=3000)
    gender_boot_mean = bootstrap_diff_ci(f_sal, m_sal, stat_fn=np.mean, n_boot=3000)

    df["is_nonwhite"] = (df["race_desc"] != "White").astype(int)
    w_sal = df.loc[df["is_nonwhite"] == 0, "salary_usd"]
    nw_sal = df.loc[df["is_nonwhite"] == 1, "salary_usd"]
    race_mw = mann_whitney_with_effect(nw_sal, w_sal)
    race_boot_med = bootstrap_diff_ci(nw_sal, w_sal, stat_fn=np.median, n_boot=3000)

    df["log_salary"] = np.log(df["salary_usd"])
    # Exclude special_projects_count due to structural collinearity with IT & Data (VIF = 16.08)
    formula = (
        "log_salary ~ C(sex, Treatment('M')) + is_nonwhite + "
        "C(role_family, Treatment('Production Technician')) + "
        "tenure_years + perf_score_num"
    )
    ols_model = smf.ols(formula=formula, data=df).fit(cov_type="HC3")

    # VIF check on design matrix
    exog = ols_model.model.exog
    exog_names = ols_model.model.exog_names
    vifs = {}
    for idx, name in enumerate(exog_names):
        if name == "Intercept":
            continue
        vifs[name] = float(variance_inflation_factor(exog, idx))

    ols_coefs = []
    conf_int = ols_model.conf_int()
    for name in ols_model.params.index:
        if name == "Intercept":
            continue
        beta = float(ols_model.params[name])
        ci_l, ci_h = float(conf_int.loc[name, 0]), float(conf_int.loc[name, 1])
        ols_coefs.append(
            {
                "term": name,
                "beta_log": beta,
                "pct_effect": float((np.exp(beta) - 1.0) * 100.0),
                "ci_low_pct": float((np.exp(ci_l) - 1.0) * 100.0),
                "ci_high_pct": float((np.exp(ci_h) - 1.0) * 100.0),
                "p_value_hc3": float(ols_model.pvalues[name]),
                "vif": vifs.get(name, 1.0),
            }
        )

    pay_equity = {
        "raw_gender_female_n": int(len(f_sal)),
        "raw_gender_male_n": int(len(m_sal)),
        "female_median_salary": float(f_sal.median()),
        "male_median_salary": float(m_sal.median()),
        "female_mean_salary": float(f_sal.mean()),
        "male_mean_salary": float(m_sal.mean()),
        "raw_median_diff_f_minus_m": gender_boot_med["observed_diff"],
        "raw_median_diff_95ci": [gender_boot_med["ci_low"], gender_boot_med["ci_high"]],
        "raw_mean_diff_f_minus_m": gender_boot_mean["observed_diff"],
        "raw_mean_diff_95ci": [gender_boot_mean["ci_low"], gender_boot_mean["ci_high"]],
        "gender_mann_whitney": gender_mw,
        "nonwhite_n": int(len(nw_sal)),
        "white_n": int(len(w_sal)),
        "nonwhite_median_salary": float(nw_sal.median()),
        "white_median_salary": float(w_sal.median()),
        "race_median_diff_nw_minus_w": race_boot_med["observed_diff"],
        "race_median_diff_95ci": [race_boot_med["ci_low"], race_boot_med["ci_high"]],
        "race_mann_whitney": race_mw,
        "mincer_ols_r2": float(ols_model.rsquared),
        "mincer_ols_adj_r2": float(ols_model.rsquared_adj),
        "mincer_max_vif": float(max(vifs.values())),
        "mincer_coefficients": ols_coefs,
    }

    # 6. Kitagawa Mix-Shift Decomposition (Early 2006-2012 vs Recent 2013-2018 across Departments)
    early = df[df["hire_cohort"] == "2006-2012 (Early)"]
    recent = df[df["hire_cohort"] == "2013-2018 (Recent)"]
    depts_all = sorted(df["department_name"].unique())
    w0, r0, w1, r1 = [], [], [], []
    kitagawa_strata = []
    for d in depts_all:
        e_sub = early[early["department_name"] == d]
        rec_sub = recent[recent["department_name"] == d]
        w0_d = len(e_sub) / len(early)
        w1_d = len(rec_sub) / len(recent)
        r0_d = float(e_sub["is_terminated"].mean()) if len(e_sub) > 0 else 0.0
        r1_d = float(rec_sub["is_terminated"].mean()) if len(rec_sub) > 0 else 0.0
        w0.append(w0_d)
        r0.append(r0_d)
        w1.append(w1_d)
        r1.append(r1_d)
        kitagawa_strata.append(
            {
                "department": d,
                "early_n": int(len(e_sub)),
                "early_weight": w0_d,
                "early_rate": r0_d,
                "recent_n": int(len(rec_sub)),
                "recent_weight": w1_d,
                "recent_rate": r1_d,
            }
        )
    kitagawa = {
        "early_n": int(len(early)),
        "recent_n": int(len(recent)),
        **kitagawa_mix_shift(w0, r0, w1, r1),
        "strata": kitagawa_strata,
    }

    # 7. Kaplan-Meier Survival & Log-Rank Tests
    km_overall = kaplan_meier_curve(df["tenure_years"], df["is_terminated"])
    # Compare Production vs Sales vs IT/Tech (grouping Software Eng + IT/IS + Admin/Exec for stable strata)
    df["survival_dept_group"] = np.where(
        df["department_name"] == "Production",
        "Production",
        np.where(df["department_name"] == "Sales", "Sales", "IT / Eng / Admin"),
    )
    lr_dept = logrank_test_multigroup(df["tenure_years"], df["is_terminated"], df["survival_dept_group"])
    lr_div = logrank_test_multigroup(
        df["tenure_years"],
        df["is_terminated"],
        np.where(df["is_diversity_job_fair"], "Diversity Job Fair", "Other Channels"),
    )
    df["perf_tier_group"] = np.where(
        df["perf_score_num"] <= 2, "Needs Improvement / PIP", "Fully Meets / Exceeds"
    )
    lr_perf = logrank_test_multigroup(
        df["tenure_years"],
        df["is_terminated"],
        df["perf_tier_group"],
    )

    def _surv_at(km_df: pd.DataFrame, yr: float) -> float:
        sub = km_df[km_df["time"] <= yr]
        return float(sub["survival"].iloc[-1]) if not sub.empty else 1.0

    km_summary = {
        "overall": {
            "s_1yr": _surv_at(km_overall, 1.0),
            "s_2yr": _surv_at(km_overall, 2.0),
            "s_3yr": _surv_at(km_overall, 3.0),
            "s_5yr": _surv_at(km_overall, 5.0),
        },
        "by_dept_group": {},
        "by_diversity_fair": {},
        "by_perf_tier": {},
        "logrank_dept_group": lr_dept,
        "logrank_diversity_fair": lr_div,
        "logrank_perf_tier": lr_perf,
    }
    for col, key_out in [
        ("survival_dept_group", "by_dept_group"),
        ("is_diversity_job_fair", "by_diversity_fair"),
        ("perf_tier_group", "by_perf_tier"),
    ]:
        for val, grp in df.groupby(col):
            km_g = kaplan_meier_curve(grp["tenure_years"], grp["is_terminated"])
            label = (
                "Diversity Job Fair" if val is True else ("Other Channels" if val is False else str(val))
            )
            km_summary[key_out][label] = {
                "n": int(len(grp)),
                "events": int(grp["is_terminated"].sum()),
                "s_1yr": _surv_at(km_g, 1.0),
                "s_3yr": _surv_at(km_g, 3.0),
                "s_5yr": _surv_at(km_g, 5.0),
            }

    # 8. Attrition Logistic Model (Stratified 5-Fold CV ROC-AUC — behavioral + org drivers)
    # Exclude post-outcome features like term_reason; use features known during tenure
    feature_df = pd.DataFrame(
        {
            "log_salary": np.log(df["salary_usd"]),
            "engagement_survey": df["engagement_survey"],
            "emp_satisfaction": df["emp_satisfaction"],
            "absences": df["absences"],
            "days_late_last_30": df["days_late_last_30"],
            "special_projects_count": df["special_projects_count"],
            "perf_score_num": df["perf_score_num"],
            "is_production": (df["department_name"] == "Production").astype(int),
            "is_diversity_fair": df["is_diversity_job_fair"].astype(int),
            "age_at_snapshot": df["age_at_snapshot"],
        }
    )
    X = StandardScaler().fit_transform(feature_df)
    y = df["is_terminated"].astype(int).to_numpy()
    clf = LogisticRegression(max_iter=1000, random_state=42)
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    oof_probs = cross_val_predict(clf, X, y, cv=cv, method="predict_proba")[:, 1]
    cv_auc = float(roc_auc_score(y, oof_probs))
    clf.fit(X, y)
    logit_odds = [
        {"feature": col, "std_coef": float(c), "odds_ratio_per_1sd": float(np.exp(c))}
        for col, c in zip(feature_df.columns, clf.coef_[0], strict=True)
    ]

    # 9. Manager Scorecard & TermReason Breakdown
    mgr_rows = []
    for mgr, grp in df.groupby("manager_name"):
        nt = int(len(grp))
        kt = int(grp["is_terminated"].sum())
        rate, lo, hi = wilson_ci(kt, nt)
        mgr_rows.append(
            {
                "manager_name": mgr,
                "n": nt,
                "small_sample_flag": nt < 30,
                "terminated": kt,
                "attrition_rate": rate,
                "wilson_low": lo,
                "wilson_high": hi,
                "median_engagement": float(grp["engagement_survey"].median()),
                "median_absences": float(grp["absences"].median()),
            }
        )

    term_reasons = (
        df[df["is_terminated"]]
        .groupby("term_reason")
        .agg(count=("emp_id", "count"), payroll_usd=("salary_usd", "sum"))
        .reset_index()
        .sort_values("count", ascending=False)
        .to_dict(orient="records")
    )

    # 10. Experimentation Power / MDE (for 90-Day Holdout Stay-Interview Pilot on Active N=207)
    # Two-sided z-test MDE for 100 vs 100 active employees (e.g., 50/50 split on N=207) at baseline 18% annual/2yr hazard
    p0 = 0.25  # illustrative 24-month baseline turnover risk in Production/high-risk
    n_arm = 103
    z_alpha = 1.96
    z_beta = 0.8416  # 80% power
    mde_pp = (z_alpha + z_beta) * sqrt(2 * p0 * (1 - p0) / n_arm)

    experiment_design = {
        "active_pool_n": n_active,
        "recommended_design": "Cluster / Stepped-Wedge Holdout or 50/50 Randomized Stay-Interview Trial on Active Pool",
        "arm_size_50_50": n_arm,
        "alpha": 0.05,
        "power": 0.80,
        "assumed_baseline_risk": p0,
        "mde_percentage_points": round(mde_pp * 100, 1),
        "note": "With N=207 active staff (~103 per arm), a single-site 50/50 RCT only detects large >=16.9 pp drops at 80% power; therefore pair any 15% holdout with CUPED (pre-period absences/engagement covariate) or multi-quarter stepped-wedge DiD.",
    }

    results = {
        "kpis": kpis,
        "distributions": dist_metrics,
        "department_attrition": sorted(dept_rows, key=lambda x: x["attrition_rate"], reverse=True),
        "department_chi2": {"chi2": dept_chi2, "p_value": dept_p, "cramers_v": dept_v},
        "recruitment_source_attrition": sorted(
            src_rows, key=lambda x: x["attrition_rate"], reverse=True
        ),
        "recruitment_source_chi2": {"chi2": src_chi2, "p_value": src_p, "cramers_v": src_v},
        "active_vs_terminated_tests": group_tests,
        "pay_equity": pay_equity,
        "kitagawa_mix_shift": kitagawa,
        "survival_km_summary": km_summary,
        "attrition_logistic_cv": {"cv_roc_auc_5fold": cv_auc, "standardized_odds": logit_odds},
        "manager_scorecard": sorted(mgr_rows, key=lambda x: x["attrition_rate"], reverse=True),
        "termination_reasons": term_reasons,
        "experiment_design": experiment_design,
    }

    (OUTPUTS_DIR / "statistical_results.json").write_text(
        json.dumps(results, indent=2), encoding="utf-8"
    )
    return results
