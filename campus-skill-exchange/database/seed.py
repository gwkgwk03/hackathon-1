"""Idempotent DEMO DATA seeder for Campus Skill Exchange."""

import json
import sqlite3
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config import Config
from database import init_db


def seed_database(db_path: Path | None = None, reset: bool = False) -> None:
    """Create tables and insert varied demo listings across year groups and skill types."""
    target = Path(db_path or Config.DATABASE_PATH)
    if reset and target.exists():
        target.unlink()

    init_db(target)

    conn = sqlite3.connect(str(target))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")

    try:
        if conn.execute("SELECT COUNT(*) AS cnt FROM profiles").fetchone()["cnt"] > 0:
            print(f"Database already seeded at {target}. Use --reset to rebuild.")
            return

        demo_profiles = [
            (
                "Asha N.",
                "2nd Year",
                json.dumps(["Poster Design", "Public Speaking"]),
                json.dumps(["Python", "Git & GitHub"]),
                "Beginner in Python; comfortable designing club posters in Canva.",
                "Wednesday Afternoons",
                "Campus Library (Public Area)",
                "Happy to help with event posters and presentation practice while learning Python basics.",
                1,
            ),
            (
                "Rahul M.",
                "3rd Year",
                json.dumps(["Python", "SQL & Databases", "Git & GitHub"]),
                json.dumps(["Technical Writing"]),
                "Self-described intermediate in Python from coursework and small projects.",
                "Wednesday Afternoons",
                "Campus Library (Public Area)",
                "Glad to walk beginners through Python setup, loops, and simple scripts.",
                1,
            ),
            (
                "Devika S.",
                "4th Year",
                json.dumps(["Web Basics (HTML/CSS)", "C Programming"]),
                json.dumps(["Spoken English"]),
                "Comfortable explaining HTML/CSS page layouts and basic C pointers.",
                "Weekday Evenings",
                "Online",
                "Prefer calm 45-minute online sessions with screen sharing.",
                1,
            ),
            (
                "Karthik V.",
                "1st Year",
                json.dumps([]),
                json.dumps(["Python", "Excel & Spreadsheets"]),
                "Just starting college and looking for beginner-friendly guidance.",
                "Weekends",
                "Either",
                "Do not have a skill to teach yet—grateful for any beginner help!",
                1,
            ),
            (
                "Fathima R.",
                "Postgrad",
                json.dumps(["Technical Writing", "Excel & Spreadsheets"]),
                json.dumps(["Poster Design"]),
                "Experienced with lab reports, citations, and spreadsheet charts.",
                "Weekday Afternoons",
                "Campus Study Hall",
                "Happy to review lab report structure or help clean up spreadsheet formulas.",
                1,
            ),
            (
                "Nikhil T.",
                "2nd Year",
                json.dumps(["Guitar Basics", "Photography"]),
                json.dumps(["Web Basics (HTML/CSS)"]),
                "Plays acoustic guitar in campus music club; basic camera framing.",
                "Flexible",
                "Campus Study Hall",
                "Happy to teach first guitar chords or outdoor campus photography tips.",
                1,
            ),
        ]

        conn.executemany(
            """
            INSERT INTO profiles (
                display_name, year_group, can_teach_json, want_to_learn_json,
                experience_notes, broad_availability, preferred_format, intro, is_demo
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            demo_profiles,
        )

        # Seed one sample Completed request so My Sessions & Feedback have realistic demo state
        asha_id = conn.execute("SELECT profile_id FROM profiles WHERE display_name = 'Asha N.'").fetchone()["profile_id"]
        devika_id = conn.execute("SELECT profile_id FROM profiles WHERE display_name = 'Devika S.'").fetchone()["profile_id"]

        cur = conn.execute(
            """
            INSERT INTO learning_requests (
                learner_profile_id, peer_profile_id, requested_skill, offered_skill,
                message, match_reason, status
            )
            VALUES (?, ?, 'Web Basics (HTML/CSS)', '', 'Would love tips on responsive flexbox layouts.', 'Demo sample completed session.', 'Completed')
            """,
            (asha_id, devika_id),
        )
        req_id = cur.lastrowid
        conn.execute(
            """
            INSERT INTO session_plans (request_id, goal, steps_json, materials, meeting_setting)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                req_id,
                "Build a simple responsive two-column webpage layout",
                json.dumps([
                    "10 min: Review basic HTML semantic tags",
                    "25 min: Style a two-column layout with CSS Flexbox",
                    "10 min: Test mobile width resizing",
                ]),
                "Laptop and text editor",
                "Online (campus-approved video call)",
            ),
        )

        conn.commit()
        print(f"Successfully initialized and seeded Campus Skill Exchange DB at {target}.")
    finally:
        conn.close()


if __name__ == "__main__":
    reset_flag = "--reset" in sys.argv
    seed_database(reset=reset_flag)
