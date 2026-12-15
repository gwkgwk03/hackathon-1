"""Campus Skill Exchange standalone Flask prototype."""

import hmac
import json
import os
import secrets
from pathlib import Path

from flask import (
    Flask,
    abort,
    flash,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from config import Config
from database import close_db, get_db, init_db
from services.skill_helper import (
    SKILL_SYNONYMS,
    default_session_plan,
    explain_peer_match,
    parse_json_tags,
    parse_tag_list,
    suggest_skills_from_text,
)


def _clean(val: str | None, max_len: int = 300) -> str:
    return (val or "").strip()[:max_len]


class PrefixMiddleware:
    """Mount Flask under a URL prefix when routed via Vercel rewrites."""

    def __init__(self, wsgi_app, prefix: str):
        self.wsgi_app = wsgi_app
        self.prefix = prefix.rstrip("/")

    def __call__(self, environ, start_response):
        path = environ.get("PATH_INFO", "")
        if self.prefix and (path == self.prefix or path.startswith(self.prefix + "/")):
            environ["SCRIPT_NAME"] = self.prefix
            environ["PATH_INFO"] = path[len(self.prefix) :] or "/"
        return self.wsgi_app(environ, start_response)


def _generate_csrf_token() -> str:
    token = session.get("_csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["_csrf_token"] = token
    return token


def _validate_csrf() -> None:
    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        expected = session.get("_csrf_token", "")
        submitted = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token") or ""
        if not expected or not submitted or not hmac.compare_digest(expected, submitted):
            abort(400, description="Invalid or missing CSRF token.")


def _hydrate(row, current_profile=None) -> dict:
    can_teach = parse_json_tags(row["can_teach_json"])
    want_learn = parse_json_tags(row["want_to_learn_json"])
    match_info = None
    if current_profile is not None and row["profile_id"] != current_profile["profile_id"]:
        match_info = explain_peer_match(
            learner_wants=parse_json_tags(current_profile["want_to_learn_json"]),
            learner_availability=current_profile["broad_availability"],
            learner_format=current_profile["preferred_format"],
            peer_can_teach=can_teach,
            peer_availability=row["broad_availability"],
            peer_format=row["preferred_format"],
            peer_label=row["display_name"],
        )
    return {
        "profile_id": row["profile_id"],
        "display_name": row["display_name"],
        "year_group": row["year_group"],
        "can_teach": can_teach,
        "want_to_learn": want_learn,
        "experience_notes": row["experience_notes"] or "",
        "broad_availability": row["broad_availability"],
        "preferred_format": row["preferred_format"],
        "intro": row["intro"] or "",
        "is_demo": bool(row["is_demo"]),
        "match_info": match_info,
    }


def create_app(test_config: dict | None = None) -> Flask:
    """Create and configure the standalone Campus Skill Exchange Flask app."""
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    os.makedirs(app.config["INSTANCE_DIR"], exist_ok=True)
    if not app.config.get("TESTING") and not Path(app.config["DATABASE_PATH"]).exists():
        from database.seed import seed_database

        seed_database(Path(app.config["DATABASE_PATH"]))

    app.wsgi_app = PrefixMiddleware(app.wsgi_app, "/campus-skill-exchange")
    app.teardown_appcontext(close_db)
    app.before_request(_validate_csrf)

    @app.before_request
    def load_active_profile():
        """Attach active student profile from session (defaulting to first demo profile if none selected)."""
        db = get_db()
        pid = session.get("active_profile_id")
        profile = None
        if pid is not None:
            profile = db.execute("SELECT * FROM profiles WHERE profile_id = ?", (pid,)).fetchone()
        if profile is None:
            profile = db.execute("SELECT * FROM profiles ORDER BY profile_id ASC LIMIT 1").fetchone()
            if profile is not None:
                session["active_profile_id"] = profile["profile_id"]
        g.current_profile = profile
        g.all_profiles = db.execute(
            "SELECT profile_id, display_name, year_group, is_demo FROM profiles ORDER BY is_demo ASC, profile_id ASC"
        ).fetchall()

    @app.context_processor
    def inject_globals():
        return {"csrf_token": _generate_csrf_token}

    @app.route("/")
    def explore():
        """Explore screen: service intro, search/filters, peer cards, and empty states."""
        db = get_db()
        q_skill = _clean(request.args.get("skill"), 60)
        q_avail = _clean(request.args.get("availability"), 40)
        q_year = _clean(request.args.get("year_group"), 30)
        q_format = _clean(request.args.get("format"), 50)

        rows = db.execute("SELECT * FROM profiles ORDER BY is_demo ASC, profile_id ASC").fetchall()
        listings = []
        q_skill_l = q_skill.lower()

        for row in rows:
            item = _hydrate(row, g.current_profile)
            if q_year and item["year_group"] != q_year:
                continue
            if q_avail and item["broad_availability"] != q_avail:
                continue
            if q_format and item["preferred_format"] != q_format:
                continue
            if q_skill_l:
                haystack = " ".join(item["can_teach"] + item["want_to_learn"] + [item["intro"]]).lower()
                if q_skill_l not in haystack:
                    continue
            listings.append(item)

        if g.current_profile is not None:
            listings.sort(
                key=lambda p: (
                    0 if (p["match_info"] and p["match_info"]["is_match"]) else 1,
                    -(p["match_info"]["tie_score"] if p["match_info"] else 0),
                    p["profile_id"],
                )
            )

        return render_template(
            "explore.html",
            listings=listings,
            year_groups=app.config["YEAR_GROUPS"],
            availabilities=app.config["AVAILABILITIES"],
            formats=app.config["FORMATS"],
            filters={
                "skill": q_skill,
                "availability": q_avail,
                "year_group": q_year,
                "format": q_format,
            },
        )

    @app.route("/switch-profile", methods=["POST"])
    def switch_profile():
        """Switch the active student profile in session for quick demo walkthroughs."""
        pid = request.form.get("profile_id", type=int)
        if pid:
            row = get_db().execute("SELECT profile_id, display_name FROM profiles WHERE profile_id = ?", (pid,)).fetchone()
            if row:
                session["active_profile_id"] = row["profile_id"]
                flash(f"Viewing as {row['display_name']}.", "info")
        return redirect(request.referrer or url_for("explore"))

    @app.route("/suggest", methods=["POST"])
    def suggest():
        """Deterministic rule-based local tag suggester endpoint (not generative AI)."""
        payload = request.get_json(silent=True) or {}
        text = _clean(payload.get("text") or request.form.get("text"), 400)
        return jsonify(suggest_skills_from_text(text))

    @app.route("/profile", methods=["GET", "POST"])
    def profile_editor():
        """Create a new student profile or edit the active profile."""
        db = get_db()
        mode = request.args.get("mode", "edit")
        target = None if mode == "new" else g.current_profile
        error = None

        if request.method == "POST":
            action_mode = request.form.get("action_mode", "save")
            display_name = _clean(request.form.get("display_name"), 60)
            year_group = _clean(request.form.get("year_group"), 30)
            can_teach = parse_tag_list(_clean(request.form.get("can_teach"), 300))
            want_learn = parse_tag_list(_clean(request.form.get("want_to_learn"), 300))
            experience_notes = _clean(request.form.get("experience_notes"), 200)
            broad_availability = _clean(request.form.get("broad_availability"), 50)
            preferred_format = _clean(request.form.get("preferred_format"), 50)
            intro = _clean(request.form.get("intro"), 400)

            if len(display_name) < 2:
                error = "Display name must be at least 2 characters."
            elif year_group not in app.config["YEAR_GROUPS"]:
                error = "Select a valid year group."
            elif broad_availability not in app.config["AVAILABILITIES"]:
                error = "Select a valid broad availability."
            elif preferred_format not in app.config["FORMATS"]:
                error = "Select a valid preferred format."
            elif not can_teach and not want_learn:
                error = "Add at least one skill under Can teach or Want to learn."
            else:
                if action_mode == "new" or g.current_profile is None:
                    cur = db.execute(
                        """
                        INSERT INTO profiles (
                            display_name, year_group, can_teach_json, want_to_learn_json,
                            experience_notes, broad_availability, preferred_format, intro, is_demo
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0)
                        """,
                        (
                            display_name,
                            year_group,
                            json.dumps(can_teach),
                            json.dumps(want_learn),
                            experience_notes,
                            broad_availability,
                            preferred_format,
                            intro,
                        ),
                    )
                    db.commit()
                    session["active_profile_id"] = cur.lastrowid
                    flash("New student profile created!", "success")
                else:
                    db.execute(
                        """
                        UPDATE profiles
                        SET display_name = ?, year_group = ?, can_teach_json = ?, want_to_learn_json = ?,
                            experience_notes = ?, broad_availability = ?, preferred_format = ?, intro = ?,
                            updated_at = datetime('now')
                        WHERE profile_id = ?
                        """,
                        (
                            display_name,
                            year_group,
                            json.dumps(can_teach),
                            json.dumps(want_learn),
                            experience_notes,
                            broad_availability,
                            preferred_format,
                            intro,
                            g.current_profile["profile_id"],
                        ),
                    )
                    db.commit()
                    flash("Profile updated.", "success")
                return redirect(url_for("explore"))

        form_data = {
            "display_name": target["display_name"] if target else "",
            "year_group": target["year_group"] if target else "1st Year",
            "can_teach": ", ".join(parse_json_tags(target["can_teach_json"])) if target else "",
            "want_to_learn": ", ".join(parse_json_tags(target["want_to_learn_json"])) if target else "",
            "experience_notes": target["experience_notes"] if target else "",
            "broad_availability": target["broad_availability"] if target else "Wednesday Afternoons",
            "preferred_format": target["preferred_format"] if target else "Campus Library (Public Area)",
            "intro": target["intro"] if target else "",
        }

        return render_template(
            "profile.html",
            form_data=form_data,
            mode=mode,
            known_skills=list(SKILL_SYNONYMS.keys()),
            year_groups=app.config["YEAR_GROUPS"],
            availabilities=app.config["AVAILABILITIES"],
            formats=app.config["FORMATS"],
            error=error,
        )

    @app.route("/matches/<int:profile_id>")
    def match_details(profile_id: int):
        """Show match details, plain-language explanation, request form, and safety report control."""
        db = get_db()
        row = db.execute("SELECT * FROM profiles WHERE profile_id = ?", (profile_id,)).fetchone()
        if row is None:
            abort(404, description="Peer profile not found.")
        peer = _hydrate(row, g.current_profile)
        return render_template("match_details.html", peer=peer)

    @app.route("/request/<int:profile_id>", methods=["POST"])
    def send_request(profile_id: int):
        """Send a learning request without needing to offer a skill in return."""
        if g.current_profile is None:
            flash("Create a profile first before sending a request.", "warning")
            return redirect(url_for("profile_editor", mode="new"))

        db = get_db()
        peer = db.execute("SELECT * FROM profiles WHERE profile_id = ?", (profile_id,)).fetchone()
        if peer is None:
            abort(404, description="Peer profile not found.")
        if peer["profile_id"] == g.current_profile["profile_id"]:
            flash("Switch or create your own profile to request help from another peer.", "warning")
            return redirect(url_for("match_details", profile_id=profile_id))

        requested_skill = _clean(request.form.get("requested_skill"), 80)
        offered_skill = _clean(request.form.get("offered_skill"), 80)
        message = _clean(request.form.get("message"), 400)

        if not requested_skill:
            flash("Please specify which skill you want help learning.", "danger")
            return redirect(url_for("match_details", profile_id=profile_id))

        match_info = explain_peer_match(
            learner_wants=parse_json_tags(g.current_profile["want_to_learn_json"]),
            learner_availability=g.current_profile["broad_availability"],
            learner_format=g.current_profile["preferred_format"],
            peer_can_teach=parse_json_tags(peer["can_teach_json"]),
            peer_availability=peer["broad_availability"],
            peer_format=peer["preferred_format"],
            peer_label=peer["display_name"],
        )

        cur = db.execute(
            """
            INSERT INTO learning_requests (
                learner_profile_id, peer_profile_id, requested_skill, offered_skill,
                message, match_reason, status
            )
            VALUES (?, ?, ?, ?, ?, ?, 'Requested')
            """,
            (
                g.current_profile["profile_id"],
                profile_id,
                requested_skill,
                offered_skill,
                message,
                match_info["explanation"],
            ),
        )
        req_id = cur.lastrowid

        plan = default_session_plan(requested_skill, peer["preferred_format"])
        db.execute(
            """
            INSERT INTO session_plans (request_id, goal, steps_json, materials, meeting_setting)
            VALUES (?, ?, ?, ?, ?)
            """,
            (req_id, plan["goal"], json.dumps(plan["steps"]), plan["materials"], plan["meeting_setting"]),
        )
        db.commit()
        flash("Learning request sent! Review and edit your suggested first-session outline.", "success")
        return redirect(url_for("session_planner", req_id=req_id))

    @app.route("/sessions")
    def my_sessions():
        """Show upcoming and past learning requests, statuses, next actions, and feedback."""
        if g.current_profile is None:
            return render_template("my_sessions.html", upcoming=[], past=[])

        db = get_db()
        pid = g.current_profile["profile_id"]
        rows = db.execute(
            """
            SELECT lr.*, lp.display_name AS learner_name, pp.display_name AS peer_name,
                   sf.did_happen, sf.improvement_note
            FROM learning_requests lr
            JOIN profiles lp ON lr.learner_profile_id = lp.profile_id
            JOIN profiles pp ON lr.peer_profile_id = pp.profile_id
            LEFT JOIN session_feedback sf ON sf.request_id = lr.request_id
            WHERE lr.learner_profile_id = ? OR lr.peer_profile_id = ?
            ORDER BY lr.updated_at DESC, lr.request_id DESC
            """,
            (pid, pid),
        ).fetchall()

        upcoming = [r for r in rows if r["status"] in ("Requested", "Accepted")]
        past = [r for r in rows if r["status"] in ("Completed", "Cancelled")]
        return render_template("my_sessions.html", upcoming=upcoming, past=past)

    @app.route("/sessions/<int:req_id>/status", methods=["POST"])
    def update_status(req_id: int):
        """Update request status (Requested, Accepted, Completed, Cancelled)."""
        db = get_db()
        req = db.execute("SELECT * FROM learning_requests WHERE request_id = ?", (req_id,)).fetchone()
        if req is None:
            abort(404, description="Request not found.")
        if g.current_profile is None or g.current_profile["profile_id"] not in (
            req["learner_profile_id"],
            req["peer_profile_id"],
        ):
            abort(403, description="You can only update your own session requests.")

        new_status = _clean(request.form.get("status"), 20)
        if new_status not in app.config["REQUEST_STATUSES"]:
            flash("Invalid status.", "danger")
            return redirect(url_for("my_sessions"))

        db.execute(
            "UPDATE learning_requests SET status = ?, updated_at = datetime('now') WHERE request_id = ?",
            (new_status, req_id),
        )
        db.commit()
        flash(f"Request status updated to {new_status}.", "success")
        return redirect(url_for("my_sessions"))

    @app.route("/sessions/<int:req_id>/plan", methods=["GET", "POST"])
    def session_planner(req_id: int):
        """Review and edit the suggested first-session outline."""
        db = get_db()
        req = db.execute(
            """
            SELECT lr.*, lp.display_name AS learner_name, pp.display_name AS peer_name
            FROM learning_requests lr
            JOIN profiles lp ON lr.learner_profile_id = lp.profile_id
            JOIN profiles pp ON lr.peer_profile_id = pp.profile_id
            WHERE lr.request_id = ?
            """,
            (req_id,),
        ).fetchone()
        if req is None:
            abort(404, description="Session request not found.")
        if g.current_profile is None or g.current_profile["profile_id"] not in (
            req["learner_profile_id"],
            req["peer_profile_id"],
        ):
            abort(403, description="Access denied to this session outline.")

        plan = db.execute("SELECT * FROM session_plans WHERE request_id = ?", (req_id,)).fetchone()

        if request.method == "POST":
            goal = _clean(request.form.get("goal"), 250)
            steps = [
                s
                for s in [
                    _clean(request.form.get("step1"), 250),
                    _clean(request.form.get("step2"), 250),
                    _clean(request.form.get("step3"), 250),
                ]
                if s
            ]
            materials = _clean(request.form.get("materials"), 250)
            setting = _clean(request.form.get("meeting_setting"), 160) or "Campus Library (Public Area) or Online"

            if len(goal) < 5 or not steps:
                flash("Provide a session goal and at least one step.", "danger")
            else:
                db.execute(
                    """
                    UPDATE session_plans
                    SET goal = ?, steps_json = ?, materials = ?, meeting_setting = ?, updated_at = datetime('now')
                    WHERE request_id = ?
                    """,
                    (goal, json.dumps(steps), materials, setting, req_id),
                )
                db.commit()
                flash("Session outline saved.", "success")
                return redirect(url_for("my_sessions"))

        steps_list = parse_json_tags(plan["steps_json"]) if plan else []
        while len(steps_list) < 3:
            steps_list.append("")

        return render_template("session_planner.html", req=req, plan=plan, steps=steps_list)

    @app.route("/sessions/<int:req_id>/feedback", methods=["POST"])
    def submit_feedback(req_id: int):
        """Record whether a session happened and what could improve (reflection only)."""
        db = get_db()
        req = db.execute("SELECT * FROM learning_requests WHERE request_id = ?", (req_id,)).fetchone()
        if req is None:
            abort(404, description="Session request not found.")
        if g.current_profile is None or g.current_profile["profile_id"] not in (
            req["learner_profile_id"],
            req["peer_profile_id"],
        ):
            abort(403, description="Only session participants can record feedback.")

        did_happen = 1 if request.form.get("did_happen") == "1" else 0
        note = _clean(request.form.get("improvement_note"), 400)

        existing = db.execute("SELECT feedback_id FROM session_feedback WHERE request_id = ?", (req_id,)).fetchone()
        if existing:
            db.execute(
                "UPDATE session_feedback SET did_happen = ?, improvement_note = ? WHERE request_id = ?",
                (did_happen, note, req_id),
            )
        else:
            db.execute(
                "INSERT INTO session_feedback (request_id, did_happen, improvement_note) VALUES (?, ?, ?)",
                (req_id, did_happen, note),
            )
        db.commit()
        flash("Feedback recorded. Thank you!", "success")
        return redirect(url_for("my_sessions"))

    @app.route("/report/<int:profile_id>", methods=["POST"])
    def report_concern(profile_id: int):
        """Prototype-only concern control (stores locally; sends no external messages)."""
        db = get_db()
        if db.execute("SELECT 1 FROM profiles WHERE profile_id = ?", (profile_id,)).fetchone() is None:
            abort(404, description="Profile not found.")
        reason = _clean(request.form.get("reason"), 400)
        if len(reason) < 5:
            flash("Please enter at least 5 characters describing your concern.", "danger")
            return redirect(url_for("match_details", profile_id=profile_id))

        db.execute("INSERT INTO concern_reports (target_profile_id, reason) VALUES (?, ?)", (profile_id, reason))
        db.commit()
        flash("Concern recorded locally in this prototype. No external message was sent.", "info")
        return redirect(url_for("match_details", profile_id=profile_id))

    @app.route("/feedback", methods=["POST"])
    def site_feedback():
        """Store general site feedback submitted from the bottom widget."""
        db = get_db()
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS site_feedback (
                feedback_id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL DEFAULT 'Student',
                rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
                message TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            )
            """
        )
        default_name = g.current_profile["display_name"] if g.current_profile else "Student"
        name = _clean(request.form.get("name"), 60) or default_name
        message = _clean(request.form.get("message"), 500)
        try:
            rating = max(1, min(5, int(request.form.get("rating", 5))))
        except (TypeError, ValueError):
            rating = 5

        next_path = _clean(request.form.get("next_path"), 200)
        prefix = request.script_root
        target = url_for("explore")
        if next_path.startswith("/") and not next_path.startswith("//"):
            target = (prefix + next_path) if (prefix and not next_path.startswith(prefix + "/") and next_path != prefix) else next_path

        if len(message) < 5:
            flash("Please enter at least 5 characters of feedback.", "warning")
            return redirect(target)

        db.execute("INSERT INTO site_feedback (name, rating, message) VALUES (?, ?, ?)", (name, rating, message))
        db.commit()
        flash("Thank you! Your feedback has been saved.", "success")
        return redirect(target)

    @app.errorhandler(400)
    def bad_request(err):
        return render_template("error.html", code=400, title="Bad Request", message=str(err.description)), 400

    @app.errorhandler(403)
    def forbidden(err):
        return render_template("error.html", code=403, title="Access Denied", message=str(err.description)), 403

    @app.errorhandler(404)
    def not_found(_err):
        return render_template("error.html", code=404, title="Not Found", message="Page not found."), 404

    @app.errorhandler(500)
    def server_error(_err):
        return render_template("error.html", code=500, title="Server Error", message="Unexpected error."), 500

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=False, host="127.0.0.1", port=5002)
