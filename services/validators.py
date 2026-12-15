"""Shared input validation utilities across modules."""

import re
from datetime import datetime


TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def clean_text(value: str | None, max_len: int = 500) -> str:
    """Strip whitespace and normalize line endings."""
    if not value:
        return ""
    return value.strip()[:max_len]


def validate_length(value: str, field_name: str, min_len: int, max_len: int) -> str | None:
    """Return an error string if length is out of bounds, else None."""
    length = len(value.strip())
    if length < min_len:
        return f"{field_name} must be at least {min_len} characters."
    if length > max_len:
        return f"{field_name} cannot exceed {max_len} characters."
    return None


def parse_optional_float(raw: str | None, min_val: float, max_val: float) -> tuple[float | None, bool]:
    """Parse optional coordinate string; returns (value_or_none, is_valid)."""
    if raw is None or raw.strip() == "":
        return None, True
    try:
        val = float(raw.strip())
    except ValueError:
        return None, False
    if val < min_val or val > max_val:
        return None, False
    return val, True


def is_valid_hhmm(value: str) -> bool:
    """Return True if value matches 24-hour HH:MM format."""
    return bool(TIME_RE.match(value.strip()))


def compute_duration_label(dep: str | None, arr: str | None) -> str | None:
    """Return human-readable duration only when both HH:MM values are valid."""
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
