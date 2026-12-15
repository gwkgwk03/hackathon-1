"""Configuration for CampusBus Kerala standalone MVP."""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


class Config:
    """Application settings with local-development defaults."""

    SECRET_KEY = os.environ.get(
        "CAMPUSBUS_SECRET_KEY",
        "dev-only-campusbus-kerala-secret-key-change-before-deploy",
    )
    INSTANCE_DIR = (
        Path("/tmp/campusbus-kerala")
        if os.environ.get("VERCEL")
        else BASE_DIR / "instance"
    )
    DATABASE_PATH = Path(
        os.environ.get("CAMPUSBUS_DB_PATH", str(INSTANCE_DIR / "campusbus.db"))
    )

    BUS_CATEGORIES = ["KSRTC / Public", "Private", "College"]
    SERVICE_DAYS = ["Daily", "Weekday", "Saturday", "Sunday"]
    VERIFICATION_STATUSES = [
        "Verified schedule",
        "Community submitted",
        "Needs verification",
        "Outdated information",
    ]
