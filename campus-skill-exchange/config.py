"""Configuration for the standalone Campus Skill Exchange prototype."""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


class Config:
    """Local prototype settings without paid services or external APIs."""

    SECRET_KEY = os.environ.get(
        "SKILL_EXCHANGE_SECRET_KEY",
        "dev-only-campus-skill-exchange-secret-key",
    )
    INSTANCE_DIR = (
        Path("/tmp/campus-skill-exchange")
        if os.environ.get("VERCEL")
        else BASE_DIR / "instance"
    )
    DATABASE_PATH = Path(
        os.environ.get("SKILL_EXCHANGE_DB_PATH", str(INSTANCE_DIR / "skill_exchange.db"))
    )

    YEAR_GROUPS = [
        "1st Year",
        "2nd Year",
        "3rd Year",
        "4th Year",
        "Postgrad",
    ]
    AVAILABILITIES = [
        "Weekday Mornings",
        "Weekday Afternoons",
        "Weekday Evenings",
        "Wednesday Afternoons",
        "Weekends",
        "Flexible",
    ]
    FORMATS = [
        "Campus Library (Public Area)",
        "Campus Study Hall",
        "Online",
        "Either",
    ]
    REQUEST_STATUSES = [
        "Requested",
        "Accepted",
        "Completed",
        "Cancelled",
    ]
