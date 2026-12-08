-- ============================================================================
-- Employee Attendance & Workforce Analysis - Analytical SQL Queries (MySQL 8.0)
-- ============================================================================

USE workforce_analytics;

-- 1. Executive Workforce KPI Summary
SELECT
    COUNT(DISTINCT employee_id)                                         AS total_employees,
    COUNT(*)                                                            AS total_logs,
    ROUND(AVG(is_worked_day) * 100, 2)                                  AS attendance_rate_pct,
    ROUND(AVG(is_absent + is_on_leave) * 100, 2)                        AS total_absenteeism_pct,
    ROUND(AVG(is_absent) * 100, 2)                                      AS unplanned_absence_pct,
    ROUND(AVG(CASE WHEN net_working_hours > 0 THEN net_working_hours END), 2) AS avg_net_hours_per_day,
    ROUND(SUM(overtime_hours), 1)                                       AS total_overtime_hours,
    ROUND(SUM(is_wfh) / NULLIF(SUM(is_worked_day), 0) * 100, 2)         AS wfh_share_pct
FROM fact_attendance;


-- 2. Department Performance & Overtime Burden
SELECT
    department,
    COUNT(DISTINCT employee_id)                                         AS headcount,
    COUNT(*)                                                            AS scheduled_logs,
    SUM(is_worked_day)                                                  AS worked_days,
    SUM(is_absent)                                                      AS unplanned_absences,
    SUM(is_on_leave)                                                    AS leave_days,
    ROUND(AVG(is_worked_day) * 100, 2)                                  AS attendance_rate_pct,
    ROUND(AVG(is_absent + is_on_leave) * 100, 2)                        AS absenteeism_rate_pct,
    ROUND(SUM(is_late) / NULLIF(SUM(is_worked_day), 0) * 100, 2)        AS late_rate_pct,
    ROUND(SUM(overtime_hours), 1)                                       AS total_ot_hours,
    ROUND(SUM(overtime_hours) / COUNT(DISTINCT employee_id), 1)         AS ot_hours_per_emp
FROM fact_attendance
GROUP BY department
ORDER BY attendance_rate_pct DESC;


-- 3. Shift & Work-Location Performance Comparison
SELECT
    e.shift,
    e.location,
    COUNT(DISTINCT e.employee_id)                                       AS headcount,
    ROUND(AVG(fa.is_worked_day) * 100, 2)                               AS attendance_rate_pct,
    ROUND(AVG(fa.is_absent) * 100, 2)                                   AS unplanned_absence_pct,
    ROUND(SUM(fa.is_late) / NULLIF(SUM(fa.is_worked_day), 0) * 100, 2)  AS late_arrival_pct,
    ROUND(AVG(CASE WHEN fa.net_working_hours > 0 THEN fa.net_working_hours END), 2) AS avg_net_hours
FROM fact_attendance fa
JOIN dim_employees e ON fa.employee_id = e.employee_id
GROUP BY e.shift, e.location
ORDER BY e.shift, attendance_rate_pct DESC;


-- 4. Weekday Absenteeism Pattern (Detecting Monday / Friday Effect)
SELECT
    day_of_week_num,
    day_name,
    COUNT(*)                                                            AS scheduled_logs,
    SUM(is_absent)                                                      AS unplanned_absences,
    SUM(is_on_leave)                                                    AS leave_days,
    ROUND(AVG(is_absent + is_on_leave) * 100, 2)                        AS absenteeism_rate_pct,
    ROUND(AVG(is_late) * 100, 2)                                        AS late_rate_pct
FROM vw_attendance_enriched
WHERE is_weekend = 0
GROUP BY day_of_week_num, day_name
ORDER BY day_of_week_num;


-- 5. Monthly Seasonal Trend with Month-over-Month Absenteeism Delta
WITH monthly_stats AS (
    SELECT
        month_num,
        month_name,
        ROUND(AVG(is_worked_day) * 100, 2)                              AS attendance_rate_pct,
        ROUND(AVG(is_absent + is_on_leave) * 100, 2)                    AS absenteeism_rate_pct,
        ROUND(SUM(overtime_hours), 1)                                   AS total_ot_hours,
        ROUND(SUM(is_wfh) / NULLIF(SUM(is_worked_day), 0) * 100, 2)     AS wfh_share_pct
    FROM vw_attendance_enriched
    GROUP BY month_num, month_name
)
SELECT
    month_num,
    month_name,
    attendance_rate_pct,
    absenteeism_rate_pct,
    ROUND(absenteeism_rate_pct - LAG(absenteeism_rate_pct) OVER (ORDER BY month_num), 2) AS mom_absenteeism_delta_pp,
    total_ot_hours,
    wfh_share_pct
FROM monthly_stats
ORDER BY month_num;


