-- ============================================================================
-- MySQL 8.0 Row-Count & Metric Validation Script
-- Compares imported table counts and key KPIs against cleaned CSVs
-- ============================================================================

USE workforce_analytics;

-- 1. Imported Row Count Verification
SELECT 'dim_date'        AS table_name, COUNT(*) AS mysql_rows, 365   AS expected_csv_rows FROM dim_date
UNION ALL
SELECT 'dim_employees'   AS table_name, COUNT(*) AS mysql_rows, 250   AS expected_csv_rows FROM dim_employees
UNION ALL
SELECT 'fact_attendance' AS table_name, COUNT(*) AS mysql_rows, 62880 AS expected_csv_rows FROM fact_attendance
UNION ALL
SELECT 'fact_leaves'     AS table_name, COUNT(*) AS mysql_rows, 2309  AS expected_csv_rows FROM fact_leaves;

-- 2. Department-Wise Attendance & Overtime Validation
SELECT
    department,
    COUNT(DISTINCT employee_id) AS headcount,
    ROUND(AVG(is_worked_day) * 100, 2) AS attendance_rate_pct,
    ROUND(AVG(is_absent + is_on_leave) * 100, 2) AS absenteeism_rate_pct,
    ROUND(AVG(is_absent) * 100, 2) AS unplanned_absence_pct,
    ROUND(SUM(overtime_hours), 1) AS total_overtime_hours
FROM fact_attendance
GROUP BY department
ORDER BY attendance_rate_pct DESC;

-- 3. Monthly Attendance & Absenteeism Validation
SELECT
    month_num,
    month_name,
    ROUND(AVG(is_worked_day) * 100, 2) AS attendance_rate_pct,
    ROUND(AVG(is_absent + is_on_leave) * 100, 2) AS absenteeism_rate_pct,
    ROUND(SUM(overtime_hours), 1) AS total_overtime_hours
FROM vw_attendance_enriched
GROUP BY month_num, month_name
ORDER BY month_num;

-- 4. Leave Analysis Validation
SELECT
    leave_type,
    COUNT(*) AS total_requests,
    SUM(CASE WHEN approval_status = 'Approved' THEN 1 ELSE 0 END) AS approved_cnt,
    SUM(CASE WHEN approval_status = 'Pending'  THEN 1 ELSE 0 END) AS pending_cnt,
    SUM(CASE WHEN approval_status = 'Rejected' THEN 1 ELSE 0 END) AS rejected_cnt
FROM fact_leaves
GROUP BY leave_type
ORDER BY total_requests DESC;

-- 5. Shift-Wise Attendance Validation
SELECT
    e.shift,
    COUNT(DISTINCT e.employee_id) AS headcount,
    ROUND(AVG(fa.is_worked_day) * 100, 2) AS attendance_rate_pct,
    ROUND(AVG(fa.is_absent) * 100, 2) AS unplanned_absence_pct,
    ROUND(SUM(fa.overtime_hours), 1) AS total_overtime_hours
FROM fact_attendance fa
JOIN dim_employees e ON fa.employee_id = e.employee_id
GROUP BY e.shift
ORDER BY attendance_rate_pct DESC;

-- 6. Bradford Factor Risk Category Distribution Validation
SELECT
    risk_tier,
    COUNT(*) AS employee_count
FROM vw_employee_risk_summary
GROUP BY risk_tier
ORDER BY employee_count DESC;
