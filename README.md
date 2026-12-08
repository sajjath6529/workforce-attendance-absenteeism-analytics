# Workforce Attendance & Employee Absenteeism Analytics

End-to-end Data Analyst portfolio project built with **Python (Pandas, Matplotlib, Seaborn, OpenPyXL)**, **MySQL 8.0**, **Excel**, and **Power BI** to analyze employee attendance, absenteeism patterns, overtime workload, leave utilization, department benchmarking, and rule-based absenteeism risk across FY 2025.

---

## 1. Project Introduction & Business Problem

Organizations often struggle to track workforce reliability, spot chronic short-term absenteeism early, and balance overtime across teams and shifts. Raw HR attendance logs typically suffer from duplicate punches, missing check-outs, and inconsistent status labels, making reliable reporting difficult.

This project transforms raw daily attendance logs, employee master data, leave requests, and company holiday records into an integrated analytics pipeline—combining Python data engineering, MySQL analytical querying, an 8-sheet Excel executive workbook, calendar heatmaps, and a 4-page Power BI dashboard blueprint.

---

## 2. Project Objectives

1. **Audit & Clean Raw Attendance Logs**: Detect and resolve duplicates, non-standard status strings, negative overtime entries, and missing punch-out timestamps.
2. **Quantify Workforce Attendance & Leave Patterns**: Track attendance rates, planned vs. unplanned absenteeism, WFH share, weekday spikes, and shift disparities.
3. **Evaluate Absenteeism Risk (Rule-Based)**: Compute employee-level and monthly Bradford Factor scores ($S^2 \times D$) to surface high-risk absenteeism patterns without treating it as a predictive ML model.
4. **Analyze Overtime & Workload Balance**: Identify high-overtime outliers and examine lagged associations between heavy overtime and subsequent unplanned absences.
5. **Benchmark Departments & Automate HR Recommendations**: Rank all 6 departments using transparent metrics and programmatically generate HR recommendations from observed data.

---

## 3. Tools & Technologies

| Layer | Tools Used |
|---|---|
| **Data Generation & Cleaning** | Python 3.11, Pandas, NumPy, SciPy |
| **Visualizations & Heatmaps** | Matplotlib, Seaborn |
| **Database & SQL Analytics** | MySQL 8.0 (CTEs, Window Functions, Views, `CASE`, `LOAD DATA LOCAL INFILE`) |
| **Spreadsheet Reporting** | Microsoft Excel (`openpyxl` — formulas, charts, conditional formatting, filters) |
| **BI & Executive Dashboarding** | Power BI Desktop (Star Schema, DAX Measures, 4-Page Dashboard Guide) |

---

## 4. Dataset Description

The FY 2025 synthetic workforce dataset (`data/raw/`) models an organization of **250 employees** across **6 departments** (`Engineering`, `Customer Support`, `Sales`, `Operations`, `Finance`, `HR`), **3 office locations** (`Bengaluru`, `Mumbai`, `Hyderabad`), and **3 shifts** (`Morning`, `General`, `Night`):

- `employees.csv`: 250 employee profiles (role, shift, location, hire date, salary, performance rating, manager ID).
- `attendance_logs_raw.csv`: 63,509 daily logs containing intentionally injected anomalies for cleaning practice.
- `leave_requests.csv`: 2,309 leave requests across Sick, Casual, Earned, and Unpaid leave types with approval statuses.
- `holidays_2025.csv`: 12 company holidays in FY 2025.

---

## 5. Data Cleaning Process & Quality Report

Executed by [02_clean_and_eda.py](scripts/02_clean_and_eda.py) and logged to [data_quality_report.csv](data/cleaned/data_quality_report.csv):

