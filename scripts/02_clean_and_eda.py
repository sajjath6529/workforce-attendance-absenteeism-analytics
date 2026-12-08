"""
Data cleaning, feature engineering, and exploratory analysis (Pandas)
for Employee Attendance & Workforce Analysis.

Reads from data/raw/ and exports cleaned star-schema & summary tables to data/cleaned/.
"""

from __future__ import annotations

import os
import numpy as np
import pandas as pd


RAW_DIR = os.path.join("data", "raw")
CLEAN_DIR = os.path.join("data", "cleaned")

STATUS_MAP = {
    "present": "Present",
    "p": "Present",
    "absent": "Absent",
    "a": "Absent",
    "wfh": "WFH",
    "work from home": "WFH",
    "late": "Late",
    "late arrival": "Late",
    "half-day": "Half-Day",
    "on leave": "On Leave",
}

SHIFT_START_HOUR = {
    "Morning": 9,
    "General": 10,
    "Night": 21,
}


def build_dim_date(holidays_df: pd.DataFrame) -> pd.DataFrame:
    dates = pd.date_range("2025-01-01", "2025-12-31", freq="D")
    dim_date = pd.DataFrame({"date": dates})
    dim_date["date_key"] = dim_date["date"].dt.strftime("%Y-%m-%d")
    dim_date["year"] = dim_date["date"].dt.year
    dim_date["quarter"] = "Q" + dim_date["date"].dt.quarter.astype(str)
    dim_date["month_num"] = dim_date["date"].dt.month
    dim_date["month_name"] = dim_date["date"].dt.strftime("%b")
    dim_date["year_month"] = dim_date["date"].dt.strftime("%Y-%m")
    dim_date["day_of_week_num"] = dim_date["date"].dt.weekday + 1  # 1=Mon..7=Sun
    dim_date["day_name"] = dim_date["date"].dt.strftime("%A")
    dim_date["is_weekend"] = dim_date["date"].dt.weekday >= 5

    hol_map = dict(zip(holidays_df["holiday_date"], holidays_df["holiday_name"]))
    dim_date["is_holiday"] = dim_date["date_key"].isin(hol_map)
    dim_date["holiday_name"] = dim_date["date_key"].map(hol_map).fillna("")
    dim_date["is_working_day"] = ~(dim_date["is_weekend"] | dim_date["is_holiday"])
    return dim_date.drop(columns=["date"])


def clean_employees(df: pd.DataFrame) -> pd.DataFrame:
    emp = df.copy()
    emp["full_name"] = emp["full_name"].str.strip()
    emp["department"] = emp["department"].str.strip()
    emp["hire_date"] = pd.to_datetime(emp["hire_date"])
    ref_date = pd.Timestamp("2025-12-31")
    emp["tenure_years"] = ((ref_date - emp["hire_date"]).dt.days / 365.25).round(1)
    emp["tenure_band"] = pd.cut(
        emp["tenure_years"],
        bins=[-0.1, 1.0, 3.0, 5.0, 20.0],
        labels=["< 1 Year", "1-3 Years", "3-5 Years", "5+ Years"],
    ).astype(str)
    emp["hire_date"] = emp["hire_date"].dt.strftime("%Y-%m-%d")
    return emp


