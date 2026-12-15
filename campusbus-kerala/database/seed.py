"""Idempotent database initializer and clearly-labelled DEMO DATA seeder for CampusBus Kerala."""

import sqlite3
import sys
from pathlib import Path

from werkzeug.security import generate_password_hash

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config import Config
from models.db import init_db


def seed_database(db_path: Path | None = None, reset: bool = False) -> None:
    """Initialize schema and insert clearly marked DEMO DATA records."""
    target = Path(db_path or Config.DATABASE_PATH)
    if reset and target.exists():
        target.unlink()

    init_db(target)

    conn = sqlite3.connect(str(target))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")

    try:
        if conn.execute("SELECT COUNT(*) AS cnt FROM operators").fetchone()["cnt"] > 0:
            print(f"Database already seeded at {target}. Use --reset to rebuild.")
            return

        # 1. Users (Admin + Regular User)
        conn.executemany(
            "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, ?)",
            [
                ("CampusBus Admin (Demo)", "admin@campusbus.demo", generate_password_hash("DemoAdmin!123"), "admin"),
                ("Student Commuter (Demo)", "student@campusbus.demo", generate_password_hash("DemoUser!123"), "user"),
            ],
        )

        # 2. Service Days & Data Sources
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
                ("DEMO DATA — Sample KSRTC Timetable", "https://onlineksrtcswift.com/", "Hackathon demo dataset"),
                ("DEMO DATA — Sample KSRTC Swift Circular", "https://onlineksrtcswift.com/", "Hackathon demo dataset"),
                ("DEMO DATA — Sample Private Operator Sheet", None, "Hackathon demo dataset"),
                ("DEMO DATA — Sample College Transport Office", None, "Hackathon demo dataset"),
            ],
        )
        ds_ksrtc = conn.execute("SELECT data_source_id FROM data_sources WHERE source_name LIKE '%KSRTC Timetable%'").fetchone()["data_source_id"]
        ds_swift = conn.execute("SELECT data_source_id FROM data_sources WHERE source_name LIKE '%KSRTC Swift%'").fetchone()["data_source_id"]
        ds_priv = conn.execute("SELECT data_source_id FROM data_sources WHERE source_name LIKE '%Private%'").fetchone()["data_source_id"]
        ds_col = conn.execute("SELECT data_source_id FROM data_sources WHERE source_name LIKE '%College%'").fetchone()["data_source_id"]

        # 3. Operators (Public KSRTC / KSRTC Swift / Private / College)
        conn.executemany(
            "INSERT INTO operators (operator_name, operator_type, contact_information) VALUES (?, ?, ?)",
            [
                ("Kerala KSRTC (Demo)", "KSRTC / Public", "Demo Enquiry Desk"),
                ("KSRTC Swift (Demo)", "KSRTC / Public", "Demo Intercity Desk"),
                ("Sree Padmanabha Travels (Demo)", "Private", "Demo Stage Carriage"),
                ("Campus Transport Cell (Demo)", "College", "Demo College Office"),
            ],
        )
        op_ksrtc = conn.execute("SELECT operator_id FROM operators WHERE operator_name LIKE 'Kerala KSRTC%'").fetchone()["operator_id"]
        op_swift = conn.execute("SELECT operator_id FROM operators WHERE operator_name LIKE 'KSRTC Swift%'").fetchone()["operator_id"]
        op_priv = conn.execute("SELECT operator_id FROM operators WHERE operator_type = 'Private'").fetchone()["operator_id"]
        op_col = conn.execute("SELECT operator_id FROM operators WHERE operator_type = 'College'").fetchone()["operator_id"]

        # 4. Buses
        conn.executemany(
            "INSERT INTO buses (operator_id, registration_number, bus_name, bus_category, active_status) VALUES (?, ?, ?, ?, 1)",
            [
                (op_ksrtc, "KL-15-DEMO-101", "KSRTC City Circular Fast", "KSRTC / Public"),
                (op_swift, "KL-15-DEMO-108", "KSRTC Swift AC Feeder", "KSRTC / Public"),
                (op_priv, "KL-01-DEMO-204", "Padmanabha Express", "Private"),
                (op_col, "KL-01-DEMO-309", "Campus Morning Shuttle A", "College"),
                (op_col, "KL-01-DEMO-310", "Campus Inner Loop Shuttle", "College"),
            ],
        )
        b_ksrtc = conn.execute("SELECT bus_id FROM buses WHERE bus_name = 'KSRTC City Circular Fast'").fetchone()["bus_id"]
        b_swift = conn.execute("SELECT bus_id FROM buses WHERE bus_name = 'KSRTC Swift AC Feeder'").fetchone()["bus_id"]
        b_priv = conn.execute("SELECT bus_id FROM buses WHERE bus_name = 'Padmanabha Express'").fetchone()["bus_id"]
        b_col1 = conn.execute("SELECT bus_id FROM buses WHERE bus_name = 'Campus Morning Shuttle A'").fetchone()["bus_id"]
        b_col2 = conn.execute("SELECT bus_id FROM buses WHERE bus_name = 'Campus Inner Loop Shuttle'").fetchone()["bus_id"]

        # 5. Bus Stops (Thiruvananthapuram demo corridor + 2 stops without coordinates)
        conn.executemany(
            "INSERT INTO bus_stops (stop_name, district, latitude, longitude) VALUES (?, ?, ?, ?)",
            [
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
                ("Hostel Annex Stop", "Thiruvananthapuram", None, None),
                ("South Campus Gate", "Thiruvananthapuram", None, None),
            ],
        )
        stop_map = {
            r["stop_name"]: r["stop_id"]
            for r in conn.execute("SELECT stop_id, stop_name FROM bus_stops").fetchall()
        }

        # 6. Routes
        conn.executemany(
            """
            INSERT INTO routes (
                bus_id, route_name, source, destination, route_description,
                verification_status, is_active, is_demo
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (b_ksrtc, "Thampanoor - Technopark via Sreekaryam", "Thampanoor", "Technopark", "Sample KSRTC service connecting central bus stand, college gate, and Technopark.", "Verified schedule", 1, 1),
                (b_swift, "Thampanoor - Kazhakootam Swift Corridor", "Thampanoor", "Kazhakootam", "Sample KSRTC Swift limited-stop morning commuter route.", "Verified schedule", 1, 1),
                (b_priv, "East Fort - Kazhakootam NH Bypass", "East Fort", "Kazhakootam", "Sample private stage carriage via Pattom and Ulloor.", "Needs verification", 1, 1),
                (b_col1, "Thampanoor - CET College Morning Shuttle", "Thampanoor", "CET College Gate", "Sample college shuttle for students and faculty.", "Verified schedule", 1, 1),
                (b_col2, "Hostel Annex - South Campus Gate (No Map Coords)", "Hostel Annex Stop", "South Campus Gate", "Sample campus loop without GPS coordinates (list fallback demo).", "Community submitted", 1, 1),
            ],
        )
        r_ids = [r["route_id"] for r in conn.execute("SELECT route_id FROM routes ORDER BY route_id ASC").fetchall()]

        def add_route_schedule(route_id, stop_entries, data_source_id, service_day, verified_date):
            for idx, (sname, dep, arr) in enumerate(stop_entries, start=1):
                sid = stop_map[sname]
                conn.execute("INSERT INTO route_stops (route_id, stop_id, stop_order) VALUES (?, ?, ?)", (route_id, sid, idx))
                conn.execute(
                    """
                    INSERT INTO bus_schedules (
                        route_id, stop_id, departure_time, arrival_time,
                        service_day, last_verified_date, data_source_id
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (route_id, sid, dep, arr, service_day, verified_date, data_source_id),
                )

        add_route_schedule(
            r_ids[0],
            [
                ("Thampanoor", "07:30", None),
                ("Statue", "07:38", "07:37"),
                ("Pattom", "07:50", "07:49"),
                ("Ulloor", "08:02", "08:01"),
                ("Sreekaryam", "08:10", "08:09"),
                ("CET College Gate", "08:18", "08:17"),
                ("Technopark", "08:35", "08:35"),
            ],
            ds_ksrtc,
            "Daily",
            "2026-12-01",
        )

        add_route_schedule(
            r_ids[1],
            [
                ("Thampanoor", "08:05", None),
                ("Pattom", "08:20", "08:19"),
                ("Kesavadasapuram", "08:27", "08:26"),
                ("Kazhakootam", "08:48", "08:48"),
            ],
            ds_swift,
            "Daily",
            "2026-12-08",
        )

        add_route_schedule(
            r_ids[2],
            [
                ("East Fort", "08:00", None),
                ("Pattom", "08:16", "08:15"),
                ("Kesavadasapuram", "08:23", "08:22"),
                ("Ulloor", "08:30", "08:29"),
                ("Kazhakootam", "08:52", "08:52"),
            ],
            ds_priv,
            "Weekday",
            "2026-11-15",
        )

        add_route_schedule(
            r_ids[3],
            [
                ("Thampanoor", "08:15", None),
                ("Pattom", "08:32", "08:31"),
                ("Sreekaryam", "08:48", "08:47"),
                ("CET College Gate", "08:55", "08:55"),
            ],
            ds_col,
            "Weekday",
            "2026-12-10",
        )

        add_route_schedule(
            r_ids[4],
            [
                ("Hostel Annex Stop", "08:40", None),
                ("South Campus Gate", "08:50", "08:50"),
            ],
            ds_col,
            "Daily",
            "2026-12-05",
        )

        conn.commit()
        print(f"Successfully initialized and seeded CampusBus Kerala DB at {target}.")
    finally:
        conn.close()


if __name__ == "__main__":
    reset_flag = "--reset" in sys.argv
    seed_database(reset=reset_flag)