| Quality Check | Detected | Corrected / Removed | Resolution Action |
|---|---|---|---|
| **Raw Attendance Records** | 63,509 | — | Loaded from `data/raw/attendance_logs_raw.csv` |
| **Duplicate `attendance_id` Rows** | 629 | 629 removed | Deduplicated keeping first occurrence |
| **Non-Standard Status Strings** | 1,308 | 1,308 fixed | Normalized casing/typos (`"P"`, `"present"`, `"Work From Home"`, etc.) into 6 canonical statuses |
| **Negative Overtime Entries** | 40 | 40 fixed | Reset invalid values ($<0$) to `0.0` hours |
| **Missing Check-Out (Worked Days)** | 713 | 713 imputed | Imputed standard shift duration (`9.0h` full shift, `4.5h` Half-Day) |
| **Expected Blank Punches (Absent/Leave)** | 3,452 | Retained | Valid empty timestamps for non-working statuses |
| **Final Cleaned Attendance Records** | **62,880** | **100% valid** | Exported to `data/cleaned/fact_attendance.csv` |

---

## 6. Feature Engineering & Analytical Modules

Implemented across [02_clean_and_eda.py](scripts/02_clean_and_eda.py) and [04_workforce_analytics_modules.py](scripts/04_workforce_analytics_modules.py):

- **Working Hours & Tardiness**: Computed `gross_hours`, `net_working_hours` (deducting a 1-hour break on shifts $>6\text{ hrs}$), and `late_minutes` relative to scheduled shift start (`09:00`, `10:00`, `21:00`).
- **Bradford Factor Risk Classification** *(Rule-Based Indicator, Not ML)*:
  $$\text{Bradford Score} = S^2 \times D$$
  where $S$ = separate unplanned absence spells and $D$ = total unplanned absent days.
  - **Normal**: $< 400$ (`185` employees)
  - **Watchlist**: $400\text{–}899$ (`27` employees)
  - **High Risk**: $\ge 900$ (`38` employees)
  - Monthly cumulative transitions (`Escalated`, `Improved`, `Unchanged`) tracked in `agg_employee_risk_monthly.csv`.
- **Overtime & Workload Analysis**: Computed employee overtime Z-scores, 90th-percentile high-overtime flags (`25` outliers $\ge 98.38\text{ hrs}$), shift/department comparisons, and lagged prior-month OT vs. next-month unplanned absence (`agg_overtime_burnout_lag.csv`).
- **Department Benchmarking**: Transparent 0–100 composite score weighting Attendance Rate (`35%`), Low Unplanned Absence (`20%`), Punctuality (`15%`), Low At-Risk % (`15%`), and Balanced OT/Employee (`15%`).
- **365-Day Calendar Grid**: `fact_attendance_calendar.csv` (`91,250` rows = 250 employees $\times$ 365 days) labeling `Present`, `Absent`, `Leave`, `Weekend`, and `Holiday`.

---

## 7. Attendance Calendar Heatmaps

Generated by [05_attendance_heatmaps.py](scripts/05_attendance_heatmaps.py) in `reports/figures/`:
- `attendance_calendar_heatmap_yearly.png`: 365-day Employee $\times$ Date color-coded matrix comparing top 30 high-risk/watchlist employees against 10 normal employees.
- `attendance_calendar_heatmap_monthly.png`: 12-month daily organization calendar heatmap highlighting Monday/Friday and seasonal spikes.
- `department_monthly_absence_heatmap.png`: Department $\times$ Month and Department $\times$ Weekday absenteeism heatmaps.
- `overtime_workload_analysis.png`: Department overtime per employee and lagged overtime-absence association.

---

## 8. SQL Analysis (MySQL 8.0)

- [01_schema.sql](sql/01_schema.sql): Star-schema DDL (`dim_date`, `dim_employees`, `fact_attendance`, `fact_leaves`) with primary/foreign keys, indexes, and `vw_attendance_enriched`.
- [02_load_data.sql](sql/02_load_data.sql): `LOAD DATA LOCAL INFILE` commands for cleaned CSVs.
- [03_analysis_queries.sql](sql/03_analysis_queries.sql): Core executive KPI, department, shift, weekday, MoM, Bradford Factor, overtime lag, leave, tardiness, and performance rating queries.
- [04_enhanced_analytics.sql](sql/04_enhanced_analytics.sql): Advanced MySQL 8.0 analytical queries and `vw_employee_risk_summary` view covering risk ranking, monthly risk transitions, 8-metric department benchmarking, calendar heatmap feeds, OT Z-score leaderboards, OT-to-absence lag, leave utilization, employee consistency (`STDDEV_POP`), 3-month rolling trends, shift performance, and SQL rule-based HR recommendations.
- [05_validation.sql](sql/05_validation.sql) & [run_mysql_pipeline.ps1](sql/run_mysql_pipeline.ps1): Interactive PowerShell runner (prompts securely for MySQL root password in the terminal) that executes all SQL scripts and saves query/validation outputs to `sql/outputs/`.

