"""
Build a formatted, formula-driven Excel analytical workbook
at reports/Workforce_Attendance_Analysis.xlsx using openpyxl.
"""

from __future__ import annotations

import os
import pandas as pd
from scipy.stats import pearsonr
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter


CLEAN_DIR = os.path.join("data", "cleaned")
REPORT_DIR = "reports"
OUT_PATH = os.path.join(REPORT_DIR, "Workforce_Attendance_Analysis.xlsx")

NAVY_FILL = PatternFill("solid", fgColor="1B365D")
SLATE_FILL = PatternFill("solid", fgColor="2C5282")
LIGHT_BLUE_FILL = PatternFill("solid", fgColor="EBF3FA")
ZEBRA_FILL = PatternFill("solid", fgColor="F7FAFC")
RED_FILL = PatternFill("solid", fgColor="FED7D7")
AMBER_FILL = PatternFill("solid", fgColor="FEFCBF")
GREEN_FILL = PatternFill("solid", fgColor="C6F6D5")

HEADER_FONT = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
TITLE_FONT = Font(name="Calibri", size=16, bold=True, color="FFFFFF")
SUBTITLE_FONT = Font(name="Calibri", size=11, italic=True, color="E2E8F0")
SECTION_FONT = Font(name="Calibri", size=12, bold=True, color="1B365D")
KPI_LABEL_FONT = Font(name="Calibri", size=10, bold=True, color="4A5568")
KPI_VAL_FONT = Font(name="Calibri", size=16, bold=True, color="1B365D")
BODY_FONT = Font(name="Calibri", size=10, color="1A202C")
BOLD_FONT = Font(name="Calibri", size=10, bold=True, color="1A202C")

THIN_BORDER = Border(
    left=Side(style="thin", color="CBD5E0"),
    right=Side(style="thin", color="CBD5E0"),
    top=Side(style="thin", color="CBD5E0"),
    bottom=Side(style="thin", color="CBD5E0"),
)


def style_table_header(ws, row_idx: int, max_col: int) -> None:
    ws.row_dimensions[row_idx].height = 24
    for col in range(1, max_col + 1):
        cell = ws.cell(row=row_idx, column=col)
        cell.fill = SLATE_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN_BORDER


def auto_fit_columns(ws, min_width: int = 12, max_width: int = 28) -> None:
    for col_cells in ws.columns:
        col_letter = get_column_letter(col_cells[0].column)
        max_len = 0
        for cell in col_cells:
            val = str(cell.value or "")
            if val.startswith("="):
                val = "100.00%"
            max_len = max(max_len, len(val))
        ws.column_dimensions[col_letter].width = min(max(max_len + 3, min_width), max_width)