-- 6. Bradford Factor (S^2 * D) Chronic Absenteeism Watchlist
-- S = separate unplanned absence spells, D = total unplanned absent days
WITH ordered_logs AS (
    SELECT
        employee_id,
        attendance_date,
        is_absent,
        LAG(is_absent, 1, 0) OVER (PARTITION BY employee_id ORDER BY attendance_date) AS prev_absent
    FROM fact_attendance
),
spells AS (
    SELECT
        employee_id,
        SUM(is_absent) AS absent_days,
        SUM(CASE WHEN is_absent = 1 AND prev_absent = 0 THEN 1 ELSE 0 END) AS absence_spells
    FROM ordered_logs
    GROUP BY employee_id
)
SELECT
    e.employee_id,
    e.full_name,
    e.department,
    e.shift,
    s.absence_spells,
    s.absent_days,
    (s.absence_spells * s.absence_spells * s.absent_days) AS bradford_score,
    CASE
        WHEN (s.absence_spells * s.absence_spells * s.absent_days) >= 900 THEN 'High Risk'
        WHEN (s.absence_spells * s.absence_spells * s.absent_days) >= 400 THEN 'Watchlist'
        ELSE 'Normal'
    END AS risk_tier
FROM spells s
JOIN dim_employees e ON s.employee_id = e.employee_id
ORDER BY bradford_score DESC
LIMIT 25;


-- 7. Burnout Analysis: Prior-Month Overtime vs Next-Month Unplanned Absence
WITH emp_monthly AS (
    SELECT
        employee_id,
        month_num,
        SUM(overtime_hours) AS ot_hours,
        AVG(is_absent) * 100 AS unplanned_absence_pct
    FROM vw_attendance_enriched
    GROUP BY employee_id, month_num
),
with_prev_ot AS (
    SELECT
        employee_id,
        month_num,
        unplanned_absence_pct,
        LAG(ot_hours) OVER (PARTITION BY employee_id ORDER BY month_num) AS prev_month_ot
    FROM emp_monthly
)
SELECT
    CASE
        WHEN prev_month_ot IS NULL THEN '0. First Month (N/A)'
        WHEN prev_month_ot = 0     THEN '1. No Prior OT (0 hrs)'
        WHEN prev_month_ot <= 10   THEN '2. Moderate OT (1-10 hrs)'
        WHEN prev_month_ot <= 18   THEN '3. Elevated OT (11-18 hrs)'
        ELSE                            '4. Heavy OT (>18 hrs)'
    END AS prior_month_ot_bucket,
    COUNT(*)                              AS employee_months,
    ROUND(AVG(unplanned_absence_pct), 2)  AS avg_next_month_unplanned_pct
FROM with_prev_ot
GROUP BY prior_month_ot_bucket
ORDER BY prior_month_ot_bucket;


-- 8. Leave Type Utilization & Approval Status by Department
SELECT
    department,
    leave_type,
    COUNT(*)                                                AS total_requests,
    SUM(CASE WHEN approval_status = 'Approved' THEN 1 ELSE 0 END) AS approved_cnt,
    SUM(CASE WHEN approval_status = 'Pending'  THEN 1 ELSE 0 END) AS pending_cnt,
    SUM(CASE WHEN approval_status = 'Rejected' THEN 1 ELSE 0 END) AS rejected_cnt,
    ROUND(AVG(CASE WHEN approval_status = 'Approved' THEN 1 ELSE 0 END) * 100, 1) AS approval_rate_pct
FROM fact_leaves
GROUP BY department, leave_type
ORDER BY department, total_requests DESC;


-- 9. Chronic Tardiness Leaderboard (Top 15 Late Arrivals)
SELECT
    e.employee_id,
    e.full_name,
    e.department,
    e.shift,
    SUM(fa.is_late)                                         AS late_days,
    ROUND(AVG(CASE WHEN fa.is_late = 1 THEN fa.late_minutes END), 1) AS avg_late_minutes,
    ROUND(SUM(fa.is_late) / NULLIF(SUM(fa.is_worked_day), 0) * 100, 2) AS late_pct
FROM fact_attendance fa
JOIN dim_employees e ON fa.employee_id = e.employee_id
GROUP BY e.employee_id, e.full_name, e.department, e.shift
HAVING late_days >= 20
ORDER BY late_days DESC, avg_late_minutes DESC
LIMIT 15;


-- 10. Performance Rating vs Attendance & Overtime
SELECT
    e.performance_rating,
    COUNT(DISTINCT e.employee_id)                           AS headcount,
    ROUND(AVG(fa.is_worked_day) * 100, 2)                   AS attendance_rate_pct,
    ROUND(AVG(fa.is_absent) * 100, 2)                       AS unplanned_absence_pct,
    ROUND(AVG(CASE WHEN fa.net_working_hours > 0 THEN fa.net_working_hours END), 2) AS avg_net_hours,
    ROUND(SUM(fa.overtime_hours) / COUNT(DISTINCT e.employee_id), 1) AS avg_ot_hours_per_emp
FROM fact_attendance fa
JOIN dim_employees e ON fa.employee_id = e.employee_id
GROUP BY e.performance_rating
ORDER BY e.performance_rating DESC;