---

## 9. Excel Reporting

[03_build_excel_report.py](scripts/03_build_excel_report.py) builds [Workforce_Attendance_Analysis.xlsx](reports/Workforce_Attendance_Analysis.xlsx) with **8 formatted sheets**, dynamic Excel formulas, KPI cards, auto-filters, conditional formatting, and charts:
1. `Executive Summary`
2. `Monthly Trends`
3. `Leave & Shift Analysis`
4. `Employee Watchlist`
5. `Department Benchmarking`
6. `Overtime Analysis`
7. `Data Quality Report`
8. `HR Recommendations`

---

## 10. Power BI Dashboard Instructions

Follow [PowerBI_Dashboard_Guide.md](powerbi/PowerBI_Dashboard_Guide.md) and [dax_measures.dax](powerbi/dax_measures.dax) for star-schema relationships, DAX measures, and visual-by-visual setup across 4 pages to save `powerbi/Workforce_Attendance_Analytics.pbix`:
1. **Page 1: Executive Overview**
2. **Page 2: Attendance & Absenteeism Analysis**
3. **Page 3: Department & Shift Analysis**
4. **Page 4: Employee Risk & Overtime Analysis**

*(Note: Because Power BI `.pbix` creation requires Power BI Desktop GUI interaction, only the cleaned CSV datasets, DAX measures file, and step-by-step build guide are included here until saved from Power BI Desktop.)*

---

## 11. Key Business Findings (FY 2025)

