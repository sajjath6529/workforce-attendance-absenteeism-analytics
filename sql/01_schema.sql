-- ============================================================================
-- Employee Attendance & Workforce Analysis - MySQL 8.0 Schema
-- ============================================================================

CREATE DATABASE IF NOT EXISTS workforce_analytics;
USE workforce_analytics;

DROP VIEW IF EXISTS vw_attendance_enriched;
DROP TABLE IF EXISTS fact_leaves;
DROP TABLE IF EXISTS fact_attendance;
DROP TABLE IF EXISTS dim_employees;
DROP TABLE IF EXISTS dim_date;

-- 1. Date Dimension
CREATE TABLE dim_date (
    date_key         DATE PRIMARY KEY,
    year             SMALLINT NOT NULL,
    quarter          VARCHAR(2) NOT NULL,
    month_num        TINYINT NOT NULL,
    month_name       VARCHAR(3) NOT NULL,
    year_month_label CHAR(7) NOT NULL,
    day_of_week_num  TINYINT NOT NULL,
    day_name         VARCHAR(10) NOT NULL,
    is_weekend       BOOLEAN NOT NULL,
    is_holiday       BOOLEAN NOT NULL,
    holiday_name     VARCHAR(100),
    is_working_day   BOOLEAN NOT NULL
);

-- 2. Employee Dimension
CREATE TABLE dim_employees (
    employee_id        VARCHAR(12) PRIMARY KEY,
    full_name          VARCHAR(100) NOT NULL,
    department         VARCHAR(50) NOT NULL,
    role               VARCHAR(80) NOT NULL,
    shift              VARCHAR(20) NOT NULL,
    location           VARCHAR(50) NOT NULL,
    hire_date          DATE NOT NULL,
    employment_type    VARCHAR(20) NOT NULL,
    annual_salary_inr  INT NOT NULL,
    performance_rating TINYINT NOT NULL,
    manager_id         VARCHAR(12),
    tenure_years       DECIMAL(4,1) NOT NULL,
    tenure_band        VARCHAR(20) NOT NULL,
    INDEX idx_emp_dept (department),
    INDEX idx_emp_shift (shift),
    INDEX idx_emp_loc (location)
);

-- 3. Daily Attendance Fact Table
CREATE TABLE fact_attendance (
    attendance_id     VARCHAR(30) PRIMARY KEY,
    employee_id       VARCHAR(12) NOT NULL,
    department        VARCHAR(50) NOT NULL,
    attendance_date   DATE NOT NULL,
    shift             VARCHAR(20) NOT NULL,
    status            VARCHAR(20) NOT NULL,
    check_in          DATETIME NULL,
    check_out         DATETIME NULL,
    overtime_hours    DECIMAL(5,2) NOT NULL DEFAULT 0.00,
    work_mode         VARCHAR(15) NOT NULL,
    gross_hours       DECIMAL(5,2) NOT NULL DEFAULT 0.00,
    net_working_hours DECIMAL(5,2) NOT NULL DEFAULT 0.00,
    late_minutes      INT NOT NULL DEFAULT 0,
    is_worked_day     TINYINT(1) NOT NULL,
    is_absent         TINYINT(1) NOT NULL,
    is_on_leave       TINYINT(1) NOT NULL,
    is_late           TINYINT(1) NOT NULL,
    is_wfh            TINYINT(1) NOT NULL,
    CONSTRAINT fk_att_emp  FOREIGN KEY (employee_id) REFERENCES dim_employees(employee_id),
    CONSTRAINT fk_att_date FOREIGN KEY (attendance_date) REFERENCES dim_date(date_key),
    INDEX idx_att_date (attendance_date),
    INDEX idx_att_emp_date (employee_id, attendance_date),
    INDEX idx_att_dept_status (department, status)
);

-- 4. Leave Requests Fact Table
CREATE TABLE fact_leaves (
    leave_id        VARCHAR(15) PRIMARY KEY,
    employee_id     VARCHAR(12) NOT NULL,
    department      VARCHAR(50) NOT NULL,
    leave_date      DATE NOT NULL,
    leave_type      VARCHAR(30) NOT NULL,
    duration_days   DECIMAL(3,1) NOT NULL,
    approval_status VARCHAR(20) NOT NULL,
    reason_category VARCHAR(40) NOT NULL,
    CONSTRAINT fk_leave_emp  FOREIGN KEY (employee_id) REFERENCES dim_employees(employee_id),
    CONSTRAINT fk_leave_date FOREIGN KEY (leave_date) REFERENCES dim_date(date_key),
    INDEX idx_leave_dept (department),
    INDEX idx_leave_type (leave_type, approval_status)
);

-- 5. Convenience Analytical View
CREATE VIEW vw_attendance_enriched AS
SELECT
    fa.attendance_id,
    fa.employee_id,
    e.full_name,
    e.department,
    e.role,
    e.shift,
    e.location,
    e.tenure_band,
    e.performance_rating,
    fa.attendance_date,
    d.quarter,
    d.month_num,
    d.month_name,
    d.year_month_label,
    d.day_of_week_num,
    d.day_name,
    d.is_weekend,
    fa.status,
    fa.work_mode,
    fa.net_working_hours,
    fa.overtime_hours,
    fa.late_minutes,
    fa.is_worked_day,
    fa.is_absent,
    fa.is_on_leave,
    fa.is_late,
    fa.is_wfh
FROM fact_attendance fa
JOIN dim_employees e ON fa.employee_id = e.employee_id
JOIN dim_date d      ON fa.attendance_date = d.date_key;
