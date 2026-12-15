"""Idempotent database initializer and clearly labelled demo data seeder for CampusFix."""

import sqlite3
import sys
from pathlib import Path

from werkzeug.security import generate_password_hash

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config import Config
from database import init_db


def seed_database(db_path: Path | None = None, reset: bool = False) -> None:
    """Create tables and insert demo users and sample complaints."""
    target = Path(db_path or Config.DATABASE_PATH)
    if reset and target.exists():
        target.unlink()

    init_db(target)

    conn = sqlite3.connect(str(target))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")

    try:
        if conn.execute("SELECT COUNT(*) AS cnt FROM users").fetchone()["cnt"] > 0:
            print(f"Database already seeded at {target}. Use --reset to rebuild.")
            return

        demo_pw = generate_password_hash("DemoUser!123")
        admin_pw = generate_password_hash("DemoAdmin!123")

        users = [
            ("Asha Nair (Demo Student)", "asha.student@demo.campus", demo_pw, "student", None, 1),
            ("Rahul Menon (Demo Student)", "rahul.student@demo.campus", demo_pw, "student", None, 1),
            ("Dr. Meera Pillai (Demo Faculty)", "meera.faculty@demo.campus", demo_pw, "faculty", None, 1),
            ("Suresh Kumar (Demo Electrical Staff)", "elec.staff@demo.campus", demo_pw, "staff", "Electrical", 1),
            ("Anitha Raj (Demo IT Staff)", "it.staff@demo.campus", demo_pw, "staff", "IT Support", 1),
            ("Campus Admin (Demo)", "admin@demo.campus", admin_pw, "admin", "Administration", 1),
        ]
        conn.executemany(
            """
            INSERT INTO users (name, email, password_hash, role, department, is_demo)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            users,
        )

        asha_id = conn.execute("SELECT user_id FROM users WHERE email = 'asha.student@demo.campus'").fetchone()["user_id"]
        rahul_id = conn.execute("SELECT user_id FROM users WHERE email = 'rahul.student@demo.campus'").fetchone()["user_id"]
        meera_id = conn.execute("SELECT user_id FROM users WHERE email = 'meera.faculty@demo.campus'").fetchone()["user_id"]
        elec_id = conn.execute("SELECT user_id FROM users WHERE email = 'elec.staff@demo.campus'").fetchone()["user_id"]
        it_id = conn.execute("SELECT user_id FROM users WHERE email = 'it.staff@demo.campus'").fetchone()["user_id"]
        admin_id = conn.execute("SELECT user_id FROM users WHERE email = 'admin@demo.campus'").fetchone()["user_id"]

        complaints = [
            (
                "CF-2026-0001",
                asha_id,
                "Projector flickering in Lecture Hall 3",
                "Ceiling projector shuts off after 10 minutes during morning classes.",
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
                "Workstations lose Wi-Fi connectivity near the back row.",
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
                "Small puddle forming under the 1st-floor corridor water dispenser.",
                "Water",
                "Central Library, 1st Floor",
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

        history = [
            (c1, asha_id, None, "Submitted", "Complaint submitted."),
            (c1, admin_id, "Submitted", "Assigned", "Assigned to Electrical department (High priority)."),
            (c1, elec_id, "Assigned", "In Progress", "Inspected power adapter; replacing lamp cable."),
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
            history,
        )

        conn.commit()
        print(f"Successfully initialized and seeded CampusFix DB at {target}.")
    finally:
        conn.close()


if __name__ == "__main__":
    reset_flag = "--reset" in sys.argv
    seed_database(reset=reset_flag)
