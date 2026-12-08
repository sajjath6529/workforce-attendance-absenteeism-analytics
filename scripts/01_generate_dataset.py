"""
Generate realistic synthetic datasets for Employee Attendance & Workforce Analysis.

Outputs (in data/raw/):
    - employees.csv
    - attendance_logs_raw.csv (includes realistic data quality issues for cleaning)
    - leave_requests.csv
    - holidays_2025.csv
"""

from __future__ import annotations

import os
from datetime import date, datetime, timedelta
import numpy as np
import pandas as pd


SEED = 42
START_DATE = date(2025, 1, 1)
END_DATE = date(2025, 12, 31)
NUM_EMPLOYEES = 250

RAW_DIR = os.path.join("data", "raw")

DEPARTMENTS = {
    "Engineering": {
        "weight": 0.28,
        "roles": ["Software Engineer", "Senior Engineer", "QA Engineer", "DevOps Engineer", "Tech Lead"],
        "shifts": [("Morning", 0.55), ("General", 0.45)],
        "base_absent": 0.032,
        "base_late": 0.08,
        "wfh_rate": 0.22,
        "ot_prob": 0.16,
    },
    "Sales": {
        "weight": 0.20,
        "roles": ["Sales Executive", "Account Manager", "Business Development Rep", "Regional Sales Lead"],
        "shifts": [("Morning", 0.40), ("General", 0.60)],
        "base_absent": 0.055,
        "base_late": 0.13,
        "wfh_rate": 0.18,
        "ot_prob": 0.12,
    },
    "Customer Support": {
        "weight": 0.22,
        "roles": ["Support Specialist", "Senior Support Rep", "Escalation Specialist", "Team Lead"],
        "shifts": [("Morning", 0.35), ("General", 0.35), ("Night", 0.30)],
        "base_absent": 0.072,
        "base_late": 0.15,
        "wfh_rate": 0.10,
        "ot_prob": 0.14,
    },
    "Operations": {
        "weight": 0.14,
        "roles": ["Operations Analyst", "Supply Coordinator", "Logistics Lead", "Process Associate"],
        "shifts": [("Morning", 0.55), ("General", 0.25), ("Night", 0.20)],
        "base_absent": 0.048,
        "base_late": 0.09,
        "wfh_rate": 0.05,
        "ot_prob": 0.19,
    },
    "HR": {
        "weight": 0.08,
        "roles": ["HR Generalist", "Talent Acquisition Specialist", "HRBP", "Payroll Coordinator"],
        "shifts": [("Morning", 0.60), ("General", 0.40)],
        "base_absent": 0.028,
        "base_late": 0.05,
        "wfh_rate": 0.15,
        "ot_prob": 0.06,
    },
    "Finance": {
        "weight": 0.08,
        "roles": ["Financial Analyst", "Accountant", "Senior Accountant", "Finance Controller"],
        "shifts": [("Morning", 0.70), ("General", 0.30)],
        "base_absent": 0.030,
        "base_late": 0.06,
        "wfh_rate": 0.12,
        "ot_prob": 0.11,
    },
}

SHIFT_START_HOURS = {
    "Morning": 9,
    "General": 10,
    "Night": 21,
}

LOCATIONS = ["Bengaluru", "Mumbai", "Hyderabad"]
LOCATION_WEIGHTS = [0.48, 0.28, 0.24]

FIRST_NAMES = [
    "Aarav", "Vivaan", "Aditya", "Vihaan", "Arjun", "Sai", "Reyansh", "Krishna",
    "Ishaan", "Shaurya", "Ananya", "Diya", "Saanvi", "Aadhya", "Kiara", "Myra",
    "Pari", "Riya", "Sneha", "Kavya", "Rohan", "Karthik", "Nikhil", "Siddharth",
    "Priya", "Neha", "Pooja", "Meera", "Rahul", "Vikram", "Deepak", "Manish",
]
LAST_NAMES = [
    "Sharma", "Verma", "Patel", "Reddy", "Nair", "Iyer", "Gupta", "Mehta",
    "Kulkarni", "Joshi", "Singh", "Rao", "Das", "Bose", "Chatterjee", "Kapoor",
    "Malhotra", "Agarwal", "Bhat", "Menon", "Desai", "Pandey", "Mishra", "Saxena",
]

