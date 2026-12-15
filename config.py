"""Central configuration for the CampusOne unified campus platform."""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


class Config:
    """Application configuration with safe local-development defaults."""

    # Prototype secret key fallback — MUST be overridden via environment variable before deployment.
    SECRET_KEY = os.environ.get(
        "CAMPUSONE_SECRET_KEY",
        "dev-only-campusone-secret-key-change-before-deployment",
    )

    INSTANCE_DIR = (
        Path("/tmp/campusone")
        if os.environ.get("VERCEL")
        else BASE_DIR / "instance"
    )
    DATABASE_PATH = Path(
        os.environ.get("CAMPUSONE_DB_PATH", str(INSTANCE_DIR / "campus_hub.db"))
    )
    UPLOAD_FOLDER = Path(
        os.environ.get("CAMPUSONE_UPLOAD_FOLDER", str(INSTANCE_DIR / "uploads"))
    )

    # Image upload limits for CampusFix (2 MB max)
    MAX_CONTENT_LENGTH = 2 * 1024 * 1024
    ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}

    # CampusFix domain constants (single source of truth for easy editing)
    CAMPUSFIX_CATEGORIES = [
        "Electrical",
        "Water",
        "Cleanliness",
        "Classroom",
        "Laboratory",
        "Library",
        "Internet",
        "Furniture",
        "Other",
    ]
    CAMPUSFIX_STATUSES = [
        "Submitted",
        "Assigned",
        "In Progress",
        "Resolved",
        "Rejected",
    ]
    CAMPUSFIX_PRIORITIES = ["Low", "Medium", "High"]
    CAMPUSFIX_DEPARTMENTS = [
        "Electrical",
        "Maintenance",
        "Housekeeping",
        "IT Support",
        "Administration",
    ]

    # CampusBus Kerala domain constants
    BUS_CATEGORIES = ["KSRTC / Public", "Private", "College"]
    BUS_SERVICE_DAYS = ["Daily", "Weekday", "Saturday", "Sunday"]
    BUS_VERIFICATION_STATUSES = [
        "Verified schedule",
        "Community submitted",
        "Needs verification",
        "Outdated information",
    ]

    # Campus Skill Exchange domain constants
    SKILL_YEAR_GROUPS = [
        "1st Year",
        "2nd Year",
        "3rd Year",
        "4th Year",
        "Postgrad",
    ]
    SKILL_AVAILABILITIES = [
        "Weekday Mornings",
        "Weekday Afternoons",
        "Weekday Evenings",
        "Wednesday Afternoons",
        "Weekends",
        "Flexible",
    ]
    SKILL_FORMATS = [
        "Campus Library",
        "Campus Study Area",
        "Online",
        "Either",
    ]
    SKILL_REQUEST_STATUSES = [
        "Requested",
        "Accepted",
        "Completed",
        "Cancelled",
    ]
