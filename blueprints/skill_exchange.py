"""Campus Skill Exchange blueprint: free peer learning, rule-based helper, and explainable matching."""

import json

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)

from database import get_db
from services.security import login_required
from services.skill_helper import (
    SKILL_SYNONYMS,
    explain_peer_match,
    parse_json_tags,
    parse_tag_list,
    suggest_default_session_plan,
    suggest_skills_from_text,
)
from services.validators import clean_text, validate_length

skill_bp = Blueprint("skill_exchange", __name__)


def _hydrate_profile(row, my_profile=None) -> dict:
    """Convert SQLite skill_profiles row into a safe display dict without exposing PII."""
    can_teach = parse_json_tags(row["can_teach_json"])
    want_to_learn = parse_json_tags(row["want_to_learn_json"])

    match_info = None
    if my_profile is not None and row["user_id"] != my_profile["user_id"]:
        match_info = explain_peer_match(
            learner_wants=parse_json_tags(my_profile["want_to_learn_json"]),
            learner_availability=my_profile["broad_availability"],
            learner_format=my_profile["preferred_format"],
            peer_can_teach=can_teach,
            peer_availability=row["broad_availability"],
            peer_format=row["preferred_format"],
        )

    return {
        "profile_id": row["profile_id"],
        "user_id": row["user_id"],
        "display_name": row["display_name"],
        "year_group": row["year_group"],
        "can_teach": can_teach,
        "want_to_learn": want_to_learn,
        "experience_notes": row["experience_notes"] or "",
        "broad_availability": row["broad_availability"],
        "preferred_format": row["preferred_format"],
        "intro": row["intro"] or "",
        "is_demo": bool(row["is_demo"]),
        "match_info": match_info,
    }


@skill_bp.route("/")
def explore():
    """Browse and filter peer skill listings with optional explainable match hints."""
    db = get_db()
    q_skill = clean_text(request.args.get("skill"), 60)
    q_avail = clean_text(request.args.get("availability"), 40)
    q_year = clean_text(request.args.get("year_group"), 30)
    q_format = clean_text(request.args.get("format"), 40)

    my_profile = None
    if g.user is not None:
        my_profile = db.execute(
            "SELECT * FROM skill_profiles WHERE user_id = ?", (g.user["user_id"],)
        ).fetchone()

    rows = db.execute(
        "SELECT * FROM skill_profiles ORDER BY is_demo ASC, updated_at DESC, profile_id ASC"
    ).fetchall()

    listings = []
    q_skill_l = q_skill.lower()

    for row in rows:
        item = _hydrate_profile(row, my_profile)
        if q_year and item["year_group"] != q_year:
            continue
        if q_avail and item["broad_availability"] != q_avail:
            continue
        if q_format and item["preferred_format"] != q_format:
            continue
        if q_skill_l:
            combined = " ".join(item["can_teach"] + item["want_to_learn"] + [item["intro"]]).lower()
            if q_skill_l not in combined:
                continue
        listings.append(item)

    # Gently surface rule-based matches first if user has a profile (without ranking worth)
    if my_profile is not None:
        listings.sort(
            key=lambda p: (
                0 if (p["match_info"] and p["match_info"]["is_match"]) else 1,
                -(p["match_info"]["tie_breaker_score"] if p["match_info"] else 0),
                p["profile_id"],
            )
        )

    return render_template(
        "skills/explore.html",
        listings=listings,
        my_profile=my_profile,
        year_groups=current_app.config["SKILL_YEAR_GROUPS"],
        availabilities=current_app.config["SKILL_AVAILABILITIES"],
        formats=current_app.config["SKILL_FORMATS"],
        filters={
            "skill": q_skill,
            "availability": q_avail,
            "year_group": q_year,
            "format": q_format,
        },
    )


@skill_bp.route("/suggest", methods=["POST"])
@login_required
def suggest_tags():
    """Deterministic rule-based local tag suggester endpoint (no generative AI)."""
    payload = request.get_json(silent=True) or {}
    text = clean_text(payload.get("text") or request.form.get("text"), 400)
    suggestions = suggest_skills_from_text(text)
    return jsonify(suggestions)