HOLIDAYS_2025 = [
    ("2025-01-01", "New Year's Day", "National"),
    ("2025-01-26", "Republic Day", "National"),
    ("2025-03-14", "Holi", "Festival"),
    ("2025-03-31", "Eid-ul-Fitr", "Festival"),
    ("2025-04-18", "Good Friday", "Festival"),
    ("2025-05-01", "Labour Day", "Regional"),
    ("2025-08-15", "Independence Day", "National"),
    ("2025-08-27", "Ganesh Chaturthi", "Regional"),
    ("2025-10-02", "Gandhi Jayanti / Dussehra", "National"),
    ("2025-10-20", "Diwali", "Festival"),
    ("2025-10-21", "Diwali Holiday", "Festival"),
    ("2025-12-25", "Christmas Day", "National"),
]


def generate_employees(rng: np.random.Generator) -> pd.DataFrame:
    dept_names = list(DEPARTMENTS.keys())
    dept_probs = [DEPARTMENTS[d]["weight"] for d in dept_names]

    rows = []
    used_names = set()
    for idx in range(1, NUM_EMPLOYEES + 1):
        emp_id = f"EMP{idx:04d}"
        dept = rng.choice(dept_names, p=dept_probs)
        cfg = DEPARTMENTS[dept]

        while True:
            name = f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"
            if name not in used_names or len(used_names) > 500:
                used_names.add(name)
                break

        role = rng.choice(cfg["roles"])
        shift_names, shift_probs = zip(*cfg["shifts"])
        shift = rng.choice(shift_names, p=shift_probs)
        location = rng.choice(LOCATIONS, p=LOCATION_WEIGHTS)

        tenure_days = int(rng.integers(90, 2400))
        hire_date = START_DATE - timedelta(days=tenure_days)
        employment_type = rng.choice(["Full-Time", "Contract"], p=[0.90, 0.10])
        base_salary = int(
            rng.normal(loc=950000 if dept == "Engineering" else 680000, scale=180000)
        )
        base_salary = max(350000, round(base_salary, -3))

        # Individual propensity multipliers (creates realistic chronic vs reliable employees)
        perf_rating = rng.choice([2, 3, 4, 5], p=[0.08, 0.42, 0.35, 0.15])
        reliability_factor = float(np.clip(rng.normal(1.0, 0.35), 0.3, 2.2))

        rows.append(
            {
                "employee_id": emp_id,
                "full_name": name,
                "department": dept,
                "role": role,
                "shift": shift,
                "location": location,
                "hire_date": hire_date.isoformat(),
                "employment_type": employment_type,
                "annual_salary_inr": base_salary,
                "performance_rating": int(perf_rating),
                "_reliability_factor": round(reliability_factor, 3),
            }
        )

    df = pd.DataFrame(rows)
    # Assign manager IDs per department (first Tech Lead / Lead or first employee in dept)
    dept_managers = {}
    for dept in dept_names:
        dept_emps = df[df["department"] == dept]["employee_id"].tolist()
        dept_managers[dept] = dept_emps[0]
    df["manager_id"] = df["department"].map(dept_managers)
    df.loc[df["employee_id"] == df["manager_id"], "manager_id"] = "EMP0001"
    return df


