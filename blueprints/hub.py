"""Unified CampusOne landing hub connecting all three campus problem-solving modules."""

import os
from urllib.error import URLError
from urllib.parse import urljoin
from urllib.request import urlopen

from flask import Blueprint, flash, g, jsonify, redirect, render_template, request, url_for

from database import get_db

hub_bp = Blueprint("hub", __name__)


def _check_bound_service(env_var: str, public_path: str) -> dict:
    """Probe an internal bound service URL at request time without exposing its private URL."""
    bound_url = os.environ.get(env_var, "").strip()
    if not bound_url:
        return {"bound": False, "reachable": None, "public_path": public_path}

    target = urljoin(bound_url.rstrip("/") + "/", "")
    try:
        with urlopen(target, timeout=1.5) as resp:
            return {"bound": True, "reachable": 200 <= resp.status < 400, "public_path": public_path}
    except (URLError, OSError, ValueError):
        return {"bound": True, "reachable": False, "public_path": public_path}


@hub_bp.route("/")
def index():
    """Render the common landing page linking all three campus solutions."""
    db = get_db()
    bus_count = db.execute("SELECT COUNT(*) AS cnt FROM routes WHERE is_active = 1").fetchone()["cnt"]
    stop_count = db.execute("SELECT COUNT(*) AS cnt FROM bus_stops").fetchone()["cnt"]
    skill_count = db.execute("SELECT COUNT(*) AS cnt FROM skill_profiles").fetchone()["cnt"]
    total_complaints = db.execute("SELECT COUNT(*) AS cnt FROM complaints").fetchone()["cnt"]

    my_open_complaints = None
    if g.user is not None:
        if g.user["role"] == "admin":
            my_open_complaints = db.execute(
                "SELECT COUNT(*) AS cnt FROM complaints WHERE status IN ('Submitted', 'Assigned', 'In Progress')"
            ).fetchone()["cnt"]
        elif g.user["role"] == "staff":
            my_open_complaints = db.execute(
                """
                SELECT COUNT(*) AS cnt FROM complaints
                WHERE (assigned_department = ? OR assigned_staff_id = ?)
                  AND status IN ('Assigned', 'In Progress')
                """,
                (g.user["department"], g.user["user_id"]),
            ).fetchone()["cnt"]
        else:
            my_open_complaints = db.execute(
                "SELECT COUNT(*) AS cnt FROM complaints WHERE submitter_id = ? AND status NOT IN ('Resolved', 'Rejected')",
                (g.user["user_id"],),
            ).fetchone()["cnt"]

    service_bindings_active = any(
        os.environ.get(k)
        for k in ("CAMPUSBUS_SERVICE_URL", "SKILL_EXCHANGE_SERVICE_URL", "CAMPUSFIX_SERVICE_URL")
    )

    return render_template(
        "hub/index.html",
        bus_count=bus_count,
        stop_count=stop_count,
        skill_count=skill_count,
        total_complaints=total_complaints,
        my_open_complaints=my_open_complaints,
        service_bindings_active=service_bindings_active,
    )


@hub_bp.route("/services/status")
def services_status():
    """Runtime service-binding check verifying internal connectivity to the three services."""
    return jsonify(
        {
            "campusbus-kerala": _check_bound_service("CAMPUSBUS_SERVICE_URL", "/campusbus-kerala/"),
            "campus-skill-exchange": _check_bound_service(
                "SKILL_EXCHANGE_SERVICE_URL", "/campus-skill-exchange/"
            ),
            "campusfix": _check_bound_service("CAMPUSFIX_SERVICE_URL", "/campusfix/"),
        }
    )


@hub_bp.route("/feedback", methods=["POST"])
def site_feedback():
    """Store general visitor/campus feedback submitted from the bottom site widget."""
    db = get_db()
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS site_feedback (
            feedback_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL DEFAULT 'Campus Visitor',
            module TEXT NOT NULL DEFAULT 'General',
            rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
            message TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        )
        """
    )

    default_name = g.user["name"] if g.user else "Campus Visitor"
    name = (request.form.get("name") or "").strip()[:60] or default_name
    module = (request.form.get("module") or "General").strip()[:40]
    if module not in {"General", "CampusFix", "CampusBus Kerala", "Campus Skill Exchange"}:
        module = "General"

    try:
        rating = int(request.form.get("rating", 5))
    except (TypeError, ValueError):
        rating = 5
    rating = max(1, min(5, rating))

    message = (request.form.get("message") or "").strip()[:500]
    next_path = (request.form.get("next_path") or "").strip()
    target = next_path if next_path.startswith("/") and not next_path.startswith("//") else url_for("hub.index")

    if len(message) < 5:
        flash("Please enter at least 5 characters of feedback.", "warning")
        return redirect(target)

    db.execute(
        "INSERT INTO site_feedback (name, module, rating, message) VALUES (?, ?, ?, ?)",
        (name, module, rating, message),
    )
    db.commit()
    flash("Thank you! Your site feedback has been recorded.", "success")
    return redirect(target)