@skill_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    """Create or edit the user's Skill Exchange profile."""
    db = get_db()
    existing = db.execute(
        "SELECT * FROM skill_profiles WHERE user_id = ?", (g.user["user_id"],)
    ).fetchone()

    error = None

    if request.method == "POST":
        display_name = clean_text(request.form.get("display_name"), 60)
        year_group = clean_text(request.form.get("year_group"), 30)
        can_teach_raw = clean_text(request.form.get("can_teach"), 300)
        want_learn_raw = clean_text(request.form.get("want_to_learn"), 300)
        experience_notes = clean_text(request.form.get("experience_notes"), 200)
        broad_availability = clean_text(request.form.get("broad_availability"), 50)
        preferred_format = clean_text(request.form.get("preferred_format"), 40)
        intro = clean_text(request.form.get("intro"), 400)

        err_name = validate_length(display_name, "Display name", 2, 60)
        if err_name:
            error = err_name
        elif year_group not in current_app.config["SKILL_YEAR_GROUPS"]:
            error = "Select a valid year group."
        elif broad_availability not in current_app.config["SKILL_AVAILABILITIES"]:
            error = "Select a valid broad availability."
        elif preferred_format not in current_app.config["SKILL_FORMATS"]:
            error = "Select a valid preferred format."
        else:
            can_teach = parse_tag_list(can_teach_raw)
            want_to_learn = parse_tag_list(want_learn_raw)
            if not can_teach and not want_to_learn:
                error = "Add at least one skill under Can teach or Want to learn."
            else:
                if existing is None:
                    db.execute(
                        """
                        INSERT INTO skill_profiles (
                            user_id, display_name, year_group, can_teach_json, want_to_learn_json,
                            experience_notes, broad_availability, preferred_format, intro, is_demo
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
                        """,
                        (
                            g.user["user_id"],
                            display_name,
                            year_group,
                            json.dumps(can_teach),
                            json.dumps(want_to_learn),
                            experience_notes,
                            broad_availability,
                            preferred_format,
                            intro,
                        ),
                    )
                else:
                    db.execute(
                        """
                        UPDATE skill_profiles
                        SET display_name = ?, year_group = ?, can_teach_json = ?, want_to_learn_json = ?,
                            experience_notes = ?, broad_availability = ?, preferred_format = ?, intro = ?,
                            updated_at = datetime('now')
                        WHERE user_id = ?
                        """,
                        (
                            display_name,
                            year_group,
                            json.dumps(can_teach),
                            json.dumps(want_to_learn),
                            experience_notes,
                            broad_availability,
                            preferred_format,
                            intro,
                            g.user["user_id"],
                        ),
                    )
                db.commit()
                flash("Your Skill Exchange profile has been saved.", "success")
                return redirect(url_for("skill_exchange.explore"))

    form_profile = {
        "display_name": existing["display_name"] if existing else g.user["name"].split()[0],
        "year_group": existing["year_group"] if existing else "2nd Year",
        "can_teach": ", ".join(parse_json_tags(existing["can_teach_json"])) if existing else "",
        "want_to_learn": ", ".join(parse_json_tags(existing["want_to_learn_json"])) if existing else "",
        "experience_notes": existing["experience_notes"] if existing else "",
        "broad_availability": existing["broad_availability"] if existing else "Weekday Evenings",
        "preferred_format": existing["preferred_format"] if existing else "Campus Library",
        "intro": existing["intro"] if existing else "",
    }

    return render_template(
        "skills/profile.html",
        form_profile=form_profile,
        known_skills=list(SKILL_SYNONYMS.keys()),
        year_groups=current_app.config["SKILL_YEAR_GROUPS"],
        availabilities=current_app.config["SKILL_AVAILABILITIES"],
        formats=current_app.config["SKILL_FORMATS"],
        error=error,
    )


@skill_bp.route("/matches/<int:profile_id>")
def match_detail(profile_id: int):
    """Show peer profile details, explainable match reasons, and learning request form."""
    db = get_db()
    row = db.execute(
        "SELECT * FROM skill_profiles WHERE profile_id = ?", (profile_id,)
    ).fetchone()
    if row is None:
        abort(404, description="Skill profile not found.")

    my_profile = None
    if g.user is not None:
        my_profile = db.execute(
            "SELECT * FROM skill_profiles WHERE user_id = ?", (g.user["user_id"],)
        ).fetchone()

    peer = _hydrate_profile(row, my_profile)
    return render_template(
        "skills/match_detail.html",
        peer=peer,
        my_profile=my_profile,
    )


