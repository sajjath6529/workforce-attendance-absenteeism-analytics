"""
Generate Attendance Calendar Heatmaps and Workload Visualizations in reports/figures/:
  1. attendance_calendar_heatmap_yearly.png   (Employee x 365-Day Status Heatmap)
  2. attendance_calendar_heatmap_monthly.png  (12-Month Daily Calendar Grid Heatmap)
  3. department_monthly_absence_heatmap.png   (Dept x Month & Dept x Weekday Heatmaps)
  4. overtime_workload_analysis.png           (Overtime Concentration & Lag Association)
"""

from __future__ import annotations

import os
import calendar
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.colors import ListedColormap
import seaborn as sns


CLEAN_DIR = os.path.join("data", "cleaned")
FIG_DIR = os.path.join("reports", "figures")

plt.rcParams["figure.dpi"] = 150
plt.rcParams["font.sans-serif"] = ["DejaVu Sans", "Arial"]


def plot_yearly_employee_heatmap(cal_grid: pd.DataFrame, emp_sum: pd.DataFrame) -> str:
    """Plot 365-day Employee x Date Attendance Calendar Heatmap for top 30 at-risk + 10 normal employees."""
    top_risk = emp_sum.sort_values("bradford_score", ascending=False).head(30)["employee_id"].tolist()
    low_risk = emp_sum.sort_values("bradford_score", ascending=True).head(10)["employee_id"].tolist()
    selected_ids = top_risk + low_risk

    sub = cal_grid[cal_grid["employee_id"].isin(selected_ids)].copy()
    status_code = {"Present": 0, "Leave": 1, "Absent": 2, "Holiday": 3, "Weekend": 4}
    sub["code"] = sub["calendar_status"].map(status_code)

    piv = sub.pivot(index="employee_id", columns="date_key", values="code")
    piv = piv.loc[selected_ids]  # preserve risk order

    # Build readable y-labels with dept & risk tier
    meta = emp_sum.set_index("employee_id")
    y_labels = [
        f"{eid} ({meta.at[eid, 'department'][:4]} | {meta.at[eid, 'risk_tier']})"
        for eid in piv.index
    ]

    cmap = ListedColormap(["#38A169", "#ED8936", "#E53E3E", "#3182CE", "#E2E8F0"])

    fig, ax = plt.subplots(figsize=(18, 10))
    ax.imshow(piv.values, aspect="auto", cmap=cmap, interpolation="nearest", vmin=0, vmax=4)

    # Month start tick positions
    dates = pd.to_datetime(piv.columns)
    month_starts = [i for i, d in enumerate(dates) if d.day == 1]
    month_labels = [dates[i].strftime("%b") for i in month_starts]
    ax.set_xticks(month_starts)
    ax.set_xticklabels(month_labels, fontsize=10, fontweight="bold")

    ax.set_yticks(range(len(y_labels)))
    ax.set_yticklabels(y_labels, fontsize=7.5)
    ax.axhline(29.5, color="#1A202C", linestyle="--", linewidth=1.2)

    ax.set_title(
        "FY 2025 Employee Attendance Calendar Heatmap (Top 30 High-Risk/Watchlist vs. 10 Normal Employees)",
        fontsize=13,
        fontweight="bold",
        pad=14,
    )
    ax.set_xlabel("2025 Calendar Days (Jan - Dec)", fontsize=10, fontweight="bold")
    ax.set_ylabel("Employee (Department | Bradford Risk Tier)", fontsize=10, fontweight="bold")

    legend_patches = [
        mpatches.Patch(color="#38A169", label="Present / WFH / Late"),
        mpatches.Patch(color="#ED8936", label="Approved Leave"),
        mpatches.Patch(color="#E53E3E", label="Unplanned Absent"),
        mpatches.Patch(color="#3182CE", label="Company Holiday"),
        mpatches.Patch(color="#E2E8F0", label="Weekend"),
    ]
    ax.legend(
        handles=legend_patches,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.07),
        ncol=5,
        frameon=True,
        fontsize=9.5,
    )

    plt.tight_layout()
    out_path = os.path.join(FIG_DIR, "attendance_calendar_heatmap_yearly.png")
    plt.savefig(out_path, bbox_inches="tight")
    plt.close(fig)
    return out_path


