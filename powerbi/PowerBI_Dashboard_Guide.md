# Power BI Desktop Build Guide & DAX Reference

**Target Output File**: `powerbi/Workforce_Attendance_Analytics.pbix`  
**Installed Power BI Desktop**: `C:\Program Files\Microsoft Power BI Desktop\bin\PBIDesktop.exe`

> **Status Note**: All cleaned CSV datasets, relationships, DAX measures ([dax_measures.dax](dax_measures.dax)), and click-by-click instructions are prepared here. Because creating and saving a `.pbix` binary requires interactive GUI steps in Power BI Desktop, follow Steps 1–5 below to generate `powerbi/Workforce_Attendance_Analytics.pbix`.  
> **Data Disclaimer**: All records represent **synthetic/simulated FY 2025 workforce data**; associations (such as overtime vs. next-month absence) do **not** imply causation.

---

## Step 1: Import Data & Build the Star Schema

1. Open **Power BI Desktop**.
2. Click **Home -> Get data -> Text/CSV** and import these cleaned files from `D:\Customer Churn & Retention Analysis\data\cleaned\`:
   - **Dimensions**: `dim_date.csv`, `dim_employees.csv`
   - **Facts**: `fact_attendance.csv`, `fact_leaves.csv`, `fact_attendance_calendar.csv`
   - **Summaries**: `agg_employee_summary.csv`, `agg_overtime_workload.csv`, `agg_overtime_burnout_lag.csv`
3. In **Transform Data** (Power Query), verify **Use First Row as Headers** and check data types:
   - `dim_date[date_key]`, `dim_employees[hire_date]`, `fact_attendance[attendance_date]`, `fact_leaves[leave_date]`, `fact_attendance_calendar[date_key]` $\rightarrow$ **Date**
   - `net_working_hours`, `overtime_hours`, `gross_hours`, `tenure_years` $\rightarrow$ **Decimal Number**
   - `is_worked_day`, `is_absent`, `is_on_leave`, `is_late`, `is_wfh`, `bradford_score` $\rightarrow$ **Whole Number**
   - `is_weekend`, `is_holiday`, `is_working_day` $\rightarrow$ **True/False**
   - Click **Close & Apply**.
4. Right-click `dim_date` -> **Mark as date table** -> select `date_key`.
5. In **Table view**, select `dim_date[month_name]` -> **Sort by column** -> `month_num`. Select `dim_date[day_name]` -> **Sort by column** -> `day_of_week_num`.
6. In **Model view**, verify **Many-to-One (`* : 1`)**, **Single** cross-filter direction relationships (no many-to-many links):
   - `fact_attendance[employee_id]` $\rightarrow$ `dim_employees[employee_id]`
   - `fact_attendance[attendance_date]` $\rightarrow$ `dim_date[date_key]`
   - `fact_leaves[employee_id]` $\rightarrow$ `dim_employees[employee_id]`
   - `fact_leaves[leave_date]` $\rightarrow$ `dim_date[date_key]`
   - `fact_attendance_calendar[employee_id]` $\rightarrow$ `dim_employees[employee_id]`
   - `fact_attendance_calendar[date_key]` $\rightarrow$ `dim_date[date_key]`
   - `agg_employee_summary[employee_id]` $\rightarrow$ `dim_employees[employee_id]` (`1 : 1` or `* : 1`)
   - `agg_overtime_workload[employee_id]` $\rightarrow$ `dim_employees[employee_id]`

---

## Step 2: Create DAX Measures

Click **Home -> Enter data** -> name the table `_Measures` -> **Load**. Right-click `_Measures` -> **New measure** and paste each measure from [dax_measures.dax](dax_measures.dax).

### Expected KPI Benchmarks (for Validation Against Python & Excel)
| Measure | Expected Unfiltered Value |
|---|---|
| `Total Employees` | `250` |
| `Total Attendance Records` | `62,880` |
| `Present Days` | `59,469` |
| `Absent Days` | `3,411` (`1,403` unplanned + `2,008` leave) |
| `Overall Attendance Rate` | `94.58%` |
| `Absenteeism Rate` | `5.42%` |
| `Unplanned Absenteeism Rate` | `2.23%` |
| `Total Leave Requests` | `2,309` |
| `Approved Leave` | `2,008` |
| `Average Working Hours` | `8.06` |
| `Total Overtime Hours` | `16,476.3` |
| `High Risk Employees` / `Watchlist` / `Normal` | `38` / `27` / `185` |

---

## Step 3: Build the Four Dashboard Pages

Use a consistent corporate palette (**Navy `#1B365D`**, **Slate Blue `#2C5282`**, **Green `#38A169`**, **Amber `#ED8936`**, **Crimson `#E53E3E`**, white cards with subtle borders) and place global slicers (`dim_employees[department]`, `dim_employees[location]`, `dim_employees[shift]`, `dim_date[month_name]`) across the top of each page (choose **Sync slicers** when prompted).

