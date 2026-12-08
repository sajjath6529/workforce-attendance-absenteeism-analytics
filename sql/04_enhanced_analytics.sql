-- ============================================================================
-- Enhanced MySQL 8.0 Workforce Analytics Queries & Views
-- Compatible with existing schema in sql/01_schema.sql (workforce_analytics)
-- Uses CTEs, Window Functions, CASE Statements, Subqueries, and Views
-- ============================================================================

USE workforce_analytics;

-- View 1: Employee Bradford Risk Summary (Rule-Based Risk Indicator)
CREATE OR REPLACE VIEW vw_employee_risk_summary AS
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
        SUM(is_absent) AS unplanned_absent_days,
        SUM(CASE WHEN is_absent = 1 AND prev_absent = 0 THEN 1 ELSE 0 END) AS absence_spells
    FROM ordered_logs
    GROUP BY employee_id
)
SELECT
    e.employee_id,
    e.full_name,
    e.department,
    e.shift,
    e.location,
    s.absence_spells,
    s.unplanned_absent_days,
    (s.absence_spells * s.absence_spells * s.unplanned_absent_days) AS bradford_score,
    CASE
        WHEN (s.absence_spells * s.absence_spells * s.unplanned_absent_days) >= 900 THEN 'High Risk'
        WHEN (s.absence_spells * s.absence_spells * s.unplanned_absent_days) >= 400 THEN 'Watchlist'
        ELSE 'Normal'
    END AS risk_tier
FROM spells s
JOIN dim_employees e ON s.employee_id = e.employee_id;


-- ============================================================================
-- 1. Employee Absenteeism Risk Ranking & Monthly Progression
-- ============================================================================
SELECT
    employee_id,
    full_name,
    department,
    shift,
    absence_spells,
    unplanned_absent_days,
    bradford_score,
    risk_tier,
    DENSE_RANK() OVER (ORDER BY bradford_score DESC, unplanned_absent_days DESC) AS org_risk_rank,
    DENSE_RANK() OVER (PARTITION BY department ORDER BY bradford_score DESC)   AS dept_risk_rank
FROM vw_employee_risk_summary
ORDER BY org_risk_rank
LIMIT 30;

-- Monthly cumulative Bradford progression by employee (detecting risk escalations)
WITH daily_spells AS (
    SELECT
        fa.employee_id,
        d.month_num,
        d.month_name,
        fa.attendance_date,
        fa.is_absent,
        CASE
            WHEN fa.is_absent = 1
             AND LAG(fa.is_absent, 1, 0) OVER (PARTITION BY fa.employee_id ORDER BY fa.attendance_date) = 0
            THEN 1 ELSE 0
        END AS new_spell
    FROM fact_attendance fa
    JOIN dim_date d ON fa.attendance_date = d.date_key
),
monthly_agg AS (
    SELECT
        employee_id,
        month_num,
        month_name,
        SUM(is_absent) AS month_absent_days,
        SUM(new_spell) AS month_new_spells
    FROM daily_spells
    GROUP BY employee_id, month_num, month_name
),
monthly_roll AS (
    SELECT
        employee_id,
        month_num,
        month_name,
        SUM(month_absent_days) OVER (PARTITION BY employee_id ORDER BY month_num) AS cum_absent_days,
        SUM(month_new_spells)  OVER (PARTITION BY employee_id ORDER BY month_num) AS cum_spells
    FROM monthly_agg
)
SELECT
    month_num,
    month_name,
    COUNT(CASE WHEN (cum_spells * cum_spells * cum_absent_days) >= 900 THEN 1 END) AS high_risk_employees,
    COUNT(CASE WHEN (cum_spells * cum_spells * cum_absent_days) BETWEEN 400 AND 899 THEN 1 END) AS watchlist_employees,
    COUNT(CASE WHEN (cum_spells * cum_spells * cum_absent_days) < 400 THEN 1 END) AS normal_employees
FROM monthly_roll
GROUP BY month_num, month_name
ORDER BY month_num;