def generate_attendance_and_leaves(
    employees: pd.DataFrame, holidays: pd.DataFrame, rng: np.random.Generator
) -> tuple[pd.DataFrame, pd.DataFrame]:
    holiday_set = set(pd.to_datetime(holidays["holiday_date"]).dt.date)
    all_dates = pd.date_range(START_DATE, END_DATE, freq="D").date

    attendance_rows = []
    leave_rows = []
    leave_counter = 1

    for _, emp in employees.iterrows():
        emp_id = emp["employee_id"]
        dept = emp["department"]
        shift = emp["shift"]
        cfg = DEPARTMENTS[dept]
        rel = emp["_reliability_factor"]
        shift_hr = SHIFT_START_HOURS[shift]

        prev_month_ot = 0.0
        cur_month = 1
        month_ot_accum = 0.0

        for d in all_dates:
            if d.month != cur_month:
                prev_month_ot = month_ot_accum
                month_ot_accum = 0.0
                cur_month = d.month

            is_weekend = d.weekday() >= 5
            is_holiday = d in holiday_set
            if is_weekend or is_holiday:
                # Occasional weekend support/ops shift
                if dept in ("Customer Support", "Operations") and is_weekend and rng.random() < 0.04:
                    in_dt = datetime.combine(d, datetime.min.time()) + timedelta(
                        hours=shift_hr, minutes=int(rng.integers(-5, 15))
                    )
                    work_mins = int(rng.integers(240, 480))
                    out_dt = in_dt + timedelta(minutes=work_mins)
                    attendance_rows.append(
                        {
                            "attendance_id": f"ATT-{emp_id}-{d.strftime('%Y%m%d')}",
                            "employee_id": emp_id,
                            "department": dept,
                            "attendance_date": d.isoformat(),
                            "shift": shift,
                            "status": "Present",
                            "check_in": in_dt.strftime("%Y-%m-%d %H:%M:%S"),
                            "check_out": out_dt.strftime("%Y-%m-%d %H:%M:%S"),
                            "overtime_hours": round(work_mins / 60.0, 2),
                            "work_mode": "On-Site",
                        }
                    )
                continue

            # Working day probabilities
            day_mult = 1.0
            if d.weekday() in (0, 4):  # Monday / Friday effect
                day_mult *= 1.35
            if d.month in (7, 8, 12):  # Seasonal sickness / year-end
                day_mult *= 1.25
            if prev_month_ot > 18:  # Burnout effect from heavy prior-month OT
                day_mult *= 1.30

            night_mult = 1.25 if shift == "Night" else 1.0
            p_absent_total = min(0.28, cfg["base_absent"] * rel * day_mult * night_mult)

            r = rng.random()
            if r < p_absent_total:
                # Split between Planned Leave vs Unplanned Absence
                is_leave = rng.random() < 0.68
                if is_leave:
                    leave_type = rng.choice(
                        ["Sick Leave", "Casual Leave", "Earned Leave", "Unpaid Leave"],
                        p=[0.38, 0.34, 0.22, 0.06],
                    )
                    approval = rng.choice(["Approved", "Pending", "Rejected"], p=[0.88, 0.07, 0.05])
                    status = "On Leave" if approval == "Approved" else "Absent"
                    leave_rows.append(
                        {
                            "leave_id": f"LV{leave_counter:05d}",
                            "employee_id": emp_id,
                            "department": dept,
                            "leave_date": d.isoformat(),
                            "leave_type": leave_type,
                            "duration_days": 1.0,
                            "approval_status": approval,
                            "reason_category": (
                                "Medical" if leave_type == "Sick Leave" else "Personal / Vacation"
                            ),
                        }
                    )
                    leave_counter += 1
                else:
                    status = "Absent"

                attendance_rows.append(
                    {
                        "attendance_id": f"ATT-{emp_id}-{d.strftime('%Y%m%d')}",
                        "employee_id": emp_id,
                        "department": dept,
                        "attendance_date": d.isoformat(),
                        "shift": shift,
                        "status": status,
                        "check_in": None,
                        "check_out": None,
                        "overtime_hours": 0.0,
                        "work_mode": "N/A",
                    }
                )
                continue

            # Half-day probability
            if rng.random() < 0.022 * rel:
                late_min = int(max(0, rng.normal(10, 12)))
                in_dt = datetime.combine(d, datetime.min.time()) + timedelta(
                    hours=shift_hr, minutes=late_min
                )
                work_mins = int(rng.integers(240, 285))
                out_dt = in_dt + timedelta(minutes=work_mins)
                work_mode = "WFH" if rng.random() < cfg["wfh_rate"] else "On-Site"
                attendance_rows.append(
                    {
                        "attendance_id": f"ATT-{emp_id}-{d.strftime('%Y%m%d')}",
                        "employee_id": emp_id,
                        "department": dept,
                        "attendance_date": d.isoformat(),
                        "shift": shift,
                        "status": "Half-Day",
                        "check_in": in_dt.strftime("%Y-%m-%d %H:%M:%S"),
                        "check_out": out_dt.strftime("%Y-%m-%d %H:%M:%S"),
                        "overtime_hours": 0.0,
                        "work_mode": work_mode,
                    }
                )
                continue

            # Present or Late
            p_late = min(0.35, cfg["base_late"] * rel * (1.2 if d.weekday() == 0 else 1.0))
            is_late = rng.random() < p_late
            if is_late:
                arrival_offset = int(rng.integers(16, 85))
                status = "Late"
            else:
                arrival_offset = int(rng.integers(-18, 15))
                status = "Present"

            in_dt = datetime.combine(d, datetime.min.time()) + timedelta(
                hours=shift_hr, minutes=arrival_offset
            )

            # Work duration (standard 9h including 1h break -> ~510-555 mins)
            ot_boost = 1.4 if (dept == "Engineering" and d.month in (3, 9, 11)) else 1.0
            if dept == "Operations" and d.month in (10, 11, 12):
                ot_boost = 1.5

            ot_hours = 0.0
            if rng.random() < cfg["ot_prob"] * ot_boost:
                ot_hours = round(float(rng.choice([1.0, 1.5, 2.0, 2.5, 3.0], p=[0.35, 0.25, 0.22, 0.12, 0.06])), 2)
                month_ot_accum += ot_hours

            base_mins = int(rng.normal(535, 18))
            total_mins = max(420, base_mins + int(ot_hours * 60))
            out_dt = in_dt + timedelta(minutes=total_mins)

            work_mode = "WFH" if rng.random() < cfg["wfh_rate"] else "On-Site"
            if work_mode == "WFH" and status == "Present" and rng.random() < 0.6:
                status = "WFH"

            attendance_rows.append(
                {
                    "attendance_id": f"ATT-{emp_id}-{d.strftime('%Y%m%d')}",
                    "employee_id": emp_id,
                    "department": dept,
                    "attendance_date": d.isoformat(),
                    "shift": shift,
                    "status": status,
                    "check_in": in_dt.strftime("%Y-%m-%d %H:%M:%S"),
                    "check_out": out_dt.strftime("%Y-%m-%d %H:%M:%S"),
                    "overtime_hours": ot_hours,
                    "work_mode": work_mode,
                }
            )

    return pd.DataFrame(attendance_rows), pd.DataFrame(leave_rows)