### PAGE 1 – Executive Overview
- **5 KPI Cards** (top row): `Total Employees`, `Overall Attendance Rate`, `Absenteeism Rate`, `Unplanned Absenteeism Rate`, `Total Overtime Hours`.
- **Line Chart** (*Monthly Attendance Trend*): X-axis = `dim_date[month_name]`, Y-axis = `Overall Attendance Rate`.
- **Clustered Bar Chart** (*Department Attendance Comparison*): Y-axis = `dim_employees[department]`, X-axis = `Overall Attendance Rate`, `Unplanned Absenteeism Rate`.
- **Donut Chart** (*Location-Wise Employee Distribution*): Legend = `dim_employees[location]`, Values = `Total Employees`.

### PAGE 2 – Attendance & Absenteeism Analysis
- **Area / Line Chart** (*Daily Attendance Trends*): X-axis = `dim_date[date_key]`, Y-axis = `Overall Attendance Rate`.
- **Line Chart** (*Monthly Attendance & Absenteeism Trends*): X-axis = `dim_date[month_name]`, Y-axis = `Overall Attendance Rate` & `Absenteeism Rate`.
- **Clustered Column Chart** (*Weekday-Wise Absenteeism*): Filter `dim_date[is_weekend] = False`, X-axis = `dim_date[day_name]`, Y-axis = `Absenteeism Rate` (highlights Mon `6.53%` & Fri `6.60%` spikes).
- **Clustered Bar Chart** (*Leave Type Analysis*): Y-axis = `fact_leaves[leave_type]`, Legend = `fact_leaves[approval_status]`, X-axis = `Total Leave Requests`.
- **Matrix Visual** (*Attendance Calendar Insights*):
  - Rows = `dim_date[month_name]`, Columns = `dim_date[day_name]`, Values = `Calendar Daily Absenteeism %` (apply **Conditional formatting -> Background color** light yellow $\rightarrow$ red).

### PAGE 3 – Department & Shift Analysis
- **Clustered Bar Chart** (*Department-Wise Attendance*): Y-axis = `dim_employees[department]`, X-axis = `Department Attendance Rate`.
- **Clustered Column Chart** (*Shift-Wise Attendance*): X-axis = `dim_employees[shift]`, Y-axis = `Shift Attendance Rate` & `Unplanned Absenteeism Rate`.
- **Clustered Bar Chart** (*Location-Wise Analysis*): Y-axis = `dim_employees[location]`, X-axis = `Overall Attendance Rate`, `Average Working Hours`.
- **Matrix Heatmap** (*Monthly Department Absenteeism*): Rows = `dim_employees[department]`, Columns = `dim_date[month_name]`, Values = `Absenteeism Rate` (conditional background color scale).
- **Table Visual** (*Department Performance Comparison*): Columns = `department`, `Total Employees`, `Overall Attendance Rate`, `Absenteeism Rate`, `Late Arrival Rate`, `Average Working Hours`, `Total Overtime Hours`.
- **Table / Matrix Visual** (*Shift Performance Comparison*): Rows = `dim_employees[shift]`, Values = `Total Employees`, `Overall Attendance Rate`, `Unplanned Absenteeism Rate`, `Late Arrival Rate`, `Average Working Hours`, `Total Overtime Hours`.

### PAGE 4 – Employee Risk & Overtime Analysis
- **3 KPI Cards**: `High Risk Employees` (`38`), `Watchlist Employees` (`27`), `Total Overtime Hours` (`16,476.3`).
- **Donut / Bar Chart** (*Bradford Factor Risk Categories*): Legend = `agg_employee_summary[risk_tier]`, Values = Count of `employee_id`. *(Add subtitle: "Rule-based HR indicator, not ML prediction.")*
- **Table** (*Employee Watchlist & High-Risk Summary*): `employee_id`, `full_name`, `department`, `shift`, `absence_spells`, `absent_days`, `bradford_score`, `risk_tier` (filter/sort descending by `bradford_score`; format `risk_tier` Red/Amber/Green).
- **Histogram / Bar Chart** (*Overtime Distribution*): Y-axis = `agg_overtime_workload[workload_flag]`, X-axis = Count of `employee_id`, plus Top 15 employees by `total_overtime_hours`.
- **Scatter Chart** (*Employee Workload Analysis*): X-axis = `total_net_hours`, Y-axis = `total_overtime_hours`, Details = `agg_overtime_workload[employee_id]`, Legend = `department`.
- **Clustered Column Chart** (*Overtime vs. Next-Month Absenteeism*): X-axis = `agg_overtime_burnout_lag[prev_month_ot_bucket]`, Y-axis = `agg_overtime_burnout_lag[avg_next_month_unplanned_pct]`. *(Add subtitle: "Association only — does not prove causation.")*

---

## Step 4: Save & Validate

1. Test slicers (`Department`, `Location`, `Shift`, `Month`) on all 4 pages and verify no visual shows errors or unexpected blanks.
2. Confirm unfiltered KPI cards match the validation table in Step 2.
3. Click **File -> Save as** and save to:
   `D:\Customer Churn & Retention Analysis\powerbi\Workforce_Attendance_Analytics.pbix`
4. Close and reopen `Workforce_Attendance_Analytics.pbix` to verify the saved file opens cleanly.