-- ============================================================================
-- 2. Department Benchmarking (8 Metrics + Transparent Composite Score)
-- ============================================================================
WITH dept_base AS (
    SELECT
        fa.department,
        COUNT(DISTINCT fa.employee_id)                                     AS headcount,
        ROUND(AVG(fa.is_worked_day) * 100, 2)                              AS attendance_rate_pct,
        ROUND(AVG(fa.is_absent + fa.is_on_leave) * 100, 2)                 AS absenteeism_rate_pct,
        ROUND(AVG(fa.is_absent) * 100, 2)                                  AS unplanned_absent_pct,
        ROUND(AVG(CASE WHEN fa.net_working_hours > 0 THEN fa.net_working_hours END), 2) AS avg_net_hours,
        ROUND(SUM(fa.overtime_hours), 1)                                   AS total_overtime_hours,
        ROUND(SUM(fa.overtime_hours) / COUNT(DISTINCT fa.employee_id), 1)  AS ot_hours_per_emp,
        ROUND(SUM(fa.is_late) / NULLIF(SUM(fa.is_worked_day), 0) * 100, 2) AS late_arrival_pct
    FROM fact_attendance fa
    GROUP BY fa.department
),
dept_leaves AS (
    SELECT
        department,
        ROUND(SUM(CASE WHEN approval_status = 'Approved' THEN duration_days ELSE 0 END)
              / COUNT(DISTINCT employee_id), 1)                            AS approved_leave_days_per_emp
    FROM fact_leaves
    GROUP BY department
),
dept_risk AS (
    SELECT
        department,
        COUNT(CASE WHEN risk_tier IN ('High Risk', 'Watchlist') THEN 1 END) AS at_risk_count,
        ROUND(AVG(CASE WHEN risk_tier IN ('High Risk', 'Watchlist') THEN 1.0 ELSE 0.0 END) * 100, 1) AS at_risk_pct
    FROM vw_employee_risk_summary
    GROUP BY department
),
combined AS (
    SELECT
        b.*,
        l.approved_leave_days_per_emp,
        r.at_risk_count,
        r.at_risk_pct
    FROM dept_base b
    JOIN dept_leaves l ON b.department = l.department
    JOIN dept_risk   r ON b.department = r.department
),
scored AS (
    SELECT
        *,
        ROUND(
            0.35 * ((attendance_rate_pct - MIN(attendance_rate_pct) OVER()) / NULLIF(MAX(attendance_rate_pct) OVER() - MIN(attendance_rate_pct) OVER(), 0) * 100)
          + 0.20 * ((MAX(unplanned_absent_pct) OVER() - unplanned_absent_pct) / NULLIF(MAX(unplanned_absent_pct) OVER() - MIN(unplanned_absent_pct) OVER(), 0) * 100)
          + 0.15 * ((MAX(late_arrival_pct) OVER() - late_arrival_pct) / NULLIF(MAX(late_arrival_pct) OVER() - MIN(late_arrival_pct) OVER(), 0) * 100)
          + 0.15 * ((MAX(at_risk_pct) OVER() - at_risk_pct) / NULLIF(MAX(at_risk_pct) OVER() - MIN(at_risk_pct) OVER(), 0) * 100)
          + 0.15 * ((MAX(ot_hours_per_emp) OVER() - ot_hours_per_emp) / NULLIF(MAX(ot_hours_per_emp) OVER() - MIN(ot_hours_per_emp) OVER(), 0) * 100)
        , 1) AS composite_score
    FROM combined
)
SELECT
    DENSE_RANK() OVER (ORDER BY composite_score DESC) AS dept_rank,
    department,
    headcount,
    attendance_rate_pct,
    absenteeism_rate_pct,
    unplanned_absent_pct,
    avg_net_hours,
    total_overtime_hours,
    ot_hours_per_emp,
    late_arrival_pct,
    approved_leave_days_per_emp,
    at_risk_count,
    composite_score
FROM scored
ORDER BY dept_rank;