- **Overall Workforce Health**: **94.58%** attendance rate, **5.42%** total absenteeism (**2.23%** unplanned), **8.06 hrs/day** average net working time, and **16,476.3** total overtime hours.
- **Department Benchmarking Ranking**:
  1. **HR** (Rank #1, Score `100.0` — *Best Performing*): `96.99%` attendance, `1.16%` unplanned absence, `0` at-risk employees.
  2. **Finance** (Rank #2, Score `86.2`): `96.58%` attendance, `1.45%` unplanned absence.
  3. **Engineering** (Rank #3, Score `75.9` — *High Overtime*): `96.37%` attendance, `69.4` OT hrs/employee (`5,485.5` total OT hrs).
  4. **Operations** (Rank #4, Score `46.1` — *High Overtime | Attendance Challenge*): `94.21%` attendance, highest per-capita OT (`101.2` hrs/employee).
  5. **Sales** (Rank #5, Score `30.8` — *Attendance Challenge*): `93.05%` attendance, `13.42%` late arrival rate, `20` at-risk employees.
  6. **Customer Support** (Rank #6, Score `3.8` — *Needs Improvement*): `91.46%` attendance, `3.57%` unplanned absence, `14.29%` late arrival rate, `81.5` OT hrs/employee, `28` at-risk employees.
- **Night Shift Disparity**: Night shift attendance (`91.22%`, `3.77%` unplanned absence) lags Morning shift (`95.13%`, `1.96%` unplanned absence).
- **Monday / Friday Spike**: Absenteeism reaches **6.53%** on Mondays and **6.60%** on Fridays vs. **4.64%–4.88%** mid-week (Tue–Thu).
- **Overtime & Subsequent Absence Association**: Employee-months with **>18 hrs** prior-month overtime averaged **3.09%** next-month unplanned absence vs. **1.96%** at **0 hrs** (overall linear Pearson $r = 0.015$, $p = 0.4327$; *association only—does not prove causation*).

---

## 12. Automated HR Recommendations

Generated dynamically from dataset thresholds in [hr_recommendations.csv](data/cleaned/hr_recommendations.csv) (`12` actionable items):
- **Customer Support & Sales (`High`)**: Run absence-pattern reviews, return-to-work check-ins, and HRBP wellness reviews for High-Risk Bradford employees (`21` in Customer Support, `10` in Sales), plus review shift start times/grace windows for late arrivals (`14.29%` and `13.42%`).
- **Operations & Customer Support (`High`)**: Rebalance sprint/shift capacity to relieve elevated overtime (`101.2` and `81.5` OT hrs/employee vs. `65.9` org average).
- **Night Shift (`High`)**: Collect Night-shift employee feedback, review rotation fairness, and strengthen shift wellness support.
- **Organization-Wide (`Medium`)**: Introduce flexible Monday/Friday hybrid options to reduce adjacent-to-weekend unplanned absences, and cap consecutive high-overtime months for the `25` OT outliers.
- **Managers (`Low`)**: Enforce a 48-hour leave-approval SLA (`187` pending requests, `8.1%` of `2,309` requests).

---

## 13. Project Folder Structure

```text
├── data/
│   ├── raw/
│   │   ├── employees.csv
│   │   ├── attendance_logs_raw.csv
│   │   ├── leave_requests.csv
│   │   └── holidays_2025.csv
│   └── cleaned/
│       ├── dim_employees.csv
│       ├── dim_date.csv
│       ├── fact_attendance.csv
│       ├── fact_leaves.csv
│       ├── fact_attendance_calendar.csv
│       ├── agg_employee_summary.csv
│       ├── agg_employee_risk_monthly.csv
│       ├── agg_department_risk.csv
│       ├── agg_department_monthly.csv
│       ├── agg_department_benchmarking.csv
│       ├── agg_overtime_workload.csv
│       ├── agg_overtime_burnout_lag.csv
│       ├── data_quality_report.csv
│       └── hr_recommendations.csv
├── scripts/
│   ├── 01_generate_dataset.py
│   ├── 02_clean_and_eda.py
│   ├── 03_build_excel_report.py
│   ├── 04_workforce_analytics_modules.py
│   └── 05_attendance_heatmaps.py
├── sql/
│   ├── 01_schema.sql
│   ├── 02_load_data.sql
│   ├── 03_analysis_queries.sql
│   ├── 04_enhanced_analytics.sql
│   ├── 05_validation.sql
│   └── run_mysql_pipeline.ps1
├── reports/
│   ├── Workforce_Attendance_Analysis.xlsx
│   └── figures/
│       ├── attendance_calendar_heatmap_yearly.png
│       ├── attendance_calendar_heatmap_monthly.png
│       ├── department_monthly_absence_heatmap.png
│       └── overtime_workload_analysis.png
└── powerbi/
    ├── PowerBI_Dashboard_Guide.md
    └── dax_measures.dax
```

---

## 14. Installation & Execution Instructions

1. **Prerequisites**: Python 3.10+ (`pandas`, `numpy`, `scipy`, `openpyxl`, `matplotlib`, `seaborn`), MySQL 8.0, Microsoft Excel, Power BI Desktop.
   ```bash
   pip install pandas numpy scipy openpyxl matplotlib seaborn
   ```
2. **Run Python Pipeline**:
   ```bash
   python scripts/01_generate_dataset.py
   python scripts/02_clean_and_eda.py
   python scripts/04_workforce_analytics_modules.py
   python scripts/05_attendance_heatmaps.py
   python scripts/03_build_excel_report.py
   ```
3. **Run MySQL Scripts (Windows PowerShell — prompts securely for root password)**:
   ```powershell
   cd "D:\Customer Churn & Retention Analysis"
   .\sql\run_mysql_pipeline.ps1
   ```
   This runs `01_schema.sql`, `02_load_data.sql`, `03_analysis_queries.sql`, `04_enhanced_analytics.sql`, and `05_validation.sql`, saving outputs to `sql/outputs/`.
4. **Open Excel & Power BI**:
   - Open `reports/Workforce_Attendance_Analysis.xlsx` in Excel to review the 8 formatted sheets, KPI cards, charts, and conditional formatting.
   - Open Power BI Desktop (`PBIDesktop.exe`) and follow `powerbi/PowerBI_Dashboard_Guide.md` to build and save the 4-page `.pbix` dashboard inside `powerbi/`.