@skill_bp.route("/request/<int:profile_id>", methods=["POST"])
@login_required
def send_request(profile_id: int):
    """Send a free learning request (offering a skill in return is strictly optional)."""
    db = get_db()
    mentor_row = db.execute(
        "SELECT * FROM skill_profiles WHERE profile_id = ?", (profile_id,)
    ).fetchone()
    if mentor_row is None:
        abort(404, description="Peer profile not found.")
    if mentor_row["user_id"] == g.user["user_id"]:
        flash("You cannot send a learning request to your own profile.", "warning")
        return redirect(url_for("skill_exchange.match_detail", profile_id=profile_id))

    requested_skill = clean_text(request.form.get("requested_skill"), 80)
    offered_skill = clean_text(request.form.get("offered_skill"), 80)
    message = clean_text(request.form.get("message"), 400)

    if not requested_skill:
        flash("Please choose or enter which skill you want help with.", "danger")
        return redirect(url_for("skill_exchange.match_detail", profile_id=profile_id))

    my_profile = db.execute(
        "SELECT * FROM skill_profiles WHERE user_id = ?", (g.user["user_id"],)
    ).fetchone()

    match_reason = f"Requested {requested_skill} from {mentor_row['display_name']}."
    if my_profile is not None:
        info = explain_peer_match(
            learner_wants=parse_json_tags(my_profile["want_to_learn_json"]),
            learner_availability=my_profile["broad_availability"],
            learner_format=my_profile["preferred_format"],
            peer_can_teach=parse_json_tags(mentor_row["can_teach_json"]),
            peer_availability=mentor_row["broad_availability"],
            peer_format=mentor_row["preferred_format"],
        )
        match_reason = info["explanation"]

    cur = db.execute(
        """
        INSERT INTO skill_requests (
            requester_id, mentor_profile_id, requested_skill, offered_skill,
            message, match_reason, status
        )
        VALUES (?, ?, ?, ?, ?, ?, 'Requested')
        """,
        (g.user["user_id"], profile_id, requested_skill, offered_skill, message, match_reason),
    )
    req_id = cur.lastrowid

    # Auto-create an editable suggested session plan right away
    default_plan = suggest_default_session_plan(requested_skill, mentor_row["preferred_format"])
    db.execute(
        """
        INSERT INTO session_plans (request_id, goal, steps_json, materials, proposed_place)
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            req_id,
            default_plan["goal"],
            json.dumps(default_plan["steps"]),
            default_plan["materials"],
            default_plan["proposed_place"],
        ),
    )
    db.commit()
    flash("Learning request sent! Review or customize your suggested first-session outline below.", "success")
    return redirect(url_for("skill_exchange.session_plan", req_id=req_id))


@skill_bp.route("/sessions")
@login_required
def sessions():
    """List outgoing and incoming skill-exchange requests with status and next actions."""
    db = get_db()
    my_profile = db.execute(
        "SELECT profile_id FROM skill_profiles WHERE user_id = ?", (g.user["user_id"],)
    ).fetchone()
    my_profile_id = my_profile["profile_id"] if my_profile else -1

    rows = db.execute(
        """
        SELECT sr.*, sp.display_name AS mentor_name, sp.user_id AS mentor_user_id,
               sp.preferred_format, sp.broad_availability,
               u.name AS requester_name,
               sf.feedback_id AS my_feedback_id
        FROM skill_requests sr
        JOIN skill_profiles sp ON sr.mentor_profile_id = sp.profile_id
        JOIN users u ON sr.requester_id = u.user_id
        LEFT JOIN session_feedback sf ON sf.request_id = sr.request_id AND sf.author_id = ?
        WHERE sr.requester_id = ? OR sr.mentor_profile_id = ?
        ORDER BY sr.updated_at DESC, sr.request_id DESC
        """,
        (g.user["user_id"], g.user["user_id"], my_profile_id),
    ).fetchall()

    return render_template("skills/sessions.html", requests=rows)


@skill_bp.route("/sessions/<int:req_id>/status", methods=["POST"])
@login_required
def update_request_status(req_id: int):
    """Allow participants to Accept, Complete, or Cancel a session request."""
    db = get_db()
    req_row = db.execute(
        """
        SELECT sr.*, sp.user_id AS mentor_user_id
        FROM skill_requests sr
        JOIN skill_profiles sp ON sr.mentor_profile_id = sp.profile_id
        WHERE sr.request_id = ?
        """,
        (req_id,),
    ).fetchone()
    if req_row is None:
        abort(404, description="Session request not found.")

    is_requester = req_row["requester_id"] == g.user["user_id"]
    is_mentor = req_row["mentor_user_id"] == g.user["user_id"]
    if not (is_requester or is_mentor):
        abort(403, description="You are not a participant in this learning session.")

    new_status = clean_text(request.form.get("status"), 20)
    if new_status not in current_app.config["SKILL_REQUEST_STATUSES"]:
        flash("Invalid session status.", "danger")
        return redirect(url_for("skill_exchange.sessions"))

    if new_status == "Accepted" and not is_mentor:
        abort(403, description="Only the peer offering help can mark a request Accepted.")

    db.execute(
        "UPDATE skill_requests SET status = ?, updated_at = datetime('now') WHERE request_id = ?",
        (new_status, req_id),
    )
    db.commit()
    flash(f"Session status updated to {new_status}.", "success")
    return redirect(url_for("skill_exchange.sessions"))


@skill_bp.route("/sessions/<int:req_id>/plan", methods=["GET", "POST"])
@login_required
def session_plan(req_id: int):
    """View and edit a first-session outline (goal, steps, materials, safe campus/online place)."""
    db = get_db()
    req_row = db.execute(
        """
        SELECT sr.*, sp.display_name AS mentor_name, sp.user_id AS mentor_user_id, sp.preferred_format
        FROM skill_requests sr
        JOIN skill_profiles sp ON sr.mentor_profile_id = sp.profile_id
        WHERE sr.request_id = ?
        """,
        (req_id,),
    ).fetchone()
    if req_row is None:
        abort(404, description="Session request not found.")

    if req_row["requester_id"] != g.user["user_id"] and req_row["mentor_user_id"] != g.user["user_id"]:
        abort(403, description="You do not have access to this session plan.")

    plan = db.execute(
        "SELECT * FROM session_plans WHERE request_id = ?", (req_id,)
    ).fetchone()

    if request.method == "POST":
        goal = clean_text(request.form.get("goal"), 250)
        step1 = clean_text(request.form.get("step1"), 250)
        step2 = clean_text(request.form.get("step2"), 250)
        step3 = clean_text(request.form.get("step3"), 250)
        materials = clean_text(request.form.get("materials"), 250)
        proposed_place = clean_text(request.form.get("proposed_place"), 150)

        steps = [s for s in [step1, step2, step3] if s]
        if validate_length(goal, "Session goal", 5, 250):
            flash("Please provide a session goal (at least 5 characters).", "danger")
        elif not steps:
            flash("Include at least one session step.", "danger")
        else:
            db.execute(
                """
                UPDATE session_plans
                SET goal = ?, steps_json = ?, materials = ?, proposed_place = ?, updated_at = datetime('now')
                WHERE request_id = ?
                """,
                (goal, json.dumps(steps), materials, proposed_place or "Campus Library or Online", req_id),
            )
            db.commit()
            flash("Session outline saved.", "success")
            return redirect(url_for("skill_exchange.sessions"))

    steps_list = parse_json_tags(plan["steps_json"]) if plan else []
    while len(steps_list) < 3:
        steps_list.append("")

    return render_template(
        "skills/session_plan.html",
        req=req_row,
        plan=plan,
        steps=steps_list,
    )


@skill_bp.route("/sessions/<int:req_id>/feedback", methods=["POST"])
@login_required
def submit_feedback(req_id: int):
    """Record whether a completed session happened and optional reflection notes."""
    db = get_db()
    req_row = db.execute(
        """
        SELECT sr.*, sp.user_id AS mentor_user_id
        FROM skill_requests sr
        JOIN skill_profiles sp ON sr.mentor_profile_id = sp.profile_id
        WHERE sr.request_id = ?
        """,
        (req_id,),
    ).fetchone()
    if req_row is None:
        abort(404, description="Session request not found.")
    if req_row["requester_id"] != g.user["user_id"] and req_row["mentor_user_id"] != g.user["user_id"]:
        abort(403, description="Only session participants can leave feedback.")

    did_happen = 1 if request.form.get("did_happen") == "1" else 0
    note = clean_text(request.form.get("improvement_note"), 400)

    existing = db.execute(
        "SELECT feedback_id FROM session_feedback WHERE request_id = ? AND author_id = ?",
        (req_id, g.user["user_id"]),
    ).fetchone()
    if existing:
        db.execute(
            "UPDATE session_feedback SET did_happen = ?, improvement_note = ? WHERE feedback_id = ?",
            (did_happen, note, existing["feedback_id"]),
        )
    else:
        db.execute(
            """
            INSERT INTO session_feedback (request_id, author_id, did_happen, improvement_note)
            VALUES (?, ?, ?, ?)
            """,
            (req_id, g.user["user_id"], did_happen, note),
        )
    db.commit()
    flash("Feedback saved. Thank you for reflecting on the session.", "success")
    return redirect(url_for("skill_exchange.sessions"))


@skill_bp.route("/report/<int:profile_id>", methods=["POST"])
@login_required
def report_concern(profile_id: int):
    """Prototype-only concern logging (does not send external messages)."""
    db = get_db()
    row = db.execute(
        "SELECT profile_id FROM skill_profiles WHERE profile_id = ?", (profile_id,)
    ).fetchone()
    if row is None:
        abort(404, description="Profile not found.")

    reason = clean_text(request.form.get("reason"), 400)
    err = validate_length(reason, "Concern description", 5, 400)
    if err:
        flash(err, "danger")
        return redirect(url_for("skill_exchange.match_detail", profile_id=profile_id))

    db.execute(
        "INSERT INTO concern_reports (reporter_id, target_profile_id, reason) VALUES (?, ?, ?)",
        (g.user["user_id"], profile_id, reason),
    )
    db.commit()
    flash("Concern recorded locally in this prototype. No external message was sent.", "info")
    return redirect(url_for("skill_exchange.match_detail", profile_id=profile_id))