def plot_monthly_calendar_grid(cal_grid: pd.DataFrame) -> str:
    """Plot a 12-month (3x4) daily calendar heatmap showing daily organization absenteeism %."""
    daily = (
        cal_grid.groupby(["date_key", "month_num", "month_name", "is_weekend", "is_holiday"], as_index=False)
        .agg(
            absent_or_leave=("calendar_status", lambda s: int(s.isin(["Absent", "Leave"]).sum())),
            total_emp=("employee_id", "count"),
        )
    )
    daily["date"] = pd.to_datetime(daily["date_key"])
    daily["day"] = daily["date"].dt.day
    daily["weekday"] = daily["date"].dt.weekday  # 0=Mon..6=Sun
    daily["abs_pct"] = np.where(
        daily["is_weekend"] | daily["is_holiday"],
        np.nan,
        (daily["absent_or_leave"] / daily["total_emp"]) * 100.0,
    )

    fig, axes = plt.subplots(3, 4, figsize=(17, 11))
    axes = axes.flatten()
    vmax = float(daily["abs_pct"].max(skipna=True) or 12.0)

    for m in range(1, 13):
        ax = axes[m - 1]
        m_df = daily[daily["month_num"] == m].set_index("day")
        cal_matrix = np.full((6, 7), np.nan)
        hol_matrix = np.full((6, 7), np.nan)
        annot_matrix = np.full((6, 7), "", dtype=object)

        month_weeks = calendar.Calendar(firstweekday=0).monthdayscalendar(2025, m)
        for r_idx, week in enumerate(month_weeks):
            for c_idx, day_num in enumerate(week):
                if day_num == 0:
                    continue
                val = m_df.at[day_num, "abs_pct"]
                if m_df.at[day_num, "is_holiday"]:
                    hol_matrix[r_idx, c_idx] = 1.0
                    annot_matrix[r_idx, c_idx] = f"{day_num}*"
                else:
                    cal_matrix[r_idx, c_idx] = val
                    annot_matrix[r_idx, c_idx] = str(day_num)

        sns.heatmap(
            cal_matrix,
            ax=ax,
            cmap="YlOrRd",
            vmin=0,
            vmax=vmax,
            cbar=False,
            linewidths=0.6,
            linecolor="#CBD5E0",
            annot=annot_matrix,
            fmt="",
            annot_kws={"size": 8, "color": "#1A202C"},
            mask=np.isnan(cal_matrix),
        )
        # Overlay company holidays in cool blue with '*' label
        if not np.isnan(hol_matrix).all():
            sns.heatmap(
                hol_matrix,
                ax=ax,
                cmap=ListedColormap(["#90CDF4"]),
                cbar=False,
                linewidths=0.6,
                linecolor="#CBD5E0",
                annot=annot_matrix,
                fmt="",
                annot_kws={"size": 8, "weight": "bold", "color": "#1A365D"},
                mask=np.isnan(hol_matrix),
            )
        ax.set_facecolor("#EDF2F7")
        ax.set_title(calendar.month_name[m], fontsize=11, fontweight="bold", color="#1B365D")
        ax.set_xticklabels(["M", "T", "W", "T", "F", "S", "S"], fontsize=8)
        ax.set_yticklabels([])
        ax.tick_params(length=0)

    fig.suptitle(
        "FY 2025 Daily Absenteeism Calendar Heatmap (% Absent + On Leave on Working Days; * = Holiday)",
        fontsize=14,
        fontweight="bold",
        y=0.98,
    )
    sm = plt.cm.ScalarMappable(cmap="YlOrRd", norm=plt.Normalize(vmin=0, vmax=vmax))
    sm.set_array([])
    cbar = fig.colorbar(sm, ax=axes.tolist(), orientation="horizontal", fraction=0.025, pad=0.05)
    cbar.set_label("Daily Absenteeism Rate (% Absent + Approved Leave)", fontsize=10, fontweight="bold")

    out_path = os.path.join(FIG_DIR, "attendance_calendar_heatmap_monthly.png")
    plt.savefig(out_path, bbox_inches="tight")
    plt.close(fig)
    return out_path


