"""Unified CampusOne landing hub connecting all three campus problem-solving modules."""

from flask import Blueprint, g, render_template

from database import get_db

hub_bp = Blueprint("hub", __name__)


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

    return render_template(
        "hub/index.html",
        bus_count=bus_count,
        stop_count=stop_count,
        skill_count=skill_count,
        total_complaints=total_complaints,
        my_open_complaints=my_open_complaints,
    )
