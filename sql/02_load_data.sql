-- ============================================================================
-- Load Cleaned CSVs into MySQL 8.0 (Windows CRLF Line Endings)
-- Run from the project root directory (d:\Customer Churn & Retention Analysis):
--   SET GLOBAL local_infile = 1;
--   mysql --local-infile=1 -u root -p workforce_analytics < sql/02_load_data.sql
-- ============================================================================

USE workforce_analytics;

-- 1. Load dim_date
LOAD DATA LOCAL INFILE 'data/cleaned/dim_date.csv'
INTO TABLE dim_date
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\r\n'
IGNORE 1 ROWS
(date_key, year, quarter, month_num, month_name, year_month_label, day_of_week_num, day_name, @v_weekend, @v_holiday, holiday_name, @v_working)
SET
    is_weekend     = IF(@v_weekend = 'True', 1, 0),
    is_holiday     = IF(@v_holiday = 'True', 1, 0),
    is_working_day = IF(@v_working = 'True', 1, 0);

-- 2. Load dim_employees
LOAD DATA LOCAL INFILE 'data/cleaned/dim_employees.csv'
INTO TABLE dim_employees
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\r\n'
IGNORE 1 ROWS
(employee_id, full_name, department, role, shift, location, hire_date, employment_type, annual_salary_inr, performance_rating, manager_id, tenure_years, tenure_band);

-- 3. Load fact_attendance
LOAD DATA LOCAL INFILE 'data/cleaned/fact_attendance.csv'
INTO TABLE fact_attendance
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\r\n'
IGNORE 1 ROWS
(attendance_id, employee_id, department, attendance_date, shift, status, @v_in, @v_out, overtime_hours, work_mode, gross_hours, net_working_hours, late_minutes, is_worked_day, is_absent, is_on_leave, is_late, is_wfh)
SET
    check_in  = NULLIF(@v_in, ''),
    check_out = NULLIF(@v_out, '');

-- 4. Load fact_leaves
LOAD DATA LOCAL INFILE 'data/cleaned/fact_leaves.csv'
INTO TABLE fact_leaves
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\r\n'
IGNORE 1 ROWS
(leave_id, employee_id, department, leave_date, leave_type, duration_days, approval_status, reason_category);
