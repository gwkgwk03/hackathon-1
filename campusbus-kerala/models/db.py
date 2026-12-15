"""Database connection and validation helpers for CampusBus Kerala."""

import re
import sqlite3
from datetime import datetime
from pathlib import Path

from flask import current_app, g

SCHEMA_PATH = Path(__file__).resolve().parent.parent / "database" / "schema.sql"
TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def get_db() -> sqlite3.Connection:
    """Return request-scoped SQLite connection with foreign keys enabled."""
    if "db" not in g:
        db_path = Path(current_app.config["DATABASE_PATH"])
        db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        g.db = conn
    return g.db


def close_db(_exception=None) -> None:
    """Close database connection at the end of a request."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(db_path: Path | None = None) -> None:
    """Create all CampusBus Kerala tables from schema.sql."""
    target = Path(db_path or current_app.config["DATABASE_PATH"])
    target.parent.mkdir(parents=True, exist_ok=True)
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    conn = sqlite3.connect(str(target))
    try:
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.executescript(schema_sql)
        conn.commit()
    finally:
        conn.close()


def clean_text(value: str | None, max_len: int = 200) -> str:
    """Trim whitespace and cap string length."""
    if not value:
        return ""
    return value.strip()[:max_len]


def is_valid_hhmm(value: str) -> bool:
    """Check 24-hour HH:MM time format."""
    return bool(TIME_RE.match(value.strip()))


def parse_optional_float(raw: str | None, min_val: float, max_val: float) -> tuple[float | None, bool]:
    """Parse optional coordinate string; returns (float_or_none, is_valid)."""
    if raw is None or raw.strip() == "":
        return None, True
    try:
        val = float(raw.strip())
    except ValueError:
        return None, False
    if val < min_val or val > max_val:
        return None, False
    return val, True


def compute_duration(dep: str | None, arr: str | None) -> str | None:
    """Compute human-readable duration when both departure and arrival HH:MM exist."""
    if not dep or not arr or not is_valid_hhmm(dep) or not is_valid_hhmm(arr):
        return None
    t1 = datetime.strptime(dep.strip(), "%H:%M")
    t2 = datetime.strptime(arr.strip(), "%H:%M")
    minutes = int((t2 - t1).total_seconds() // 60)
    if minutes <= 0:
        return None
    hours, mins = divmod(minutes, 60)
    if hours and mins:
        return f"{hours}h {mins}m"
    if hours:
        return f"{hours}h"
    return f"{mins}m"
