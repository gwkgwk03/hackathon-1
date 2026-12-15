"""Unified CampusOne landing hub connecting all three campus problem-solving modules."""

import os
from urllib.error import URLError
from urllib.parse import urljoin
from urllib.request import urlopen

from flask import Blueprint, g, jsonify, render_template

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