def plot_department_heatmaps(att_df: pd.DataFrame, dim_date: pd.DataFrame) -> str:
    """Plot Department x Month and Department x Weekday absenteeism heatmaps."""
    df = att_df.merge(
        dim_date[["date_key", "month_num", "month_name", "day_of_week_num", "day_name", "is_weekend"]],
        left_on="attendance_date",
        right_on="date_key",
        how="left",
    )
    df["abs_flag"] = (df["is_absent"] + df["is_on_leave"]) * 100.0

    piv_month = (
        df.groupby(["department", "month_num", "month_name"], as_index=False)["abs_flag"]
        .mean()
        .pivot(index="department", columns="month_num", values="abs_flag")
    )
    piv_month.columns = [calendar.month_abbr[m] for m in piv_month.columns]

    wd_df = df[~df["is_weekend"]]
    piv_wd = (
        wd_df.groupby(["department", "day_of_week_num"], as_index=False)["abs_flag"]
        .mean()
        .pivot(index="department", columns="day_of_week_num", values="abs_flag")
    )
    piv_wd.columns = ["Mon", "Tue", "Wed", "Thu", "Fri"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 5.5), gridspec_kw={"width_ratios": [2.2, 1.0]})

    sns.heatmap(
        piv_month, annot=True, fmt=".1f", cmap="YlOrRd", linewidths=0.5, ax=ax1, cbar_kws={"label": "Absenteeism %"}
    )
    ax1.set_title("Department x Month Absenteeism Rate (%)", fontsize=12, fontweight="bold")
    ax1.set_xlabel("Month (2025)", fontweight="bold")
    ax1.set_ylabel("Department", fontweight="bold")

    sns.heatmap(
        piv_wd, annot=True, fmt=".1f", cmap="YlOrRd", linewidths=0.5, ax=ax2, cbar_kws={"label": "Absenteeism %"}
    )
    ax2.set_title("Department x Weekday Absenteeism Rate (%)", fontsize=12, fontweight="bold")
    ax2.set_xlabel("Weekday", fontweight="bold")
    ax2.set_ylabel("")

    plt.tight_layout()
    out_path = os.path.join(FIG_DIR, "department_monthly_absence_heatmap.png")
    plt.savefig(out_path, bbox_inches="tight")
    plt.close(fig)
    return out_path


def plot_overtime_workload(bench: pd.DataFrame, lag_summary: pd.DataFrame) -> str:
    """Plot Department Overtime per Employee vs Benchmark Rank and OT-Lag Absence Association."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.2))

    b_sorted = bench.sort_values("ot_hours_per_employee", ascending=True)
    colors = ["#E53E3E" if "High Overtime" in s else "#3182CE" for s in b_sorted["benchmark_status"]]
    ax1.barh(b_sorted["department"], b_sorted["ot_hours_per_employee"], color=colors)
    ax1.set_title("Annual Overtime Hours per Employee by Department", fontsize=11.5, fontweight="bold")
    ax1.set_xlabel("OT Hours per Employee (2025)", fontweight="bold")
    for idx, val in enumerate(b_sorted["ot_hours_per_employee"]):
        ax1.text(val + 1.5, idx, f"{val:.1f} hrs", va="center", fontsize=9)
    ax1.set_xlim(0, b_sorted["ot_hours_per_employee"].max() * 1.18)

    ax2.bar(
        lag_summary["prev_month_ot_bucket"],
        lag_summary["avg_next_month_unplanned_pct"],
        color=["#38A169", "#4299E1", "#ED8936", "#E53E3E"],
    )
    ax2.set_title("Prior-Month Overtime vs. Next-Month Unplanned Absence\n(Association Only — Does Not Prove Causation)", fontsize=11, fontweight="bold")
    ax2.set_ylabel("Avg Next-Month Unplanned Absence (%)", fontweight="bold")
    ax2.tick_params(axis="x", rotation=12)
    for idx, val in enumerate(lag_summary["avg_next_month_unplanned_pct"]):
        ax2.text(idx, val + 0.06, f"{val:.2f}%", ha="center", fontsize=9.5, fontweight="bold")
    ax2.set_ylim(0, lag_summary["avg_next_month_unplanned_pct"].max() * 1.2)

    plt.tight_layout()
    out_path = os.path.join(FIG_DIR, "overtime_workload_analysis.png")
    plt.savefig(out_path, bbox_inches="tight")
    plt.close(fig)
    return out_path


def main() -> None:
    os.makedirs(FIG_DIR, exist_ok=True)
    cal_grid = pd.read_csv(os.path.join(CLEAN_DIR, "fact_attendance_calendar.csv"))
    emp_sum = pd.read_csv(os.path.join(CLEAN_DIR, "agg_employee_summary.csv"))
    att_df = pd.read_csv(os.path.join(CLEAN_DIR, "fact_attendance.csv"))
    dim_date = pd.read_csv(os.path.join(CLEAN_DIR, "dim_date.csv"))
    bench = pd.read_csv(os.path.join(CLEAN_DIR, "agg_department_benchmarking.csv"))
    lag_sum = pd.read_csv(os.path.join(CLEAN_DIR, "agg_overtime_burnout_lag.csv"))

    paths = [
        plot_yearly_employee_heatmap(cal_grid, emp_sum),
        plot_monthly_calendar_grid(cal_grid),
        plot_department_heatmaps(att_df, dim_date),
        plot_overtime_workload(bench, lag_sum),
    ]
    print("Generated figures in reports/figures/:")
    for p in paths:
        print(f"  {p}")


if __name__ == "__main__":
    main()
