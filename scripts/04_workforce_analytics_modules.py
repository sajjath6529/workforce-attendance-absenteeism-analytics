"""
Advanced Workforce Analytics Modules:
  1. Employee Absenteeism Risk Analysis (Bradford Factor & Monthly Risk Transitions)
  2. Overtime & Workload Imbalance Analysis (with statistical correlation & causation caveat)
  3. Department Benchmarking (8-metric transparent scoring & ranking)
  4. Automated Data-Driven HR Business Recommendations
  5. Complete 365-Day Attendance Calendar Grid (Present / Absent / Leave / Weekend / Holiday)

Note: Bradford Factor is a rule-based HR risk indicator, NOT a machine-learning prediction.
"""

from __future__ import annotations

import os
import numpy as np
import pandas as pd
from scipy.stats import pearsonr


CLEAN_DIR = os.path.join("data", "cleaned")


def classify_bradford(score: float) -> str:
    if score >= 900:
        return "High Risk"
    if score >= 400:
        return "Watchlist"
    return "Normal"


def build_monthly_risk_progression(
    att_df: pd.DataFrame, emp_df: pd.DataFrame, dim_date: pd.DataFrame
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Track cumulative Bradford Factor & risk tier transitions month-over-month."""
    att = att_df.merge(
        dim_date[["date_key", "month_num", "month_name", "year_month"]],
        left_on="attendance_date",
        right_on="date_key",
        how="left",
    ).sort_values(["employee_id", "attendance_date"])

    att["prev_absent"] = (
        att.groupby("employee_id")["is_absent"].shift(1).fillna(0).astype(int)
    )
    att["new_spell"] = ((att["is_absent"] == 1) & (att["prev_absent"] == 0)).astype(int)

    monthly_emp = (
        att.groupby(["employee_id", "department", "month_num", "month_name", "year_month"], as_index=False)
        .agg(
            month_absent_days=("is_absent", "sum"),
            month_new_spells=("new_spell", "sum"),
        )
        .sort_values(["employee_id", "month_num"])
    )

    monthly_emp["cum_absent_days"] = monthly_emp.groupby("employee_id")["month_absent_days"].cumsum()
    monthly_emp["cum_spells"] = monthly_emp.groupby("employee_id")["month_new_spells"].cumsum()
    monthly_emp["cum_bradford_score"] = (
        (monthly_emp["cum_spells"] ** 2) * monthly_emp["cum_absent_days"]
    )
    monthly_emp["risk_tier"] = monthly_emp["cum_bradford_score"].apply(classify_bradford)
    monthly_emp["prev_tier"] = monthly_emp.groupby("employee_id")["risk_tier"].shift(1).fillna("Normal")

    tier_rank = {"Normal": 0, "Watchlist": 1, "High Risk": 2}
    cur_r = monthly_emp["risk_tier"].map(tier_rank)
    prev_r = monthly_emp["prev_tier"].map(tier_rank)
    monthly_emp["risk_transition"] = np.select(
        [cur_r > prev_r, cur_r < prev_r],
        ["Escalated", "Improved"],
        default="Unchanged",
    )

    # Merge employee name & shift
    monthly_emp = monthly_emp.merge(
        emp_df[["employee_id", "full_name", "shift"]], on="employee_id", how="left"
    )

    # Department-level risk summary (full year)
    final_month = monthly_emp[monthly_emp["month_num"] == 12]
    dept_risk = (
        final_month.groupby("department", as_index=False)
        .agg(
            total_employees=("employee_id", "count"),
            high_risk_count=("risk_tier", lambda s: int((s == "High Risk").sum())),
            watchlist_count=("risk_tier", lambda s: int((s == "Watchlist").sum())),
            normal_count=("risk_tier", lambda s: int((s == "Normal").sum())),
            avg_bradford_score=("cum_bradford_score", "mean"),
            max_bradford_score=("cum_bradford_score", "max"),
            total_unplanned_days=("cum_absent_days", "sum"),
            total_absence_spells=("cum_spells", "sum"),
        )
    )
    dept_risk["avg_bradford_score"] = dept_risk["avg_bradford_score"].round(1)
    dept_risk["at_risk_pct"] = (
        ((dept_risk["high_risk_count"] + dept_risk["watchlist_count"]) / dept_risk["total_employees"]) * 100
    ).round(1)
    dept_risk = dept_risk.sort_values("high_risk_count", ascending=False).reset_index(drop=True)

    return monthly_emp, dept_risk


def build_overtime_workload_analysis(
    att_df: pd.DataFrame, emp_sum: pd.DataFrame, dim_date: pd.DataFrame
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, float]]:
    """Compute employee OT outliers, workload imbalance, and OT-vs-absence lag correlation."""
    ot_df = emp_sum[
        [
            "employee_id",
            "full_name",
            "department",
            "role",
            "shift",
            "location",
            "worked_days",
            "total_net_hours",
            "total_overtime_hours",
            "absent_days",
            "bradford_score",
            "risk_tier",
        ]
    ].copy()

    ot_mean = ot_df["total_overtime_hours"].mean()
    ot_std = ot_df["total_overtime_hours"].std(ddof=0) or 1.0
    p90 = ot_df["total_overtime_hours"].quantile(0.90)

    ot_df["ot_z_score"] = ((ot_df["total_overtime_hours"] - ot_mean) / ot_std).round(2)
    ot_df["ot_share_of_hours_pct"] = (
        (ot_df["total_overtime_hours"] / ot_df["total_net_hours"].clip(lower=1)) * 100
    ).round(2)
    ot_df["is_high_overtime"] = (ot_df["total_overtime_hours"] >= p90) | (ot_df["ot_z_score"] >= 1.5)
    ot_df["workload_flag"] = np.where(
        ot_df["is_high_overtime"],
        "High Overtime Outlier",
        np.where(ot_df["total_overtime_hours"] >= ot_mean, "Above Average", "Balanced"),
    )
    ot_df = ot_df.sort_values("total_overtime_hours", ascending=False).reset_index(drop=True)

    # Monthly lag: prior-month OT vs next-month unplanned absence
    att_m = att_df.merge(
        dim_date[["date_key", "month_num"]], left_on="attendance_date", right_on="date_key", how="left"
    )
    emp_m = (
        att_m.groupby(["employee_id", "department", "month_num"], as_index=False)
        .agg(
            month_ot_hours=("overtime_hours", "sum"),
            next_month_unplanned_pct=("is_absent", lambda s: s.mean() * 100.0),
            next_month_absent_days=("is_absent", "sum"),
        )
        .sort_values(["employee_id", "month_num"])
    )
    emp_m["prev_month_ot_hours"] = emp_m.groupby("employee_id")["month_ot_hours"].shift(1)
    valid_lag = emp_m.dropna(subset=["prev_month_ot_hours"]).copy()

    valid_lag["prev_month_ot_bucket"] = pd.cut(
        valid_lag["prev_month_ot_hours"],
        bins=[-0.01, 0.0, 10.0, 18.0, 200.0],
        labels=["0 hrs (No OT)", "1-10 hrs (Moderate)", "11-18 hrs (Elevated)", ">18 hrs (Heavy OT)"],
    ).astype(str)

    lag_summary = (
        valid_lag.groupby("prev_month_ot_bucket", as_index=False)
        .agg(
            employee_months=("employee_id", "count"),
            avg_prev_month_ot=("prev_month_ot_hours", "mean"),
            avg_next_month_unplanned_pct=("next_month_unplanned_pct", "mean"),
            avg_next_month_absent_days=("next_month_absent_days", "mean"),
        )
    )
    bucket_order = {"0 hrs (No OT)": 1, "1-10 hrs (Moderate)": 2, "11-18 hrs (Elevated)": 3, ">18 hrs (Heavy OT)": 4}
    lag_summary["sort_order"] = lag_summary["prev_month_ot_bucket"].map(bucket_order)
    lag_summary = lag_summary.sort_values("sort_order").drop(columns=["sort_order"]).reset_index(drop=True)
    lag_summary["avg_prev_month_ot"] = lag_summary["avg_prev_month_ot"].round(2)
    lag_summary["avg_next_month_unplanned_pct"] = lag_summary["avg_next_month_unplanned_pct"].round(2)
    lag_summary["avg_next_month_absent_days"] = lag_summary["avg_next_month_absent_days"].round(3)

    r_val, p_val = pearsonr(valid_lag["prev_month_ot_hours"], valid_lag["next_month_unplanned_pct"])
    stats_info = {
        "ot_mean": round(float(ot_mean), 2),
        "ot_std": round(float(ot_std), 2),
        "ot_p90": round(float(p90), 2),
        "high_ot_employees": int(ot_df["is_high_overtime"].sum()),
        "lag_pearson_r": round(float(r_val), 4),
        "lag_p_value": round(float(p_val), 4),
    }
    return ot_df, lag_summary, stats_info


def build_department_benchmarking(
    att_df: pd.DataFrame, emp_sum: pd.DataFrame, leaves_df: pd.DataFrame
) -> pd.DataFrame:
    """Compare all 6 departments across 8 core metrics and compute an explainable composite rank."""
    dept_att = (
        att_df.groupby("department", as_index=False)
        .agg(
            headcount=("employee_id", "nunique"),
            scheduled_logs=("attendance_id", "count"),
            worked_days=("is_worked_day", "sum"),
            absent_days=("is_absent", "sum"),
            leave_days=("is_on_leave", "sum"),
            late_days=("is_late", "sum"),
            wfh_days=("is_wfh", "sum"),
            avg_net_hours=("net_working_hours", lambda s: s[s > 0].mean()),
            total_overtime_hours=("overtime_hours", "sum"),
        )
    )
    dept_att["attendance_rate_pct"] = ((dept_att["worked_days"] / dept_att["scheduled_logs"]) * 100).round(2)
    dept_att["absenteeism_rate_pct"] = (
        ((dept_att["absent_days"] + dept_att["leave_days"]) / dept_att["scheduled_logs"]) * 100
    ).round(2)
    dept_att["unplanned_absence_pct"] = ((dept_att["absent_days"] / dept_att["scheduled_logs"]) * 100).round(2)
    dept_att["late_arrival_pct"] = ((dept_att["late_days"] / dept_att["worked_days"]) * 100).round(2)
    dept_att["wfh_share_pct"] = ((dept_att["wfh_days"] / dept_att["worked_days"]) * 100).round(2)
    dept_att["avg_net_hours"] = dept_att["avg_net_hours"].round(2)
    dept_att["total_overtime_hours"] = dept_att["total_overtime_hours"].round(1)
    dept_att["ot_hours_per_employee"] = (dept_att["total_overtime_hours"] / dept_att["headcount"]).round(1)

    # Leave utilization
    dept_lv = (
        leaves_df.groupby("department", as_index=False)
        .agg(
            total_leave_requests=("leave_id", "count"),
            approved_leaves=("approval_status", lambda s: int((s == "Approved").sum())),
        )
    )
    dept_lv["leave_approval_rate_pct"] = (
        (dept_lv["approved_leaves"] / dept_lv["total_leave_requests"]) * 100
    ).round(1)

    # Risk counts
    dept_risk = (
        emp_sum.groupby("department", as_index=False)
        .agg(
            high_risk_count=("risk_tier", lambda s: int((s == "High Risk").sum())),
            watchlist_count=("risk_tier", lambda s: int((s == "Watchlist").sum())),
            avg_bradford_score=("bradford_score", "mean"),
        )
    )
    dept_risk["risk_employee_count"] = dept_risk["high_risk_count"] + dept_risk["watchlist_count"]
    dept_risk["avg_bradford_score"] = dept_risk["avg_bradford_score"].round(1)

    bench = dept_att.merge(dept_lv, on="department", how="left").merge(dept_risk, on="department", how="left")
    bench["leave_days_per_employee"] = (bench["approved_leaves"] / bench["headcount"]).round(1)
    bench["at_risk_pct"] = ((bench["risk_employee_count"] / bench["headcount"]) * 100).round(1)

    # Explainable Min-Max Composite Score (0-100):
    # 35% Attendance Rate + 20% Low Unplanned Absence + 15% Low Late Rate + 15% Low At-Risk % + 15% Balanced OT/Emp
    def norm_good(s: pd.Series, higher_is_better: bool = True) -> pd.Series:
        rng = s.max() - s.min()
        if rng == 0:
            return pd.Series(100.0, index=s.index)
        scaled = (s - s.min()) / rng * 100.0
        return scaled if higher_is_better else (100.0 - scaled)

    bench["benchmark_score"] = (
        0.35 * norm_good(bench["attendance_rate_pct"], True)
        + 0.20 * norm_good(bench["unplanned_absence_pct"], False)
        + 0.15 * norm_good(bench["late_arrival_pct"], False)
        + 0.15 * norm_good(bench["at_risk_pct"], False)
        + 0.15 * norm_good(bench["ot_hours_per_employee"], False)
    ).round(1)

    bench["performance_rank"] = bench["benchmark_score"].rank(ascending=False, method="dense").astype(int)
    bench = bench.sort_values("performance_rank").reset_index(drop=True)

    # Transparent classification tags
    ot_per_emp_median = bench["ot_hours_per_employee"].median()
    att_median = bench["attendance_rate_pct"].median()

    def tag_dept(row: pd.Series) -> str:
        tags = []
        if row["performance_rank"] == 1:
            tags.append("Best Performing")
        if row["performance_rank"] == len(bench):
            tags.append("Needs Improvement")
        if row["ot_hours_per_employee"] > ot_per_emp_median * 1.10:
            tags.append("High Overtime")
        if row["attendance_rate_pct"] < att_median - 1.0:
            tags.append("Attendance Challenge")
        return " | ".join(tags) if tags else "Solid / Stable"

    bench["benchmark_status"] = bench.apply(tag_dept, axis=1)
    return bench


def generate_hr_recommendations(
    att_df: pd.DataFrame,
    emp_df: pd.DataFrame,
    emp_sum: pd.DataFrame,
    leaves_df: pd.DataFrame,
    dim_date: pd.DataFrame,
    bench: pd.DataFrame,
    ot_stats: dict[str, float],
) -> pd.DataFrame:
    """Dynamically generate HR recommendations strictly from observed dataset metrics."""
    recs = []
    rec_id = 1

    org_att = round(att_df["is_worked_day"].mean() * 100, 2)
    org_unpl = round(att_df["is_absent"].mean() * 100, 2)
    org_late = round((att_df["is_late"].sum() / att_df["is_worked_day"].sum()) * 100, 2)
    org_ot_per_emp = round(att_df["overtime_hours"].sum() / emp_df["employee_id"].nunique(), 1)

    # Rule 1: Departments with high absenteeism / below-benchmark attendance
    for _, row in bench.iterrows():
        if row["attendance_rate_pct"] < 93.5 or row["unplanned_absence_pct"] > org_unpl * 1.25:
            recs.append(
                {
                    "rec_id": f"HR-{rec_id:02d}",
                    "focus_area": "Absenteeism & Attendance",
                    "scope": row["department"],
                    "priority": "High",
                    "observed_metric": (
                        f"Attendance {row['attendance_rate_pct']}% vs {org_att}% org avg; "
                        f"Unplanned absence {row['unplanned_absence_pct']}% vs {org_unpl}% org avg"
                    ),
                    "recommendation": (
                        f"Conduct structured absence-pattern review in {row['department']} and hold "
                        f"return-to-work check-ins for employees with repeat unplanned spells."
                    ),
                }
            )
            rec_id += 1

    # Rule 2: Departments with elevated overtime per employee
    for _, row in bench.iterrows():
        if row["ot_hours_per_employee"] > org_ot_per_emp * 1.15:
            recs.append(
                {
                    "rec_id": f"HR-{rec_id:02d}",
                    "focus_area": "Workload & Overtime",
                    "scope": row["department"],
                    "priority": "High" if row["ot_hours_per_employee"] > 80 else "Medium",
                    "observed_metric": (
                        f"{row['ot_hours_per_employee']} OT hrs/employee ({row['total_overtime_hours']:,.1f} total hrs) "
                        f"vs {org_ot_per_emp} org avg"
                    ),
                    "recommendation": (
                        f"Audit sprint/shift capacity and redistribute workload in {row['department']} "
                        f"to reduce sustained overtime concentration."
                    ),
                }
            )
            rec_id += 1

    # Rule 3: Frequent late arrivals
    for _, row in bench.iterrows():
        if row["late_arrival_pct"] > org_late * 1.15:
            recs.append(
                {
                    "rec_id": f"HR-{rec_id:02d}",
                    "focus_area": "Punctuality & Scheduling",
                    "scope": row["department"],
                    "priority": "Medium",
                    "observed_metric": f"Late arrival rate {row['late_arrival_pct']}% vs {org_late}% org avg",
                    "recommendation": (
                        f"Review shift start times, commute constraints, and flexible grace-window policies "
                        f"for {row['department']}."
                    ),
                }
            )
            rec_id += 1

    # Rule 4: Shift gap (Night vs Morning)
    shift_stats = (
        att_df.groupby("shift")
        .agg(att=("is_worked_day", "mean"), unpl=("is_absent", "mean"))
    )
    if "Night" in shift_stats.index and "Morning" in shift_stats.index:
        night_att = round(shift_stats.loc["Night", "att"] * 100, 2)
        morn_att = round(shift_stats.loc["Morning", "att"] * 100, 2)
        night_unpl = round(shift_stats.loc["Night", "unpl"] * 100, 2)
        morn_unpl = round(shift_stats.loc["Morning", "unpl"] * 100, 2)
        if night_unpl > morn_unpl * 1.4:
            recs.append(
                {
                    "rec_id": f"HR-{rec_id:02d}",
                    "focus_area": "Shift Welfare",
                    "scope": "Night Shift",
                    "priority": "High",
                    "observed_metric": (
                        f"Night shift attendance {night_att}% (unplanned {night_unpl}%) vs "
                        f"Morning {morn_att}% (unplanned {morn_unpl}%)"
                    ),
                    "recommendation": (
                        "Gather Night-shift employee feedback, review shift rotation equity, and evaluate "
                        "sleep/wellness support or night-shift allowances."
                    ),
                }
            )
            rec_id += 1

    # Rule 5: High-risk Bradford concentration
    for _, row in bench.iterrows():
        if row["at_risk_pct"] >= 28.0:
            recs.append(
                {
                    "rec_id": f"HR-{rec_id:02d}",
                    "focus_area": "Absenteeism Risk Watchlist",
                    "scope": row["department"],
                    "priority": "High",
                    "observed_metric": (
                        f"{row['risk_employee_count']} of {row['headcount']} employees ({row['at_risk_pct']}%) "
                        f"in High Risk/Watchlist tiers (Bradford >= 400)"
                    ),
                    "recommendation": (
                        f"Prioritize HRBP 1-on-1 wellness reviews in {row['department']} focusing on the "
                        f"{row['high_risk_count']} High Risk employees (rule-based Bradford indicator)."
                    ),
                }
            )
            rec_id += 1

    # Rule 6: Weekday Mon/Fri spike
    att_wd = att_df.merge(
        dim_date[["date_key", "day_name", "is_weekend"]], left_on="attendance_date", right_on="date_key", how="left"
    )
    wd = att_wd[~att_wd["is_weekend"]].groupby("day_name").agg(
        abs_pct=("is_absent", lambda s: s.mean() * 100)
    )
    mon_fri_unpl = round(wd.loc[["Monday", "Friday"], "abs_pct"].mean(), 2)
    mid_unpl = round(wd.loc[["Tuesday", "Wednesday", "Thursday"], "abs_pct"].mean(), 2)
    if mon_fri_unpl > mid_unpl * 1.25:
        recs.append(
            {
                "rec_id": f"HR-{rec_id:02d}",
                "focus_area": "Weekday Absence Pattern",
                "scope": "Organization-Wide",
                "priority": "Medium",
                "observed_metric": f"Mon/Fri unplanned absence {mon_fri_unpl}% vs Tue-Thu {mid_unpl}%",
                "recommendation": (
                    "Introduce Monday/Friday hybrid WFH flexibility or planned-leave incentives to curb "
                    "unplanned adjacent-to-weekend absences."
                ),
            }
        )
        rec_id += 1

    # Rule 7: High-overtime employee outliers
    if ot_stats["high_ot_employees"] > 0:
        recs.append(
            {
                "rec_id": f"HR-{rec_id:02d}",
                "focus_area": "Burnout Prevention",
                "scope": f"Top {ot_stats['high_ot_employees']} Overtime Outliers",
                "priority": "Medium",
                "observed_metric": (
                    f"{ot_stats['high_ot_employees']} employees >= 90th pct OT ({ot_stats['ot_p90']} hrs); "
                    f"OT-to-next-month-absence r = {ot_stats['lag_pearson_r']} (association only)"
                ),
                "recommendation": (
                    "Cap consecutive high-overtime months and encourage compensatory time-off after peak "
                    "delivery cycles (note: correlation does not imply causation)."
                ),
            }
        )
        rec_id += 1

    # Rule 8: Pending leave bottleneck
    pending_cnt = int((leaves_df["approval_status"] == "Pending").sum())
    pending_pct = round(pending_cnt / len(leaves_df) * 100, 1)
    if pending_pct >= 5.0:
        recs.append(
            {
                "rec_id": f"HR-{rec_id:02d}",
                "focus_area": "Leave Governance",
                "scope": "All Managers",
                "priority": "Low",
                "observed_metric": f"{pending_cnt} leave requests still Pending ({pending_pct}% of {len(leaves_df):,} requests)",
                "recommendation": (
                    "Set an automated 48-hour manager SLA for leave approvals so planned leaves are not "
                    "misclassified as unplanned absences."
                ),
            }
        )

    return pd.DataFrame(recs)


def build_full_calendar_grid(
    att_df: pd.DataFrame, emp_df: pd.DataFrame, dim_date: pd.DataFrame
) -> pd.DataFrame:
    """
    Create a complete 250 employees x 365 days grid with explicit
    Present / Absent / Leave / Weekend / Holiday statuses for Calendar Heatmaps.
    """
    emps = emp_df[["employee_id", "department", "shift"]].copy()
    dates = dim_date[["date_key", "month_num", "month_name", "day_of_week_num", "day_name", "is_weekend", "is_holiday"]].copy()

    emps["_k"] = 1
    dates["_k"] = 1
    grid = emps.merge(dates, on="_k").drop(columns=["_k"])

    att_slim = att_df[["employee_id", "attendance_date", "status", "overtime_hours", "net_working_hours"]].copy()
    grid = grid.merge(
        att_slim,
        left_on=["employee_id", "date_key"],
        right_on=["employee_id", "attendance_date"],
        how="left",
    ).drop(columns=["attendance_date"])

    def resolve_group(row_status, is_wknd, is_hol):
        if pd.notna(row_status):
            if row_status in ("Present", "WFH", "Late", "Half-Day"):
                return "Present"
            if row_status == "On Leave":
                return "Leave"
            if row_status == "Absent":
                return "Absent"
        if is_hol:
            return "Holiday"
        if is_wknd:
            return "Weekend"
        return "Present"

    grid["calendar_status"] = [
        resolve_group(st, wk, hl)
        for st, wk, hl in zip(grid["status"], grid["is_weekend"], grid["is_holiday"])
    ]
    grid["detailed_status"] = np.where(
        grid["status"].notna(),
        grid["status"],
        np.where(grid["is_holiday"], "Holiday", "Weekend"),
    )
    grid["overtime_hours"] = grid["overtime_hours"].fillna(0.0)
    grid["net_working_hours"] = grid["net_working_hours"].fillna(0.0)
    return grid


def main() -> None:
    emp_df = pd.read_csv(os.path.join(CLEAN_DIR, "dim_employees.csv"))
    dim_date = pd.read_csv(os.path.join(CLEAN_DIR, "dim_date.csv"))
    att_df = pd.read_csv(os.path.join(CLEAN_DIR, "fact_attendance.csv"))
    leaves_df = pd.read_csv(os.path.join(CLEAN_DIR, "fact_leaves.csv"))
    emp_sum = pd.read_csv(os.path.join(CLEAN_DIR, "agg_employee_summary.csv"))

    monthly_risk, dept_risk = build_monthly_risk_progression(att_df, emp_df, dim_date)
    ot_df, lag_summary, ot_stats = build_overtime_workload_analysis(att_df, emp_sum, dim_date)
    bench = build_department_benchmarking(att_df, emp_sum, leaves_df)
    hr_recs = generate_hr_recommendations(att_df, emp_df, emp_sum, leaves_df, dim_date, bench, ot_stats)
    cal_grid = build_full_calendar_grid(att_df, emp_df, dim_date)

    monthly_risk.to_csv(os.path.join(CLEAN_DIR, "agg_employee_risk_monthly.csv"), index=False)
    dept_risk.to_csv(os.path.join(CLEAN_DIR, "agg_department_risk.csv"), index=False)
    ot_df.to_csv(os.path.join(CLEAN_DIR, "agg_overtime_workload.csv"), index=False)
    lag_summary.to_csv(os.path.join(CLEAN_DIR, "agg_overtime_burnout_lag.csv"), index=False)
    bench.to_csv(os.path.join(CLEAN_DIR, "agg_department_benchmarking.csv"), index=False)
    hr_recs.to_csv(os.path.join(CLEAN_DIR, "hr_recommendations.csv"), index=False)
    cal_grid.to_csv(os.path.join(CLEAN_DIR, "fact_attendance_calendar.csv"), index=False)

    print("=== DEPARTMENT BENCHMARKING (RANKED) ===")
    cols = [
        "performance_rank", "department", "attendance_rate_pct", "unplanned_absence_pct",
        "late_arrival_pct", "ot_hours_per_employee", "risk_employee_count", "benchmark_score", "benchmark_status"
    ]
    print(bench[cols].to_string(index=False))

    print("\n=== OVERTIME & WORKLOAD STATS (Correlation != Causation) ===")
    for k, v in ot_stats.items():
        print(f"  {k:<22}: {v}")
    print("\nPrior-Month OT vs Next-Month Unplanned Absence:")
    print(lag_summary.to_string(index=False))

    print(f"\n=== AUTOMATED HR RECOMMENDATIONS ({len(hr_recs)} generated) ===")
    for _, r in hr_recs.iterrows():
        print(f"  [{r['priority']}] {r['rec_id']} ({r['scope']}): {r['recommendation']}")

    print(f"\nExported calendar grid: {len(cal_grid):,} rows to data/cleaned/fact_attendance_calendar.csv")


if __name__ == "__main__":
    main()