def build_workbook() -> None:
    os.makedirs(REPORT_DIR, exist_ok=True)

    emp_sum = pd.read_csv(os.path.join(CLEAN_DIR, "agg_employee_summary.csv"))
    fact_att = pd.read_csv(os.path.join(CLEAN_DIR, "fact_attendance.csv"))
    fact_leaves = pd.read_csv(os.path.join(CLEAN_DIR, "fact_leaves.csv"))
    dim_date = pd.read_csv(os.path.join(CLEAN_DIR, "dim_date.csv"))
    bench_df = pd.read_csv(os.path.join(CLEAN_DIR, "agg_department_benchmarking.csv"))
    ot_df = pd.read_csv(os.path.join(CLEAN_DIR, "agg_overtime_workload.csv"))
    ot_lag_df = pd.read_csv(os.path.join(CLEAN_DIR, "agg_overtime_burnout_lag.csv"))
    dq_df = pd.read_csv(os.path.join(CLEAN_DIR, "data_quality_report.csv"))
    hr_recs_df = pd.read_csv(os.path.join(CLEAN_DIR, "hr_recommendations.csv"))

    att_date = fact_att.merge(
        dim_date[["date_key", "month_num", "month_name", "day_of_week_num", "day_name", "is_weekend"]],
        left_on="attendance_date",
        right_on="date_key",
        how="left",
    )

    wb = Workbook()

    # =========================================================================
    # SHEET 1: Executive Summary
    # =========================================================================
    ws_exec = wb.active
    ws_exec.title = "Executive Summary"
    ws_exec.views.sheetView[0].showGridLines = True

    ws_exec.merge_cells("A1:I1")
    ws_exec["A1"] = "EMPLOYEE ATTENDANCE & WORKFORCE ANALYSIS (FY 2025)"
    ws_exec["A1"].fill = NAVY_FILL
    ws_exec["A1"].font = TITLE_FONT
    ws_exec["A1"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws_exec.row_dimensions[1].height = 34

    ws_exec.merge_cells("A2:I2")
    ws_exec["A2"] = "Prepared with Python (Pandas) & Excel | 250 Employees | 62,880 Cleaned Daily Logs"
    ws_exec["A2"].fill = NAVY_FILL
    ws_exec["A2"].font = SUBTITLE_FONT
    ws_exec["A2"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws_exec.row_dimensions[2].height = 20

    # KPI Cards (Row 4-5, formula-linked to Employee Watchlist & Dept Table)
    kpis = [
        ("A", "B", "Total Employees", "=COUNTA('Employee Watchlist'!A2:A251)", "#,##0"),
        ("C", "D", "Overall Attendance Rate", "=SUM(E9:E14)/SUM(D9:D14)", "0.00%"),
        ("E", "F", "Total Absenteeism Rate", "=(SUM(F9:F14)+SUM(G9:G14))/SUM(D9:D14)", "0.00%"),
        ("G", "H", "Total Overtime Hours", "=SUM(I9:I14)", "#,##0.0"),
        ("I", "I", "High-Risk Employees", "=COUNTIF('Employee Watchlist'!T2:T251,\"High Risk\")", "#,##0"),
    ]
    ws_exec.row_dimensions[4].height = 18
    ws_exec.row_dimensions[5].height = 28
    for c1, c2, label, formula, num_fmt in kpis:
        if c1 != c2:
            ws_exec.merge_cells(f"{c1}4:{c2}4")
            ws_exec.merge_cells(f"{c1}5:{c2}5")
        ws_exec[f"{c1}4"] = label
        ws_exec[f"{c1}4"].font = KPI_LABEL_FONT
        ws_exec[f"{c1}4"].fill = LIGHT_BLUE_FILL
        ws_exec[f"{c1}4"].alignment = Alignment(horizontal="center", vertical="center")
        ws_exec[f"{c1}5"] = formula
        ws_exec[f"{c1}5"].font = KPI_VAL_FONT
        ws_exec[f"{c1}5"].fill = LIGHT_BLUE_FILL
        ws_exec[f"{c1}5"].alignment = Alignment(horizontal="center", vertical="center")
        ws_exec[f"{c1}5"].number_format = num_fmt

    # Department Summary Table (Rows 7-15)
    ws_exec["A7"] = "Department Performance Summary"
    ws_exec["A7"].font = SECTION_FONT

    dept_headers = [
        "Department",
        "Headcount",
        "Attendance Rate",
        "Scheduled Logs",
        "Worked Days",
        "Unplanned Absences",
        "Approved Leave Days",
        "Late Arrivals",
        "Overtime Hours",
    ]
    for idx, h in enumerate(dept_headers, start=1):
        ws_exec.cell(row=8, column=idx, value=h)
    style_table_header(ws_exec, 8, len(dept_headers))

    dept_df = (
        fact_att.groupby("department", as_index=False)
        .agg(
            headcount=("employee_id", "nunique"),
            scheduled=("attendance_id", "count"),
            worked=("is_worked_day", "sum"),
            absent=("is_absent", "sum"),
            leave=("is_on_leave", "sum"),
            late=("is_late", "sum"),
            ot=("overtime_hours", "sum"),
        )
        .sort_values("worked", ascending=False)
        .reset_index(drop=True)
    )

    for i, row in dept_df.iterrows():
        r = 9 + i
        fill = ZEBRA_FILL if i % 2 == 1 else PatternFill(fill_type=None)
        vals = [
            row["department"],
            int(row["headcount"]),
            f"=E{r}/D{r}",
            int(row["scheduled"]),
            int(row["worked"]),
            int(row["absent"]),
            int(row["leave"]),
            int(row["late"]),
            round(float(row["ot"]), 1),
        ]
        for c, val in enumerate(vals, start=1):
            cell = ws_exec.cell(row=r, column=c, value=val)
            cell.font = BODY_FONT
            cell.border = THIN_BORDER
            if fill.fill_type:
                cell.fill = fill
            if c == 3:
                cell.number_format = "0.00%"
            elif c in (2, 4, 5, 6, 7, 8):
                cell.number_format = "#,##0"
            elif c == 9:
                cell.number_format = "#,##0.0"

    # Total row for Dept table (Row 15)
    tot_r = 15
    ws_exec.cell(row=tot_r, column=1, value="Total / Overall").font = BOLD_FONT
    ws_exec.cell(row=tot_r, column=2, value="=SUM(B9:B14)").number_format = "#,##0"
    ws_exec.cell(row=tot_r, column=3, value="=E15/D15").number_format = "0.00%"
    for c, col_let in [(4, "D"), (5, "E"), (6, "F"), (7, "G"), (8, "H")]:
        cell = ws_exec.cell(row=tot_r, column=c, value=f"=SUM({col_let}9:{col_let}14)")
        cell.number_format = "#,##0"
    ws_exec.cell(row=tot_r, column=9, value="=SUM(I9:I14)").number_format = "#,##0.0"
    for c in range(1, 10):
        cell = ws_exec.cell(row=tot_r, column=c)
        cell.font = BOLD_FONT
        cell.fill = LIGHT_BLUE_FILL
        cell.border = THIN_BORDER

    # Weekday Attendance Pattern (Rows 18-24)
    ws_exec["A17"] = "Weekday Attendance Pattern (Mon–Fri)"
    ws_exec["A17"].font = SECTION_FONT
    wd_headers = ["Day of Week", "Scheduled Logs", "Worked Days", "Unplanned Absences", "Absenteeism %", "Late %"]
    for idx, h in enumerate(wd_headers, start=1):
        ws_exec.cell(row=18, column=idx, value=h)
    style_table_header(ws_exec, 18, len(wd_headers))

    wd_df = (
        att_date[~att_date["is_weekend"]]
        .groupby(["day_of_week_num", "day_name"], as_index=False)
        .agg(
            scheduled=("attendance_id", "count"),
            worked=("is_worked_day", "sum"),
            absent=("is_absent", "sum"),
            leave=("is_on_leave", "sum"),
            late=("is_late", "sum"),
        )
        .sort_values("day_of_week_num")
        .reset_index(drop=True)
    )
    for i, row in wd_df.iterrows():
        r = 19 + i
        vals = [
            row["day_name"],
            int(row["scheduled"]),
            int(row["worked"]),
            int(row["absent"]),
            f"=(D{r}+{int(row['leave'])})/B{r}",
            f"={int(row['late'])}/C{r}",
        ]
        for c, val in enumerate(vals, start=1):
            cell = ws_exec.cell(row=r, column=c, value=val)
            cell.font = BODY_FONT
            cell.border = THIN_BORDER
            if c in (2, 3, 4):
                cell.number_format = "#,##0"
            elif c in (5, 6):
                cell.number_format = "0.00%"

    # Chart 1: Department Attendance Rate
    chart1 = BarChart()
    chart1.title = "Attendance Rate by Department"
    chart1.y_axis.title = "Attendance Rate"
    chart1.y_axis.scaling.min = 0.85
    chart1.y_axis.scaling.max = 1.00
    data_ref = Reference(ws_exec, min_col=3, min_row=8, max_row=14)
    cats_ref = Reference(ws_exec, min_col=1, min_row=9, max_row=14)
    chart1.add_data(data_ref, titles_from_data=True)
    chart1.set_categories(cats_ref)
    chart1.legend = None
    chart1.width = 16
    chart1.height = 9
    ws_exec.add_chart(chart1, "A26")

    # Chart 2: Overtime Hours by Department
    chart2 = BarChart()
    chart2.title = "Total Overtime Hours by Department"
    data_ref2 = Reference(ws_exec, min_col=9, min_row=8, max_row=14)
    chart2.add_data(data_ref2, titles_from_data=True)
    chart2.set_categories(cats_ref)
    chart2.legend = None
    chart2.width = 16
    chart2.height = 9
    ws_exec.add_chart(chart2, "F26")

    auto_fit_columns(ws_exec)

    # =========================================================================
    # SHEET 2: Monthly Trends
    # =========================================================================
    ws_month = wb.create_sheet("Monthly Trends")
    ws_month["A1"] = "Monthly Workforce Attendance & Overtime Trends (2025)"
    ws_month["A1"].font = SECTION_FONT

    m_headers = [
        "Month",
        "Scheduled Logs",
        "Worked Days",
        "Unplanned Absences",
        "Leave Days",
        "WFH Days",
        "Attendance Rate",
        "Absenteeism Rate",
        "Overtime Hours",
    ]
    for idx, h in enumerate(m_headers, start=1):
        ws_month.cell(row=3, column=idx, value=h)
    style_table_header(ws_month, 3, len(m_headers))

    m_df = (
        att_date.groupby(["month_num", "month_name"], as_index=False)
        .agg(
            scheduled=("attendance_id", "count"),
            worked=("is_worked_day", "sum"),
            absent=("is_absent", "sum"),
            leave=("is_on_leave", "sum"),
            wfh=("is_wfh", "sum"),
            ot=("overtime_hours", "sum"),
        )
        .sort_values("month_num")
        .reset_index(drop=True)
    )
    for i, row in m_df.iterrows():
        r = 4 + i
        vals = [
            row["month_name"],
            int(row["scheduled"]),
            int(row["worked"]),
            int(row["absent"]),
            int(row["leave"]),
            int(row["wfh"]),
            f"=C{r}/B{r}",
            f"=(D{r}+E{r})/B{r}",
            round(float(row["ot"]), 1),
        ]
        for c, val in enumerate(vals, start=1):
            cell = ws_month.cell(row=r, column=c, value=val)
            cell.font = BODY_FONT
            cell.border = THIN_BORDER
            if c in (2, 3, 4, 5, 6):
                cell.number_format = "#,##0"
            elif c in (7, 8):
                cell.number_format = "0.00%"
            elif c == 9:
                cell.number_format = "#,##0.0"

    line_chart = LineChart()
    line_chart.title = "Monthly Absenteeism Rate Trend (2025)"
    line_chart.y_axis.title = "Absenteeism Rate"
    m_data = Reference(ws_month, min_col=8, min_row=3, max_row=15)
    m_cats = Reference(ws_month, min_col=1, min_row=4, max_row=15)
    line_chart.add_data(m_data, titles_from_data=True)
    line_chart.set_categories(m_cats)
    line_chart.width = 20
    line_chart.height = 10
    ws_month.add_chart(line_chart, "A18")
    auto_fit_columns(ws_month)

    # =========================================================================
    # SHEET 3: Leave & Shift Analysis
    # =========================================================================
    ws_ls = wb.create_sheet("Leave & Shift Analysis")
    ws_ls["A1"] = "Leave Type & Approval Breakdown"
    ws_ls["A1"].font = SECTION_FONT

    lv_headers = ["Leave Type", "Total Requests", "Approved", "Pending", "Rejected", "Approval Rate"]
    for idx, h in enumerate(lv_headers, start=1):
        ws_ls.cell(row=3, column=idx, value=h)
    style_table_header(ws_ls, 3, len(lv_headers))

    lv_piv = (
        fact_leaves.pivot_table(
            index="leave_type", columns="approval_status", values="leave_id", aggfunc="count", fill_value=0
        )
        .reset_index()
    )
    for col in ("Approved", "Pending", "Rejected"):
        if col not in lv_piv.columns:
            lv_piv[col] = 0

    for i, row in lv_piv.iterrows():
        r = 4 + i
        vals = [
            row["leave_type"],
            f"=SUM(C{r}:E{r})",
            int(row["Approved"]),
            int(row["Pending"]),
            int(row["Rejected"]),
            f"=C{r}/B{r}",
        ]
        for c, val in enumerate(vals, start=1):
            cell = ws_ls.cell(row=r, column=c, value=val)
            cell.font = BODY_FONT
            cell.border = THIN_BORDER
            if c in (2, 3, 4, 5):
                cell.number_format = "#,##0"
            elif c == 6:
                cell.number_format = "0.0%"

    # Shift Performance Table
    ws_ls["A11"] = "Shift Performance Breakdown"
    ws_ls["A11"].font = SECTION_FONT
    sh_headers = ["Shift", "Employees", "Scheduled Logs", "Attendance Rate", "Unplanned Absence %", "Late Arrival %", "Avg Net Hours"]
    for idx, h in enumerate(sh_headers, start=1):
        ws_ls.cell(row=12, column=idx, value=h)
    style_table_header(ws_ls, 12, len(sh_headers))

    sh_df = (
        fact_att.groupby("shift", as_index=False)
        .agg(
            employees=("employee_id", "nunique"),
            scheduled=("attendance_id", "count"),
            att_rate=("is_worked_day", "mean"),
            unplanned=("is_absent", "mean"),
            late=("is_late", "mean"),
            avg_hrs=("net_working_hours", lambda s: s[s > 0].mean()),
        )
    )
    for i, row in sh_df.iterrows():
        r = 13 + i
        vals = [
            row["shift"],
            int(row["employees"]),
            int(row["scheduled"]),
            round(float(row["att_rate"]), 4),
            round(float(row["unplanned"]), 4),
            round(float(row["late"]), 4),
            round(float(row["avg_hrs"]), 2),
        ]
        for c, val in enumerate(vals, start=1):
            cell = ws_ls.cell(row=r, column=c, value=val)
            cell.font = BODY_FONT
            cell.border = THIN_BORDER
            if c in (2, 3):
                cell.number_format = "#,##0"
            elif c in (4, 5, 6):
                cell.number_format = "0.00%"
            elif c == 7:
                cell.number_format = "0.00"

    auto_fit_columns(ws_ls)

    # =========================================================================
    # SHEET 4: Employee Watchlist
    # =========================================================================
    ws_emp = wb.create_sheet("Employee Watchlist")
    emp_cols = [
        ("employee_id", "Employee ID"),
        ("full_name", "Full Name"),
        ("department", "Department"),
        ("role", "Role"),
        ("shift", "Shift"),
        ("location", "Location"),
        ("tenure_years", "Tenure (Yrs)"),
        ("performance_rating", "Perf Rating"),
        ("scheduled_days", "Scheduled Days"),
        ("worked_days", "Worked Days"),
        ("absent_days", "Unplanned Absences"),
        ("leave_days", "Leave Days"),
        ("late_days", "Late Days"),
        ("wfh_days", "WFH Days"),
        ("avg_net_hours", "Avg Net Hours"),
        ("total_overtime_hours", "Total OT Hours"),
        ("attendance_rate_pct", "Attendance %"),
        ("absenteeism_rate_pct", "Absenteeism %"),
        ("bradford_score", "Bradford Score"),
        ("risk_tier", "Risk Tier"),
    ]

    for idx, (_, label) in enumerate(emp_cols, start=1):
        ws_emp.cell(row=1, column=idx, value=label)
    style_table_header(ws_emp, 1, len(emp_cols))
    ws_emp.freeze_panes = "A2"
    ws_emp.auto_filter.ref = f"A1:{get_column_letter(len(emp_cols))}{len(emp_sum) + 1}"

    emp_sorted = emp_sum.sort_values(["bradford_score", "absent_days"], ascending=[False, False]).reset_index(drop=True)
    for i, row in emp_sorted.iterrows():
        r = 2 + i
        for c, (col_key, _) in enumerate(emp_cols, start=1):
            val = row[col_key]
            if col_key in ("attendance_rate_pct", "absenteeism_rate_pct"):
                val = round(float(val) / 100.0, 4)
            cell = ws_emp.cell(row=r, column=c, value=val)
            cell.font = BODY_FONT
            cell.border = THIN_BORDER
            if col_key in ("attendance_rate_pct", "absenteeism_rate_pct"):
                cell.number_format = "0.00%"
            elif col_key == "risk_tier":
                if val == "High Risk":
                    cell.fill = RED_FILL
                    cell.font = BOLD_FONT
                elif val == "Watchlist":
                    cell.fill = AMBER_FILL
                else:
                    cell.fill = GREEN_FILL

    ws_emp.conditional_formatting.add(
        f"S2:S{len(emp_sorted) + 1}",
        ColorScaleRule(
            start_type="min", start_color="C6F6D5",
            mid_type="num", mid_value=400, mid_color="FEFCBF",
            end_type="num", end_value=900, end_color="FEB2B2",
        ),
    )
    auto_fit_columns(ws_emp, min_width=11, max_width=24)

    # =========================================================================
    # SHEET 5: Department Benchmarking
    # =========================================================================
    ws_bench = wb.create_sheet("Department Benchmarking")
    ws_bench.merge_cells("A1:N1")
    ws_bench["A1"] = "DEPARTMENT BENCHMARKING & COMPOSITE PERFORMANCE SCORECARD"
    ws_bench["A1"].fill = NAVY_FILL
    ws_bench["A1"].font = TITLE_FONT
    ws_bench["A1"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws_bench.row_dimensions[1].height = 30

    ws_bench["A2"] = "Weights: 35% Attendance Rate | 20% Low Unplanned Absence | 15% Punctuality | 15% Low At-Risk % | 15% Balanced OT/Employee"
    ws_bench["A2"].font = KPI_LABEL_FONT

    b_headers = [
        "Rank", "Department", "Headcount", "Attendance %", "Absenteeism %",
        "Unplanned %", "Avg Net Hours", "Total OT Hours", "OT Hrs / Emp",
        "Late Arrival %", "Approved Leave / Emp", "At-Risk Count", "Composite Score", "Benchmark Status"
    ]
    for idx, h in enumerate(b_headers, start=1):
        ws_bench.cell(row=4, column=idx, value=h)
    style_table_header(ws_bench, 4, len(b_headers))

    for i, row in bench_df.iterrows():
        r = 5 + i
        vals = [
            int(row["performance_rank"]),
            row["department"],
            int(row["headcount"]),
            round(float(row["attendance_rate_pct"]) / 100.0, 4),
            round(float(row["absenteeism_rate_pct"]) / 100.0, 4),
            round(float(row["unplanned_absence_pct"]) / 100.0, 4),
            round(float(row["avg_net_hours"]), 2),
            round(float(row["total_overtime_hours"]), 1),
            round(float(row["ot_hours_per_employee"]), 1),
            round(float(row["late_arrival_pct"]) / 100.0, 4),
            round(float(row["leave_days_per_employee"]), 1),
            int(row["risk_employee_count"]),
            round(float(row["benchmark_score"]), 1),
            row["benchmark_status"],
        ]
        for c, val in enumerate(vals, start=1):
            cell = ws_bench.cell(row=r, column=c, value=val)
            cell.font = BOLD_FONT if c in (1, 2, 13) else BODY_FONT
            cell.border = THIN_BORDER
            if c in (4, 5, 6, 10):
                cell.number_format = "0.00%"
            elif c in (3, 12):
                cell.number_format = "#,##0"
            elif c in (7,):
                cell.number_format = "0.00"
            elif c in (8, 9, 11, 13):
                cell.number_format = "#,##0.0"

    ws_bench.conditional_formatting.add(
        f"M5:M{4 + len(bench_df)}",
        ColorScaleRule(start_type="min", start_color="FEB2B2", mid_type="percentile", mid_value=50, mid_color="FEFCBF", end_type="max", end_color="C6F6D5"),
    )

    b_chart = BarChart()
    b_chart.title = "Department Composite Performance Score (0-100)"
    b_chart.y_axis.title = "Score"
    b_data = Reference(ws_bench, min_col=13, min_row=4, max_row=4 + len(bench_df))
    b_cats = Reference(ws_bench, min_col=2, min_row=5, max_row=4 + len(bench_df))
    b_chart.add_data(b_data, titles_from_data=True)
    b_chart.set_categories(b_cats)
    b_chart.legend = None
    b_chart.width = 18
    b_chart.height = 9
    ws_bench.add_chart(b_chart, "A13")
    auto_fit_columns(ws_bench, min_width=11, max_width=34)

    # =========================================================================
    # SHEET 6: Overtime Analysis
    # =========================================================================
    ws_ot = wb.create_sheet("Overtime Analysis")
    ws_ot.merge_cells("A1:I1")
    ws_ot["A1"] = "OVERTIME, WORKLOAD IMBALANCE & BURNOUT LAG ANALYSIS"
    ws_ot["A1"].fill = NAVY_FILL
    ws_ot["A1"].font = TITLE_FONT
    ws_ot["A1"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws_ot.row_dimensions[1].height = 30

    # Compute dynamic lag Pearson r and p-value from cleaned attendance data
    att_m = fact_att.merge(
        dim_date[["date_key", "month_num"]], left_on="attendance_date", right_on="date_key", how="left"
    )
    emp_m = (
        att_m.groupby(["employee_id", "month_num"], as_index=False)
        .agg(ot=("overtime_hours", "sum"), unpl=("is_absent", lambda s: s.mean() * 100.0))
        .sort_values(["employee_id", "month_num"])
    )
    emp_m["prev_ot"] = emp_m.groupby("employee_id")["ot"].shift(1)
    valid_lag = emp_m.dropna(subset=["prev_ot"])
    r_lag, p_lag = pearsonr(valid_lag["prev_ot"], valid_lag["unpl"])

    # KPI cards on Sheet 6
    ot_kpis = [
        ("A", "B", "Total Org Overtime (Hrs)", "=SUM('Employee Watchlist'!P2:P251)", "#,##0.0"),
        ("C", "D", "Avg Overtime / Employee", "=AVERAGE('Employee Watchlist'!P2:P251)", "0.0"),
        ("E", "F", "High OT Outliers (Top 10%)", "=COUNTIF(I18:I42,\"High Overtime Outlier\")", "#,##0"),
        ("G", "I", "Caveat: Correlation != Causation", f"Lag r = {r_lag:.3f} (p = {p_lag:.3f})", "@"),
    ]
    for c1, c2, label, val, fmt in ot_kpis:
        if c1 != c2:
            ws_ot.merge_cells(f"{c1}3:{c2}3")
            ws_ot.merge_cells(f"{c1}4:{c2}4")
        ws_ot[f"{c1}3"] = label
        ws_ot[f"{c1}3"].font = KPI_LABEL_FONT
        ws_ot[f"{c1}3"].fill = LIGHT_BLUE_FILL
        ws_ot[f"{c1}3"].alignment = Alignment(horizontal="center")
        ws_ot[f"{c1}4"] = val
        ws_ot[f"{c1}4"].font = KPI_VAL_FONT if fmt != "@" else BOLD_FONT
        ws_ot[f"{c1}4"].fill = LIGHT_BLUE_FILL
        ws_ot[f"{c1}4"].alignment = Alignment(horizontal="center", vertical="center")
        if fmt != "@":
            ws_ot[f"{c1}4"].number_format = fmt

    # Shift OT comparison (Rows 6-10)
    ws_ot["A6"] = "Shift-Wise Overtime Comparison"
    ws_ot["A6"].font = SECTION_FONT
    sh_ot_headers = ["Shift", "Headcount", "Total OT Hours", "OT Hrs / Employee"]
    for idx, h in enumerate(sh_ot_headers, start=1):
        ws_ot.cell(row=7, column=idx, value=h)
    style_table_header(ws_ot, 7, len(sh_ot_headers))

    sh_ot = (
        ot_df.groupby("shift", as_index=False)
        .agg(emp=("employee_id", "count"), ot=("total_overtime_hours", "sum"))
        .sort_values("ot", ascending=False)
        .reset_index(drop=True)
    )
    for i, row in sh_ot.iterrows():
        r = 8 + i
        for c, val in enumerate([row["shift"], int(row["emp"]), round(float(row["ot"]), 1), f"=C{r}/B{r}"], start=1):
            cell = ws_ot.cell(row=r, column=c, value=val)
            cell.font = BODY_FONT
            cell.border = THIN_BORDER
            if c == 2:
                cell.number_format = "#,##0"
            elif c in (3, 4):
                cell.number_format = "#,##0.0"

    # Prior-Month OT vs Next-Month Unplanned Absence (Rows 6-11, Cols F-I)
    ws_ot["F6"] = "Prior-Month OT vs. Next-Month Unplanned Absence (Association Only)"
    ws_ot["F6"].font = SECTION_FONT
    lag_headers = ["Prior-Month OT Bucket", "Employee-Months", "Avg Prior OT (Hrs)", "Next-Month Unplanned %"]
    for idx, h in enumerate(lag_headers, start=6):
        ws_ot.cell(row=7, column=idx, value=h)
    for col in range(6, 10):
        cell = ws_ot.cell(row=7, column=col)
        cell.fill = SLATE_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN_BORDER

    for i, row in ot_lag_df.iterrows():
        r = 8 + i
        vals = [
            row["prev_month_ot_bucket"],
            int(row["employee_months"]),
            round(float(row["avg_prev_month_ot"]), 2),
            round(float(row["avg_next_month_unplanned_pct"]) / 100.0, 4),
        ]
        for offset, val in enumerate(vals):
            cell = ws_ot.cell(row=r, column=6 + offset, value=val)
            cell.font = BODY_FONT
            cell.border = THIN_BORDER
            if offset == 1:
                cell.number_format = "#,##0"
            elif offset == 2:
                cell.number_format = "0.00"
            elif offset == 3:
                cell.number_format = "0.00%"

    # Top 25 Overtime Outliers Table (Rows 16-42)
    ws_ot["A16"] = "Top 25 Employees by Annual Overtime Hours"
    ws_ot["A16"].font = SECTION_FONT
    top_ot_headers = [
        "Employee ID", "Full Name", "Department", "Shift", "Total Net Hours",
        "Total OT Hours", "OT % of Net Hours", "OT Z-Score", "Workload Flag"
    ]
    for idx, h in enumerate(top_ot_headers, start=1):
        ws_ot.cell(row=17, column=idx, value=h)
    style_table_header(ws_ot, 17, len(top_ot_headers))
    ws_ot.auto_filter.ref = f"A17:I{17 + len(ot_df.head(25))}"

    top25_ot = ot_df.head(25).reset_index(drop=True)
    for i, row in top25_ot.iterrows():
        r = 18 + i
        vals = [
            row["employee_id"],
            row["full_name"],
            row["department"],
            row["shift"],
            round(float(row["total_net_hours"]), 1),
            round(float(row["total_overtime_hours"]), 1),
            round(float(row["ot_share_of_hours_pct"]) / 100.0, 4),
            round(float(row["ot_z_score"]), 2),
            row["workload_flag"],
        ]
        for c, val in enumerate(vals, start=1):
            cell = ws_ot.cell(row=r, column=c, value=val)
            cell.font = BODY_FONT
            cell.border = THIN_BORDER
            if c in (5, 6):
                cell.number_format = "#,##0.0"
            elif c == 7:
                cell.number_format = "0.00%"
            elif c == 8:
                cell.number_format = "0.00"
            elif c == 9 and val == "High Overtime Outlier":
                cell.fill = RED_FILL
                cell.font = BOLD_FONT

    ws_ot.conditional_formatting.add(
        f"F18:F{17 + len(top25_ot)}",
        ColorScaleRule(start_type="min", start_color="FEFCBF", end_type="max", end_color="FEB2B2"),
    )

    ot_chart = BarChart()
    ot_chart.title = "Next-Month Unplanned Absence % by Prior-Month OT Bucket"
    ot_chart.y_axis.title = "Unplanned Absence %"
    ot_data = Reference(ws_ot, min_col=9, min_row=7, max_row=7 + len(ot_lag_df))
    ot_cats = Reference(ws_ot, min_col=6, min_row=8, max_row=7 + len(ot_lag_df))
    ot_chart.add_data(ot_data, titles_from_data=True)
    ot_chart.set_categories(ot_cats)
    ot_chart.legend = None
    ot_chart.width = 16
    ot_chart.height = 9
    ws_ot.add_chart(ot_chart, "K6")

    auto_fit_columns(ws_ot, min_width=12, max_width=28)

    # =========================================================================
    # SHEET 7: Data Quality Report
    # =========================================================================
    ws_dq = wb.create_sheet("Data Quality Report")
    ws_dq.merge_cells("A1:F1")
    ws_dq["A1"] = "DATA QUALITY AUDIT & CLEANING REPORT (PYTHON / PANDAS)"
    ws_dq["A1"].fill = NAVY_FILL
    ws_dq["A1"].font = TITLE_FONT
    ws_dq["A1"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws_dq.row_dimensions[1].height = 30

    dq_kpis = [
        ("A", "B", "Raw Attendance Records", "=C7"),
        ("C", "D", "Actionable Anomalies Resolved", "=D13"),
        ("E", "F", "Final Clean Records (0 Issues)", "=C14"),
    ]
    for c1, c2, label, formula in dq_kpis:
        ws_dq.merge_cells(f"{c1}3:{c2}3")
        ws_dq.merge_cells(f"{c1}4:{c2}4")
        ws_dq[f"{c1}3"] = label
        ws_dq[f"{c1}3"].font = KPI_LABEL_FONT
        ws_dq[f"{c1}3"].fill = LIGHT_BLUE_FILL
        ws_dq[f"{c1}3"].alignment = Alignment(horizontal="center")
        ws_dq[f"{c1}4"] = formula
        ws_dq[f"{c1}4"].font = KPI_VAL_FONT
        ws_dq[f"{c1}4"].fill = LIGHT_BLUE_FILL
        ws_dq[f"{c1}4"].alignment = Alignment(horizontal="center")
        ws_dq[f"{c1}4"].number_format = "#,##0"

    dq_headers = ["Quality Metric", "Dimension", "Detected Count", "Corrected / Removed", "Remaining Issues", "Resolution Action"]
    for idx, h in enumerate(dq_headers, start=1):
        ws_dq.cell(row=6, column=idx, value=h)
    style_table_header(ws_dq, 6, len(dq_headers))

    for i, row in dq_df.iterrows():
        r = 7 + i
        vals = [
            row["metric"],
            row["category"],
            int(row["detected_count"]),
            int(row["corrected_or_removed"]),
            int(row["remaining_issues"]),
            row["resolution_action"],
        ]
        for c, val in enumerate(vals, start=1):
            cell = ws_dq.cell(row=r, column=c, value=val)
            cell.font = BOLD_FONT if "Final" in str(row["metric"]) or "Total" in str(row["metric"]) else BODY_FONT
            cell.border = THIN_BORDER
            if c in (3, 4, 5):
                cell.number_format = "#,##0"
            if c == 5 and val == 0:
                cell.fill = GREEN_FILL

    auto_fit_columns(ws_dq, min_width=14, max_width=58)

    # =========================================================================
    # SHEET 8: HR Recommendations
    # =========================================================================
    ws_hr = wb.create_sheet("HR Recommendations")
    ws_hr.merge_cells("A1:F1")
    ws_hr["A1"] = "AUTOMATED DATA-DRIVEN HR BUSINESS RECOMMENDATIONS"
    ws_hr["A1"].fill = NAVY_FILL
    ws_hr["A1"].font = TITLE_FONT
    ws_hr["A1"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws_hr.row_dimensions[1].height = 30

    hr_kpis = [
        ("A", "B", "Total Recommendations", f"=COUNTA(A7:A{6 + len(hr_recs_df)})"),
        ("C", "D", "High Priority Actions", f"=COUNTIF(D7:D{6 + len(hr_recs_df)},\"High\")"),
        ("E", "F", "Medium / Low Priority Actions", f"=COUNTIF(D7:D{6 + len(hr_recs_df)},\"Medium\")+COUNTIF(D7:D{6 + len(hr_recs_df)},\"Low\")"),
    ]
    for c1, c2, label, formula in hr_kpis:
        ws_hr.merge_cells(f"{c1}3:{c2}3")
        ws_hr.merge_cells(f"{c1}4:{c2}4")
        ws_hr[f"{c1}3"] = label
        ws_hr[f"{c1}3"].font = KPI_LABEL_FONT
        ws_hr[f"{c1}3"].fill = LIGHT_BLUE_FILL
        ws_hr[f"{c1}3"].alignment = Alignment(horizontal="center")
        ws_hr[f"{c1}4"] = formula
        ws_hr[f"{c1}4"].font = KPI_VAL_FONT
        ws_hr[f"{c1}4"].fill = LIGHT_BLUE_FILL
        ws_hr[f"{c1}4"].alignment = Alignment(horizontal="center")
        ws_hr[f"{c1}4"].number_format = "#,##0"

    hr_headers = ["ID", "Focus Area", "Scope", "Priority", "Observed Metric (From Dataset)", "Recommended HR Action"]
    for idx, h in enumerate(hr_headers, start=1):
        ws_hr.cell(row=6, column=idx, value=h)
    style_table_header(ws_hr, 6, len(hr_headers))
    ws_hr.auto_filter.ref = f"A6:F{6 + len(hr_recs_df)}"

    for i, row in hr_recs_df.iterrows():
        r = 7 + i
        ws_hr.row_dimensions[r].height = 32
        vals = [row["rec_id"], row["focus_area"], row["scope"], row["priority"], row["observed_metric"], row["recommendation"]]
        for c, val in enumerate(vals, start=1):
            cell = ws_hr.cell(row=r, column=c, value=val)
            cell.font = BODY_FONT
            cell.border = THIN_BORDER
            cell.alignment = Alignment(vertical="center", wrap_text=True)
            if c == 4:
                cell.alignment = Alignment(horizontal="center", vertical="center")
                cell.font = BOLD_FONT
                if val == "High":
                    cell.fill = RED_FILL
                elif val == "Medium":
                    cell.fill = AMBER_FILL
                else:
                    cell.fill = GREEN_FILL

    auto_fit_columns(ws_hr, min_width=12, max_width=54)

    wb.save(OUT_PATH)
    print(f"Saved enhanced 8-sheet Excel report: {OUT_PATH}")


if __name__ == "__main__":
    build_workbook()