-- ============================================================================
-- 3. Monthly & Daily Attendance Heatmap Data (Department x Month & Calendar)
-- ============================================================================
SELECT
    department,
    month_num,
    month_name,
    COUNT(*)                                           AS scheduled_logs,
    ROUND(AVG(is_worked_day) * 100, 2)                 AS attendance_rate_pct,
    ROUND(AVG(is_absent + is_on_leave) * 100, 2)       AS absenteeism_rate_pct,
    ROUND(AVG(is_absent) * 100, 2)                     AS unplanned_pct
FROM vw_attendance_enriched
GROUP BY department, month_num, month_name
ORDER BY department, month_num;

-- Daily organization calendar heatmap feed
SELECT
    d.date_key,
    d.month_num,
    d.month_name,
    d.day_name,
    d.is_weekend,
    d.is_holiday,
    SUM(COALESCE(fa.is_worked_day, 0))                 AS present_cnt,
    SUM(COALESCE(fa.is_on_leave, 0))                   AS leave_cnt,
    SUM(COALESCE(fa.is_absent, 0))                     AS absent_cnt,
    ROUND(AVG(fa.is_absent + fa.is_on_leave) * 100, 2) AS daily_absenteeism_pct
FROM dim_date d
LEFT JOIN fact_attendance fa ON d.date_key = fa.attendance_date
GROUP BY d.date_key, d.month_num, d.month_name, d.day_name, d.is_weekend, d.is_holiday
ORDER BY d.date_key;


-- ============================================================================
-- 4. Employee Overtime Leaderboard & Outlier Flagging (Z-Score)
-- ============================================================================
WITH emp_ot AS (
    SELECT
        e.employee_id,
        e.full_name,
        e.department,
        e.shift,
        ROUND(SUM(fa.overtime_hours), 1)     AS total_ot_hours,
        ROUND(SUM(fa.net_working_hours), 1)  AS total_net_hours,
        SUM(fa.is_absent)                    AS unplanned_absences
    FROM fact_attendance fa
    JOIN dim_employees e ON fa.employee_id = e.employee_id
    GROUP BY e.employee_id, e.full_name, e.department, e.shift
),
with_stats AS (
    SELECT
        *,
        ROUND((total_ot_hours - AVG(total_ot_hours) OVER()) / NULLIF(STDDEV_POP(total_ot_hours) OVER(), 0), 2) AS ot_z_score
    FROM emp_ot
)
SELECT
    DENSE_RANK() OVER (ORDER BY total_ot_hours DESC) AS ot_rank,
    employee_id,
    full_name,
    department,
    shift,
    total_ot_hours,
    ROUND(total_ot_hours / NULLIF(total_net_hours, 0) * 100, 2) AS ot_share_pct,
    ot_z_score,
    CASE WHEN ot_z_score >= 1.5 THEN 'High OT Outlier' ELSE 'Normal' END AS outlier_flag,
    unplanned_absences
FROM with_stats
ORDER BY ot_rank
LIMIT 25;


-- ============================================================================
-- 5. High Overtime & Subsequent Unplanned Absenteeism Comparison
-- (Association only — correlation does not prove causation)
-- ============================================================================
WITH emp_monthly AS (
    SELECT
        employee_id,
        month_num,
        SUM(overtime_hours)  AS month_ot_hours,
        AVG(is_absent) * 100 AS unplanned_absence_pct,
        SUM(is_absent)       AS unplanned_absent_days
    FROM vw_attendance_enriched
    GROUP BY employee_id, month_num
),
lagged AS (
    SELECT
        employee_id,
        month_num,
        unplanned_absence_pct,
        unplanned_absent_days,
        LAG(month_ot_hours) OVER (PARTITION BY employee_id ORDER BY month_num) AS prev_month_ot
    FROM emp_monthly
)
SELECT
    CASE
        WHEN prev_month_ot = 0    THEN '1. 0 hrs (No OT)'
        WHEN prev_month_ot <= 10  THEN '2. 1-10 hrs (Moderate)'
        WHEN prev_month_ot <= 18  THEN '3. 11-18 hrs (Elevated)'
        ELSE                           '4. >18 hrs (Heavy OT)'
    END AS prior_month_ot_bucket,
    COUNT(*)                               AS employee_months,
    ROUND(AVG(prev_month_ot), 2)           AS avg_prior_ot_hours,
    ROUND(AVG(unplanned_absence_pct), 2)   AS avg_next_month_unplanned_pct,
    ROUND(AVG(unplanned_absent_days), 3)   AS avg_next_month_absent_days
