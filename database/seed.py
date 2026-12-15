"""Idempotent database initializer and DEMO DATA seeder for CampusOne."""

import json
import sqlite3
import sys
from pathlib import Path

from werkzeug.security import generate_password_hash

# Ensure project root is importable when executed as `python database/seed.py`
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config import Config
from database import init_db


def seed_database(db_path: Path | None = None, reset: bool = False) -> None:
    """Create tables and insert clearly labelled DEMO DATA if empty (or after reset)."""
    target = Path(db_path or Config.DATABASE_PATH)
    if reset and target.exists():
        target.unlink()

    init_db(target)

    conn = sqlite3.connect(str(target))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")

    try:
        existing_users = conn.execute("SELECT COUNT(*) AS cnt FROM users").fetchone()["cnt"]
        if existing_users > 0:
            print(f"Database already seeded at {target}. Pass --reset to rebuild.")
            return

        # 1. Demo Users (passwords hashed via Werkzeug)
        demo_user_pw = generate_password_hash("DemoUser!123")
        demo_admin_pw = generate_password_hash("DemoAdmin!123")

        users_data = [
            ("Asha Nair (Demo)", "asha.student@demo.campus", demo_user_pw, "student", None, 1),
            ("Rahul Menon (Demo)", "rahul.student@demo.campus", demo_user_pw, "student", None, 1),
            ("Dr. Meera Pillai (Demo)", "meera.faculty@demo.campus", demo_user_pw, "faculty", None, 1),
            ("Suresh Kumar (Demo)", "elec.staff@demo.campus", demo_user_pw, "staff", "Electrical", 1),
            ("Anitha Raj (Demo)", "it.staff@demo.campus", demo_user_pw, "staff", "IT Support", 1),
            ("Campus Admin (Demo)", "admin@demo.campus", demo_admin_pw, "admin", "Administration", 1),
        ]
        conn.executemany(
            """
            INSERT INTO users (name, email, password_hash, role, department, is_demo)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            users_data,
        )

        asha_id = conn.execute("SELECT user_id FROM users WHERE email = 'asha.student@demo.campus'").fetchone()["user_id"]
        rahul_id = conn.execute("SELECT user_id FROM users WHERE email = 'rahul.student@demo.campus'").fetchone()["user_id"]
        meera_id = conn.execute("SELECT user_id FROM users WHERE email = 'meera.faculty@demo.campus'").fetchone()["user_id"]
        elec_id = conn.execute("SELECT user_id FROM users WHERE email = 'elec.staff@demo.campus'").fetchone()["user_id"]
        it_id = conn.execute("SELECT user_id FROM users WHERE email = 'it.staff@demo.campus'").fetchone()["user_id"]
        admin_id = conn.execute("SELECT user_id FROM users WHERE email = 'admin@demo.campus'").fetchone()["user_id"]

        # 2. CampusFix Demo Complaints
        complaints = [
            (
                "CF-2026-0001",
                asha_id,
                "Projector flickering in Lecture Hall 3",
                "The ceiling projector turns off after 10 minutes during morning lectures.",
                "Electrical",
                "Main Block, Lecture Hall 3",
                "High",
                "In Progress",
                "Electrical",
                elec_id,
                0,
            ),
            (
                "CF-2026-0002",
                meera_id,
                "Lab Wi-Fi dropping in CS Lab 2",
                "Students lose Wi-Fi connection every few minutes near the back row.",
                "Internet",
                "CS Block, Lab 2",
                "Medium",
                "Resolved",
                "IT Support",
                it_id,
                0,
            ),
            (
                "CF-2026-0003",
                rahul_id,
                "Water cooler leaking near Library",
                "Small puddle forming under the corridor water dispenser on 1st floor.",
                "Water",
                "Central Library, 1st Floor Corridor",
                "Low",
                "Submitted",
                None,
                None,
                0,
            ),
        ]
        conn.executemany(
            """
            INSERT INTO complaints (
                reference_id, submitter_id, title, description, category, location,
                priority, status, assigned_department, assigned_staff_id, resolution_confirmed
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            complaints,
        )

        c1 = conn.execute("SELECT complaint_id FROM complaints WHERE reference_id = 'CF-2026-0001'").fetchone()["complaint_id"]
        c2 = conn.execute("SELECT complaint_id FROM complaints WHERE reference_id = 'CF-2026-0002'").fetchone()["complaint_id"]
        c3 = conn.execute("SELECT complaint_id FROM complaints WHERE reference_id = 'CF-2026-0003'").fetchone()["complaint_id"]

        history_rows = [
            (c1, asha_id, None, "Submitted", "Complaint submitted."),
            (c1, admin_id, "Submitted", "Assigned", "Assigned to Electrical department (High priority)."),
            (c1, elec_id, "Assigned", "In Progress", "Checked power adapter; ordering replacement lamp cable."),
            (c2, meera_id, None, "Submitted", "Complaint submitted."),
            (c2, admin_id, "Submitted", "Assigned", "Assigned to IT Support."),
            (c2, it_id, "Assigned", "Resolved", "Replaced loose access-point patch cable and verified signal."),
            (c3, rahul_id, None, "Submitted", "Complaint submitted."),
        ]
        conn.executemany(
            """
            INSERT INTO complaint_history (complaint_id, actor_id, previous_status, new_status, note)
            VALUES (?, ?, ?, ?, ?)
            """,
            history_rows,
        )

        # 3. CampusBus Kerala Demo Data (Thiruvananthapuram Demo Corridor)
        conn.executemany(
            "INSERT INTO service_days (day_code, description) VALUES (?, ?)",
            [
                ("Daily", "Runs all 7 days"),
                ("Weekday", "Runs Monday to Friday"),
                ("Saturday", "Runs on Saturdays"),
                ("Sunday", "Runs on Sundays"),
            ],
        )

        conn.executemany(
            "INSERT INTO data_sources (source_name, source_url, notes) VALUES (?, ?, ?)",
            [
                ("DEMO DATA — Sample KSRTC Timetable", "https://onlineksrtcswift.com/", "Prototype demonstration dataset"),
                ("DEMO DATA — Sample Private Operator Sheet", None, "Prototype demonstration dataset"),
                ("DEMO DATA — Sample College Transport Circular", None, "Prototype demonstration dataset"),
            ],
        )
        ds_ksrtc = conn.execute("SELECT data_source_id FROM data_sources WHERE source_name LIKE '%KSRTC%'").fetchone()["data_source_id"]
        ds_priv = conn.execute("SELECT data_source_id FROM data_sources WHERE source_name LIKE '%Private%'").fetchone()["data_source_id"]
        ds_col = conn.execute("SELECT data_source_id FROM data_sources WHERE source_name LIKE '%College%'").fetchone()["data_source_id"]

        conn.executemany(
            "INSERT INTO operators (operator_name, operator_type, contact_information) VALUES (?, ?, ?)",
            [
                ("Kerala KSRTC (Demo)", "KSRTC / Public", "Demo Enquiry Desk"),
                ("Sree Padmanabha Travels (Demo)", "Private", "Demo Stage Carriage"),
                ("Campus Transport Cell (Demo)", "College", "Demo College Office"),
            ],
        )
        op_ksrtc = conn.execute("SELECT operator_id FROM operators WHERE operator_type = 'KSRTC / Public'").fetchone()["operator_id"]
        op_priv = conn.execute("SELECT operator_id FROM operators WHERE operator_type = 'Private'").fetchone()["operator_id"]
        op_col = conn.execute("SELECT operator_id FROM operators WHERE operator_type = 'College'").fetchone()["operator_id"]

        conn.executemany(
            "INSERT INTO buses (operator_id, registration_number, bus_name, bus_category, active_status) VALUES (?, ?, ?, ?, 1)",
            [
                (op_ksrtc, "KL-15-DEMO-101", "KSRTC City Circular Fast", "KSRTC / Public"),
                (op_priv, "KL-01-DEMO-204", "Padmanabha Express", "Private"),
                (op_col, "KL-01-DEMO-309", "Campus Morning Shuttle A", "College"),
                (op_col, "KL-01-DEMO-310", "Campus Inner Loop Shuttle", "College"),
            ],
        )
        b_ksrtc = conn.execute("SELECT bus_id FROM buses WHERE bus_name = 'KSRTC City Circular Fast'").fetchone()["bus_id"]
        b_priv = conn.execute("SELECT bus_id FROM buses WHERE bus_name = 'Padmanabha Express'").fetchone()["bus_id"]
        b_col1 = conn.execute("SELECT bus_id FROM buses WHERE bus_name = 'Campus Morning Shuttle A'").fetchone()["bus_id"]
        b_col2 = conn.execute("SELECT bus_id FROM buses WHERE bus_name = 'Campus Inner Loop Shuttle'").fetchone()["bus_id"]

        stops_data = [
            ("Thampanoor", "Thiruvananthapuram", 8.4875, 76.9525),
            ("East Fort", "Thiruvananthapuram", 8.4829, 76.9476),
            ("Statue", "Thiruvananthapuram", 8.4963, 76.9481),
            ("Pattom", "Thiruvananthapuram", 8.5226, 76.9420),
            ("Kesavadasapuram", "Thiruvananthapuram", 8.5364, 76.9355),
            ("Ulloor", "Thiruvananthapuram", 8.5450, 76.9278),
            ("Sreekaryam", "Thiruvananthapuram", 8.5502, 76.9158),
            ("CET College Gate", "Thiruvananthapuram", 8.5460, 76.9063),
            ("Kazhakootam", "Thiruvananthapuram", 8.5686, 76.8732),
            ("Technopark", "Thiruvananthapuram", 8.5567, 76.8816),
            # Stops intentionally without coordinates to test list-only map fallback
            ("Hostel Annex Stop", "Thiruvananthapuram", None, None),
            ("South Campus Gate", "Thiruvananthapuram", None, None),
        ]
        conn.executemany(
            "INSERT INTO bus_stops (stop_name, district, latitude, longitude) VALUES (?, ?, ?, ?)",
            stops_data,
        )
        stop_map = {
            r["stop_name"]: r["stop_id"]
            for r in conn.execute("SELECT stop_id, stop_name FROM bus_stops").fetchall()
        }

        routes_data = [
            (b_ksrtc, "Thampanoor - Technopark via Sreekaryam", "Thampanoor", "Technopark", "Sample KSRTC morning service connecting railway hub to campus & IT corridor.", "Verified schedule", 1, 1),
            (b_priv, "East Fort - Kazhakootam NH Bypass", "East Fort", "Kazhakootam", "Sample private stage carriage via Pattom and Ulloor.", "Needs verification", 1, 1),
            (b_col1, "Thampanoor - CET College Morning Bus", "Thampanoor", "CET College Gate", "Sample college shuttle for day scholars and faculty.", "Verified schedule", 1, 1),
            (b_col2, "Hostel Annex - South Campus Gate (No Map Coords)", "Hostel Annex Stop", "South Campus Gate", "Sample campus loop without GPS coordinates (demonstrates list fallback).", "Community submitted", 1, 1),
        ]
        conn.executemany(
            """
            INSERT INTO routes (
                bus_id, route_name, source, destination, route_description,
                verification_status, is_active, is_demo
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            routes_data,
        )
        r_ids = [
            r["route_id"]
            for r in conn.execute("SELECT route_id FROM routes ORDER BY route_id ASC").fetchall()
        ]

        # Route 1 stops & schedules
        r1_stops = [
            ("Thampanoor", "07:30", None, ds_ksrtc, "Daily"),
            ("Statue", "07:38", "07:37", ds_ksrtc, "Daily"),
            ("Pattom", "07:50", "07:49", ds_ksrtc, "Daily"),
            ("Ulloor", "08:02", "08:01", ds_ksrtc, "Daily"),
            ("Sreekaryam", "08:10", "08:09", ds_ksrtc, "Daily"),
            ("CET College Gate", "08:18", "08:17", ds_ksrtc, "Daily"),
            ("Technopark", "08:35", "08:35", ds_ksrtc, "Daily"),
        ]
        for idx, (sname, dep, arr, ds, sday) in enumerate(r1_stops, start=1):
            conn.execute("INSERT INTO route_stops (route_id, stop_id, stop_order) VALUES (?, ?, ?)", (r_ids[0], stop_map[sname], idx))
            conn.execute(
                "INSERT INTO bus_schedules (route_id, stop_id, departure_time, arrival_time, service_day, last_verified_date, data_source_id) VALUES (?, ?, ?, ?, ?, '2026-12-01', ?)",
                (r_ids[0], stop_map[sname], dep, arr, sday, ds),
            )

        # Route 2 stops & schedules
        r2_stops = [
            ("East Fort", "08:00", None, ds_priv, "Weekday"),
            ("Pattom", "08:16", "08:15", ds_priv, "Weekday"),
            ("Kesavadasapuram", "08:23", "08:22", ds_priv, "Weekday"),
            ("Ulloor", "08:30", "08:29", ds_priv, "Weekday"),
            ("Kazhakootam", "08:52", "08:52", ds_priv, "Weekday"),
        ]
        for idx, (sname, dep, arr, ds, sday) in enumerate(r2_stops, start=1):
            conn.execute("INSERT INTO route_stops (route_id, stop_id, stop_order) VALUES (?, ?, ?)", (r_ids[1], stop_map[sname], idx))
            conn.execute(
                "INSERT INTO bus_schedules (route_id, stop_id, departure_time, arrival_time, service_day, last_verified_date, data_source_id) VALUES (?, ?, ?, ?, ?, '2026-11-15', ?)",
                (r_ids[1], stop_map[sname], dep, arr, sday, ds),
            )

        # Route 3 stops & schedules
        r3_stops = [
            ("Thampanoor", "08:15", None, ds_col, "Weekday"),
            ("Pattom", "08:32", "08:31", ds_col, "Weekday"),
            ("Sreekaryam", "08:48", "08:47", ds_col, "Weekday"),
            ("CET College Gate", "08:55", "08:55", ds_col, "Weekday"),
        ]
        for idx, (sname, dep, arr, ds, sday) in enumerate(r3_stops, start=1):
            conn.execute("INSERT INTO route_stops (route_id, stop_id, stop_order) VALUES (?, ?, ?)", (r_ids[2], stop_map[sname], idx))
            conn.execute(
                "INSERT INTO bus_schedules (route_id, stop_id, departure_time, arrival_time, service_day, last_verified_date, data_source_id) VALUES (?, ?, ?, ?, ?, '2026-12-10', ?)",
                (r_ids[2], stop_map[sname], dep, arr, sday, ds),
            )

        # Route 4 (no coordinates)
        r4_stops = [
            ("Hostel Annex Stop", "08:40", None, ds_col, "Daily"),
            ("South Campus Gate", "08:50", "08:50", ds_col, "Daily"),
        ]
        for idx, (sname, dep, arr, ds, sday) in enumerate(r4_stops, start=1):
            conn.execute("INSERT INTO route_stops (route_id, stop_id, stop_order) VALUES (?, ?, ?)", (r_ids[3], stop_map[sname], idx))
            conn.execute(
                "INSERT INTO bus_schedules (route_id, stop_id, departure_time, arrival_time, service_day, last_verified_date, data_source_id) VALUES (?, ?, ?, ?, ?, '2026-12-05', ?)",
                (r_ids[3], stop_map[sname], dep, arr, sday, ds),
            )

        # 4. Campus Skill Exchange Demo Profiles
        skill_profiles = [
            (
                asha_id,
                "Asha N.",
                "2nd Year",
                json.dumps(["Poster Design", "Public Speaking"]),
                json.dumps(["Python", "Git & GitHub"]),
                "Beginner in Python; comfortable making college event posters.",
                "Wednesday Afternoons",
                "Campus Library",
                "Happy to help clubs design clean posters while learning Python basics.",
                1,
            ),
            (
                rahul_id,
                "Rahul M.",
                "3rd Year",
                json.dumps(["Python", "SQL & Databases", "Git & GitHub"]),
                json.dumps(["Technical Writing"]),
                "Built small Python scripts and SQLite class projects.",
                "Wednesday Afternoons",
                "Campus Library",
                "Patient peer mentor for first-time Python learners—no prior coding needed.",
                1,
            ),
            (
                None,
                "Devika S.",
                "4th Year",
                json.dumps(["Web Basics (HTML/CSS)", "Data Structures"]),
                json.dumps(["English Conversation"]),
                "Self-taught HTML/CSS and lab project mentoring.",
                "Weekday Evenings",
                "Online",
                "Can review HTML/CSS layouts or explain linked lists step by step.",
                1,
            ),
            (
                None,
                "Karthik V.",
                "1st Year",
                json.dumps([]),
                json.dumps(["Python", "Excel & Spreadsheets"]),
                "Just starting out and looking for beginner study sessions.",
                "Weekends",
                "Either",
                "Looking to learn Python from scratch for first-semester coursework.",
                1,
            ),
            (
                None,
                "Fathima R.",
                "Postgrad",
                json.dumps(["Technical Writing", "Excel & Spreadsheets"]),
                json.dumps(["Poster Design"]),
                "Experienced with lab reports, formatting, and spreadsheet formulas.",
                "Weekday Afternoons",
                "Campus Study Area",
                "Happy to help structure project reports or clean up spreadsheet data.",
                1,
            ),
        ]
        conn.executemany(
            """
            INSERT INTO skill_profiles (
                user_id, display_name, year_group, can_teach_json, want_to_learn_json,
                experience_notes, broad_availability, preferred_format, intro, is_demo
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            skill_profiles,
        )

        conn.commit()
        print(f"Successfully initialized and seeded CampusOne database at {target}.")
    finally:
        conn.close()


if __name__ == "__main__":
    reset_flag = "--reset" in sys.argv
    seed_database(reset=reset_flag)