def inject_realistic_dirtiness(att_df: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    """Inject realistic raw-data anomalies so the Pandas cleaning script has real work to do."""
    df = att_df.copy()
    n = len(df)

    # 1. Inconsistent status casing / abbreviations (~3%)
    dirty_idx = rng.choice(n, size=int(n * 0.03), replace=False)
    replacements = {
        "Present": ["present", "Present ", "P"],
        "Absent": ["absent", "ABSENT", "A"],
        "WFH": ["Work From Home", "wfh"],
        "Late": ["late", "Late Arrival"],
    }
    for i in dirty_idx:
        st = df.at[i, "status"]
        if st in replacements:
            df.at[i, "status"] = rng.choice(replacements[st])

    # 2. Missing check_out punches on ~1.2% of worked days
    worked_mask = df["check_in"].notna() & df["check_out"].notna()
    worked_idx = df[worked_mask].index.to_numpy()
    miss_out_idx = rng.choice(worked_idx, size=int(len(worked_idx) * 0.012), replace=False)
    df.loc[miss_out_idx, "check_out"] = None

    # 3. A few negative/corrupted overtime entries (~40 rows)
    ot_idx = rng.choice(n, size=40, replace=False)
    df.loc[ot_idx, "overtime_hours"] = -1.5

    # 4. Duplicate log rows (~1.0%)
    dup_rows = df.sample(frac=0.01, random_state=SEED)
    df = pd.concat([df, dup_rows], ignore_index=True)

    # Shuffle slightly before export
    df = df.sample(frac=1.0, random_state=SEED).reset_index(drop=True)
    return df


def main() -> None:
    os.makedirs(RAW_DIR, exist_ok=True)
    rng = np.random.default_rng(SEED)

    holidays_df = pd.DataFrame(
        HOLIDAYS_2025, columns=["holiday_date", "holiday_name", "holiday_type"]
    )
    employees_df = generate_employees(rng)
    att_clean_base, leaves_df = generate_attendance_and_leaves(employees_df, holidays_df, rng)
    att_raw_df = inject_realistic_dirtiness(att_clean_base, rng)

    # Drop internal helper column before saving employees.csv
    employees_export = employees_df.drop(columns=["_reliability_factor"])

    employees_export.to_csv(os.path.join(RAW_DIR, "employees.csv"), index=False)
    holidays_df.to_csv(os.path.join(RAW_DIR, "holidays_2025.csv"), index=False)
    leaves_df.to_csv(os.path.join(RAW_DIR, "leave_requests.csv"), index=False)
    att_raw_df.to_csv(os.path.join(RAW_DIR, "attendance_logs_raw.csv"), index=False)

    print("Generated raw datasets in data/raw/:")
    print(f"  employees.csv           : {len(employees_export):,} rows")
    print(f"  holidays_2025.csv       : {len(holidays_df):,} rows")
    print(f"  leave_requests.csv      : {len(leaves_df):,} rows")
    print(f"  attendance_logs_raw.csv : {len(att_raw_df):,} rows (includes injected anomalies)")


if __name__ == "__main__":
    main()