FROM lagged
WHERE prev_month_ot IS NOT NULL
GROUP BY prior_month_ot_bucket
ORDER BY prior_month_ot_bucket;


-- ============================================================================
-- 6. Department-Wise Leave Utilization & Approval SLA Health
-- ============================================================================
WITH dept_headcount AS (
    SELECT
        department,
        COUNT(DISTINCT employee_id) AS dept_headcount
    FROM dim_employees
    GROUP BY department
),
dept_leaves AS (
    SELECT
        department,
        COUNT(leave_id)                                                       AS total_requests,
        SUM(CASE WHEN approval_status = 'Approved' THEN 1 ELSE 0 END)         AS approved_cnt,
        SUM(CASE WHEN approval_status = 'Pending'  THEN 1 ELSE 0 END)         AS pending_cnt,
        SUM(CASE WHEN approval_status = 'Rejected' THEN 1 ELSE 0 END)         AS rejected_cnt,
        SUM(CASE WHEN leave_type = 'Sick Leave'   AND approval_status = 'Approved' THEN 1 ELSE 0 END) AS sick_days,
        SUM(CASE WHEN leave_type = 'Casual Leave' AND approval_status = 'Approved' THEN 1 ELSE 0 END) AS casual_days,
        SUM(CASE WHEN leave_type = 'Earned Leave' AND approval_status = 'Approved' THEN 1 ELSE 0 END) AS earned_days,
        SUM(CASE WHEN approval_status = 'Approved' THEN duration_days ELSE 0 END) AS total_approved_days
    FROM fact_leaves
    GROUP BY department
)
SELECT
    l.department,
    h.dept_headcount,
    l.total_requests,
    l.approved_cnt,
    l.pending_cnt,
    l.rejected_cnt,
    l.sick_days,
    l.casual_days,
    l.earned_days,
    ROUND(l.total_approved_days / NULLIF(h.dept_headcount, 0), 1) AS approved_days_per_emp
FROM dept_leaves l
JOIN dept_headcount h ON l.department = h.department
ORDER BY approved_days_per_emp DESC;


-- ============================================================================
-- 7. Employee Attendance Consistency (Hours Stability & Low Absence Variance)
-- ============================================================================
SELECT
    e.employee_id,
    e.full_name,
    e.department,
    e.shift,
    COUNT(*)                                                              AS scheduled_days,
    SUM(fa.is_worked_day)                                                 AS worked_days,
    ROUND(AVG(fa.is_worked_day) * 100, 2)                                 AS attendance_pct,
    ROUND(AVG(CASE WHEN fa.net_working_hours > 0 THEN fa.net_working_hours END), 2)        AS avg_net_hours,
    ROUND(STDDEV_POP(CASE WHEN fa.net_working_hours > 0 THEN fa.net_working_hours END), 2) AS stddev_net_hours,
    SUM(fa.is_late)                                                       AS late_days
FROM fact_attendance fa
JOIN dim_employees e ON fa.employee_id = e.employee_id
GROUP BY e.employee_id, e.full_name, e.department, e.shift
HAVING attendance_pct >= 98.0 AND late_days <= 5
ORDER BY attendance_pct DESC, stddev_net_hours ASC
LIMIT 20;