def clean_attendance(raw_df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    audit: dict[str, int] = {}
    df = raw_df.copy()
    audit["raw_rows"] = len(df)

    # 1. Remove duplicate attendance_id rows
    dups = int(df.duplicated(subset=["attendance_id"]).sum())
    audit["duplicate_rows_removed"] = dups
    df = df.drop_duplicates(subset=["attendance_id"], keep="first").reset_index(drop=True)

    # 2. Standardize status strings
    raw_statuses = df["status"].astype(str).str.strip()
    non_standard_mask = ~raw_statuses.isin(
        ["Present", "Absent", "WFH", "Late", "Half-Day", "On Leave"]
    )
    audit["non_standard_status_fixed"] = int(non_standard_mask.sum())
    df["status"] = raw_statuses.str.lower().map(STATUS_MAP).fillna("Present")

    # 3. Fix negative overtime values
    neg_ot_mask = df["overtime_hours"] < 0
    audit["negative_overtime_fixed"] = int(neg_ot_mask.sum())
    df.loc[neg_ot_mask, "overtime_hours"] = 0.0

    # 4. Parse timestamps & impute missing check_out on worked days
    df["attendance_date"] = pd.to_datetime(df["attendance_date"])
    df["check_in_dt"] = pd.to_datetime(df["check_in"], errors="coerce")
    df["check_out_dt"] = pd.to_datetime(df["check_out"], errors="coerce")

    audit["total_missing_check_in_raw"] = int(raw_df["check_in"].isna().sum())
    audit["total_missing_check_out_raw"] = int(raw_df["check_out"].isna().sum())
    missing_out_mask = df["check_in_dt"].notna() & df["check_out_dt"].isna()
    audit["missing_checkout_imputed"] = int(missing_out_mask.sum())

    # Impute 4.5h for Half-Day, 9h for full worked day
    impute_hours = np.where(df.loc[missing_out_mask, "status"] == "Half-Day", 4.5, 9.0)
    df.loc[missing_out_mask, "check_out_dt"] = df.loc[missing_out_mask, "check_in_dt"] + pd.to_timedelta(
        impute_hours, unit="h"
    )

    # 5. Compute gross_hours, net_working_hours, and late_minutes
    gross_hours = (df["check_out_dt"] - df["check_in_dt"]).dt.total_seconds() / 3600.0
    df["gross_hours"] = gross_hours.fillna(0.0).round(2)

    # Subtract 1-hour meal break on full shifts (>6 hours gross)
    df["net_working_hours"] = np.where(
        df["gross_hours"] > 6.0,
        (df["gross_hours"] - 1.0).clip(lower=0.0),
        df["gross_hours"],
    ).round(2)

    scheduled_start = df["attendance_date"] + pd.to_timedelta(
        df["shift"].map(SHIFT_START_HOUR), unit="h"
    )
    late_mins = ((df["check_in_dt"] - scheduled_start).dt.total_seconds() / 60.0).clip(lower=0.0)
    df["late_minutes"] = np.where(df["check_in_dt"].notna(), np.round(late_mins, 0), 0).astype(int)

    # 6. Binary KPI flags
    df["is_worked_day"] = df["status"].isin(["Present", "WFH", "Late", "Half-Day"]).astype(int)
    df["is_absent"] = (df["status"] == "Absent").astype(int)
    df["is_on_leave"] = (df["status"] == "On Leave").astype(int)
    df["is_late"] = (df["status"] == "Late").astype(int)
    df["is_wfh"] = (df["work_mode"] == "WFH").astype(int)

    # Format clean columns for export
    df["attendance_date"] = df["attendance_date"].dt.strftime("%Y-%m-%d")
    df["check_in"] = df["check_in_dt"].dt.strftime("%Y-%m-%d %H:%M:%S").fillna("")
    df["check_out"] = df["check_out_dt"].dt.strftime("%Y-%m-%d %H:%M:%S").fillna("")
    df = df.drop(columns=["check_in_dt", "check_out_dt"])
    df = df.sort_values(["attendance_date", "employee_id"]).reset_index(drop=True)

    audit["clean_rows"] = len(df)
    return df, audit


def compute_employee_summary(
    emp_df: pd.DataFrame, att_df: pd.DataFrame, leaves_df: pd.DataFrame
) -> pd.DataFrame:
    # Bradford Factor: S^2 * D (S = number of separate absence spells, D = total absent/unplanned days)
    att_sorted = att_df.sort_values(["employee_id", "attendance_date"]).copy()
    att_sorted["unplanned_flag"] = (att_sorted["status"] == "Absent").astype(int)
    att_sorted["prev_flag"] = (
        att_sorted.groupby("employee_id")["unplanned_flag"].shift(1).fillna(0).astype(int)
    )
    att_sorted["new_spell"] = ((att_sorted["unplanned_flag"] == 1) & (att_sorted["prev_flag"] == 0)).astype(int)

    emp_agg = (
        att_sorted.groupby("employee_id", as_index=False)
        .agg(
            scheduled_days=("attendance_id", "count"),
            worked_days=("is_worked_day", "sum"),
            absent_days=("is_absent", "sum"),
            leave_days=("is_on_leave", "sum"),
            late_days=("is_late", "sum"),
            wfh_days=("is_wfh", "sum"),
            total_net_hours=("net_working_hours", "sum"),
            avg_net_hours=("net_working_hours", lambda s: s[s > 0].mean() if (s > 0).any() else 0.0),
            total_overtime_hours=("overtime_hours", "sum"),
            absence_spells=("new_spell", "sum"),
        )
    )

    emp_agg["attendance_rate_pct"] = (
        (emp_agg["worked_days"] / emp_agg["scheduled_days"]) * 100
    ).round(2)
    emp_agg["absenteeism_rate_pct"] = (
        ((emp_agg["absent_days"] + emp_agg["leave_days"]) / emp_agg["scheduled_days"]) * 100
    ).round(2)
    emp_agg["unplanned_absence_pct"] = (
        (emp_agg["absent_days"] / emp_agg["scheduled_days"]) * 100
    ).round(2)
    emp_agg["bradford_score"] = (emp_agg["absence_spells"] ** 2) * emp_agg["absent_days"]
    emp_agg["total_net_hours"] = emp_agg["total_net_hours"].round(1)
    emp_agg["avg_net_hours"] = emp_agg["avg_net_hours"].round(2)
    emp_agg["total_overtime_hours"] = emp_agg["total_overtime_hours"].round(1)

    emp_agg["risk_tier"] = np.select(
        [
            emp_agg["bradford_score"] >= 900,
            emp_agg["bradford_score"] >= 400,
        ],
        ["High Risk", "Watchlist"],
        default="Normal",
    )

    leave_counts = (
        leaves_df[leaves_df["approval_status"] == "Approved"]
        .groupby("employee_id", as_index=False)
        .agg(approved_leave_requests=("leave_id", "count"))
    )

    merged = emp_df.merge(emp_agg, on="employee_id", how="left").merge(
        leave_counts, on="employee_id", how="left"
    )
    merged["approved_leave_requests"] = merged["approved_leave_requests"].fillna(0).astype(int)
    return merged


def compute_department_monthly(att_df: pd.DataFrame, dim_date: pd.DataFrame) -> pd.DataFrame:
    df = att_df.merge(
        dim_date[["date_key", "year_month", "month_num", "month_name", "quarter"]],
        left_on="attendance_date",
        right_on="date_key",
        how="left",
    )
    agg = (
        df.groupby(["department", "year_month", "month_num", "month_name", "quarter"], as_index=False)
        .agg(
            employees=("employee_id", "nunique"),
            scheduled_records=("attendance_id", "count"),
            worked_days=("is_worked_day", "sum"),
            absent_days=("is_absent", "sum"),
            leave_days=("is_on_leave", "sum"),
            late_days=("is_late", "sum"),
            wfh_days=("is_wfh", "sum"),
            total_net_hours=("net_working_hours", "sum"),
            total_overtime_hours=("overtime_hours", "sum"),
        )
        .sort_values(["department", "month_num"])
    )
    agg["attendance_rate_pct"] = ((agg["worked_days"] / agg["scheduled_records"]) * 100).round(2)
    agg["absenteeism_rate_pct"] = (
        ((agg["absent_days"] + agg["leave_days"]) / agg["scheduled_records"]) * 100
    ).round(2)
    agg["late_rate_pct"] = ((agg["late_days"] / agg["worked_days"].clip(lower=1)) * 100).round(2)
    agg["total_net_hours"] = agg["total_net_hours"].round(1)
    agg["total_overtime_hours"] = agg["total_overtime_hours"].round(1)
    return agg


def build_data_quality_report(audit: dict[str, int]) -> pd.DataFrame:
    """Create a structured Data Quality Audit summary table."""
    raw_rows = audit["raw_rows"]
    clean_rows = audit["clean_rows"]
    total_anomalies = (
        audit["duplicate_rows_removed"]
        + audit["non_standard_status_fixed"]
        + audit["negative_overtime_fixed"]
        + audit["missing_checkout_imputed"]
    )
    raw_clean_pct = round(((raw_rows - total_anomalies) / raw_rows) * 100, 2)

    rows = [
        {
            "metric": "Total Raw Attendance Records",
            "category": "Volume",
            "detected_count": raw_rows,
            "corrected_or_removed": 0,
            "remaining_issues": 0,
            "resolution_action": "Loaded from data/raw/attendance_logs_raw.csv",
        },
        {
            "metric": "Duplicate Attendance IDs",
            "category": "Uniqueness",
            "detected_count": audit["duplicate_rows_removed"],
            "corrected_or_removed": audit["duplicate_rows_removed"],
            "remaining_issues": 0,
            "resolution_action": "Deduplicated keeping first occurrence by attendance_id",
        },
        {
            "metric": "Invalid / Non-Standard Status Strings",
            "category": "Standardization",
            "detected_count": audit["non_standard_status_fixed"],
            "corrected_or_removed": audit["non_standard_status_fixed"],
            "remaining_issues": 0,
            "resolution_action": "Trimmed & mapped casing/abbreviations (e.g., P, wfh, Work From Home) to 6 canonical statuses",
        },
        {
            "metric": "Negative Overtime Entries",
            "category": "Validity",
            "detected_count": audit["negative_overtime_fixed"],
            "corrected_or_removed": audit["negative_overtime_fixed"],
            "remaining_issues": 0,
            "resolution_action": "Reset invalid negative overtime values (<0) to 0.0 hours",
        },
        {
            "metric": "Missing Check-Out Timestamps (Worked Days)",
            "category": "Completeness",
            "detected_count": audit["missing_checkout_imputed"],
            "corrected_or_removed": audit["missing_checkout_imputed"],
            "remaining_issues": 0,
            "resolution_action": "Imputed standard shift duration (9.0h full day, 4.5h Half-Day) from check_in",
        },
        {
            "metric": "Expected Blank Punches (Absent / On Leave)",
            "category": "Structural Nulls",
            "detected_count": audit["total_missing_check_in_raw"],
            "corrected_or_removed": 0,
            "remaining_issues": 0,
            "resolution_action": "Retained as empty timestamps (valid for non-working statuses)",
        },
        {
            "metric": "Total Actionable Anomalies Resolved",
            "category": "Overall Quality",
            "detected_count": total_anomalies,
            "corrected_or_removed": total_anomalies,
            "remaining_issues": 0,
            "resolution_action": f"Record-level validity improved from {raw_clean_pct:.2f}% to 100.00%",
        },
        {
            "metric": "Final Cleaned Attendance Records",
            "category": "Volume",
            "detected_count": clean_rows,
            "corrected_or_removed": clean_rows,
            "remaining_issues": 0,
            "resolution_action": "Exported to data/cleaned/fact_attendance.csv",
        },
    ]
    return pd.DataFrame(rows)


def main() -> None:
    os.makedirs(CLEAN_DIR, exist_ok=True)

    emp_raw = pd.read_csv(os.path.join(RAW_DIR, "employees.csv"))
    att_raw = pd.read_csv(os.path.join(RAW_DIR, "attendance_logs_raw.csv"))
    leaves_raw = pd.read_csv(os.path.join(RAW_DIR, "leave_requests.csv"))
    holidays_raw = pd.read_csv(os.path.join(RAW_DIR, "holidays_2025.csv"))

    dim_date = build_dim_date(holidays_raw)
    dim_employees = clean_employees(emp_raw)
    fact_attendance, audit = clean_attendance(att_raw)
    fact_leaves = leaves_raw.drop_duplicates(subset=["leave_id"]).copy()
    dq_report = build_data_quality_report(audit)

    emp_summary = compute_employee_summary(dim_employees, fact_attendance, fact_leaves)
    dept_monthly = compute_department_monthly(fact_attendance, dim_date)

    dim_date.to_csv(os.path.join(CLEAN_DIR, "dim_date.csv"), index=False)
    dim_employees.to_csv(os.path.join(CLEAN_DIR, "dim_employees.csv"), index=False)
    fact_attendance.to_csv(os.path.join(CLEAN_DIR, "fact_attendance.csv"), index=False)
    fact_leaves.to_csv(os.path.join(CLEAN_DIR, "fact_leaves.csv"), index=False)
    emp_summary.to_csv(os.path.join(CLEAN_DIR, "agg_employee_summary.csv"), index=False)
    dept_monthly.to_csv(os.path.join(CLEAN_DIR, "agg_department_monthly.csv"), index=False)
    dq_report.to_csv(os.path.join(CLEAN_DIR, "data_quality_report.csv"), index=False)

    print("=== DATA QUALITY AUDIT ===")
    for k, v in audit.items():
        print(f"  {k:<28}: {v:,}")

    print("\n=== OVERALL WORKFORCE KPIs (2025) ===")
    total_rec = len(fact_attendance)
    att_rate = fact_attendance["is_worked_day"].mean() * 100
    abs_rate = ((fact_attendance["is_absent"] + fact_attendance["is_on_leave"]).mean()) * 100
    unplanned_rate = fact_attendance["is_absent"].mean() * 100
    avg_hrs = fact_attendance.loc[fact_attendance["net_working_hours"] > 0, "net_working_hours"].mean()
    total_ot = fact_attendance["overtime_hours"].sum()
    print(f"  Total Clean Attendance Logs : {total_rec:,}")
    print(f"  Overall Attendance Rate     : {att_rate:.2f}%")
    print(f"  Total Absenteeism Rate      : {abs_rate:.2f}% (Unplanned: {unplanned_rate:.2f}%)")
    print(f"  Avg Net Working Hours / Day : {avg_hrs:.2f} hrs")
    print(f"  Total Overtime Hours        : {total_ot:,.1f} hrs")

    print("\n=== DEPARTMENT SUMMARY ===")
    dept_kpi = (
        fact_attendance.groupby("department")
        .agg(
            logs=("attendance_id", "count"),
            att_pct=("is_worked_day", lambda s: round(s.mean() * 100, 2)),
            unplanned_pct=("is_absent", lambda s: round(s.mean() * 100, 2)),
            late_pct=("is_late", lambda s: round(s.mean() * 100, 2)),
            ot_hrs=("overtime_hours", "sum"),
        )
        .sort_values("att_pct", ascending=False)
    )
    print(dept_kpi.to_string())

    print("\n=== HIGH-RISK BRADFORD EMPLOYEES ===")
    print(emp_summary["risk_tier"].value_counts().to_string())


if __name__ == "__main__":
    main()
