"""Configuration for the standalone CampusFix MVP."""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


class Config:
    """Prototype configuration with local-development defaults."""

    # Prototype fallback key — override via CAMPUSFIX_SECRET_KEY before any real deployment.
    SECRET_KEY = os.environ.get(
        "CAMPUSFIX_SECRET_KEY",
        "dev-only-campusfix-secret-key-change-before-deployment",
    )

    INSTANCE_DIR = (
        Path("/tmp/campusfix")
        if os.environ.get("VERCEL")
        else BASE_DIR / "instance"
    )
    DATABASE_PATH = Path(
        os.environ.get("CAMPUSFIX_DB_PATH", str(INSTANCE_DIR / "campusfix.db"))
    )
    UPLOAD_FOLDER = Path(
        os.environ.get("CAMPUSFIX_UPLOAD_FOLDER", str(INSTANCE_DIR / "uploads"))
    )

    MAX_CONTENT_LENGTH = 2 * 1024 * 1024  # 2 MB upload cap
    ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}

    CATEGORIES = [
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
    STATUSES = [
        "Submitted",
        "Assigned",
        "In Progress",
        "Resolved",
        "Rejected",
    ]
    PRIORITIES = ["Low", "Medium", "High"]

    # Easy-to-edit single source of truth for demo departments
    DEPARTMENTS = [
        "Electrical",
        "Maintenance",
        "Housekeeping",
        "IT Support",
        "Administration",
    ]