-- ============================================================================
-- 8. Monthly Absenteeism Trend with 3-Month Rolling Average
-- ============================================================================
WITH m_trend AS (
    SELECT
        month_num,
        month_name,
        ROUND(AVG(is_worked_day) * 100, 2)           AS attendance_rate_pct,
        ROUND(AVG(is_absent + is_on_leave) * 100, 2) AS absenteeism_rate_pct,
        ROUND(AVG(is_absent) * 100, 2)               AS unplanned_absence_pct,
        ROUND(SUM(overtime_hours), 1)                AS total_overtime_hours
    FROM vw_attendance_enriched
    GROUP BY month_num, month_name
)
SELECT
    month_num,
    month_name,
    attendance_rate_pct,
    absenteeism_rate_pct,
    unplanned_absence_pct,
    ROUND(AVG(absenteeism_rate_pct) OVER (ORDER BY month_num ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2) AS rolling_3m_absenteeism_pct,
    total_overtime_hours
FROM m_trend
ORDER BY month_num;


-- ============================================================================
-- 9. Shift-Wise Performance & Overtime Comparison
-- ============================================================================
SELECT
    e.shift,
    COUNT(DISTINCT e.employee_id)                                      AS headcount,
    ROUND(AVG(fa.is_worked_day) * 100, 2)                              AS attendance_rate_pct,
    ROUND(AVG(fa.is_absent + fa.is_on_leave) * 100, 2)                 AS absenteeism_rate_pct,
    ROUND(AVG(fa.is_absent) * 100, 2)                                  AS unplanned_absence_pct,
    ROUND(SUM(fa.is_late) / NULLIF(SUM(fa.is_worked_day), 0) * 100, 2) AS late_arrival_pct,
    ROUND(AVG(CASE WHEN fa.net_working_hours > 0 THEN fa.net_working_hours END), 2) AS avg_net_hours,
    ROUND(SUM(fa.overtime_hours), 1)                                   AS total_overtime_hours,
    ROUND(SUM(fa.overtime_hours) / COUNT(DISTINCT e.employee_id), 1)   AS ot_hours_per_emp
FROM fact_attendance fa
JOIN dim_employees e ON fa.employee_id = e.employee_id
GROUP BY e.shift
ORDER BY attendance_rate_pct DESC;


-- ============================================================================
-- 10. Rule-Based HR Recommendations Directly from Live SQL Aggregations
-- ============================================================================
WITH org_avg AS (
    SELECT
        AVG(is_worked_day) * 100                                       AS org_att_pct,
        AVG(is_absent) * 100                                           AS org_unpl_pct,
        SUM(is_late) / NULLIF(SUM(is_worked_day), 0) * 100             AS org_late_pct,
        SUM(overtime_hours) / COUNT(DISTINCT employee_id)              AS org_ot_per_emp
    FROM fact_attendance
),
dept_metrics AS (
    SELECT
        fa.department,
        AVG(fa.is_worked_day) * 100                                    AS att_pct,
        AVG(fa.is_absent) * 100                                        AS unpl_pct,
        SUM(fa.is_late) / NULLIF(SUM(fa.is_worked_day), 0) * 100       AS late_pct,
        SUM(fa.overtime_hours) / COUNT(DISTINCT fa.employee_id)        AS ot_per_emp
    FROM fact_attendance fa
    GROUP BY fa.department
)
SELECT
    d.department,
    ROUND(d.att_pct, 2)    AS attendance_pct,
    ROUND(d.unpl_pct, 2)   AS unplanned_pct,
    ROUND(d.late_pct, 2)   AS late_pct,
    ROUND(d.ot_per_emp, 1) AS ot_hrs_per_emp,
    CASE
        WHEN d.unpl_pct > o.org_unpl_pct * 1.25 AND d.ot_per_emp > o.org_ot_per_emp * 1.15
            THEN 'HIGH PRIORITY: Review absence patterns AND redistribute overtime workload'
        WHEN d.unpl_pct > o.org_unpl_pct * 1.25
            THEN 'HIGH PRIORITY: Conduct absence-pattern & return-to-work reviews'
        WHEN d.ot_per_emp > o.org_ot_per_emp * 1.15
            THEN 'MEDIUM/HIGH: Audit capacity & balance overtime distribution'
        WHEN d.late_pct > o.org_late_pct * 1.15
            THEN 'MEDIUM: Review shift start schedules & flex grace windows'
        ELSE 'HEALTHY: Maintain current workforce practices'
    END AS sql_hr_recommendation
FROM dept_metrics d
CROSS JOIN org_avg o
ORDER BY d.unpl_pct DESC;
