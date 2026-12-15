"""CampusFix standalone Flask application."""

import os
from datetime import datetime
from pathlib import Path

from flask import (
    Flask,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

from config import Config
from database import close_db, get_db, init_db
from security import (
    generate_csrf_token,
    login_required,
    roles_required,
    save_uploaded_image,
    validate_csrf,
)


def _clean(value: str | None, max_len: int = 500) -> str:
    return (value or "").strip()[:max_len]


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


def _can_view_complaint(complaint) -> bool:
    """Server-side ownership and department visibility check."""
    role = g.user["role"]
    if role == "admin":
        return True
    if role == "staff":
        return (
            complaint["assigned_department"] == g.user["department"]
            or complaint["assigned_staff_id"] == g.user["user_id"]
        )
    return complaint["submitter_id"] == g.user["user_id"]


def _generate_reference_id(db) -> str:
    year = datetime.now().year
    row = db.execute("SELECT COALESCE(MAX(complaint_id), 0) + 1 AS next_num FROM complaints").fetchone()
    return f"CF-{year}-{int(row['next_num']):04d}"


def create_app(test_config: dict | None = None) -> Flask:
    """Create and configure the standalone CampusFix Flask application."""
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    os.makedirs(app.config["INSTANCE_DIR"], exist_ok=True)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    if not app.config.get("TESTING") and not Path(app.config["DATABASE_PATH"]).exists():
        from database.seed import seed_database

        seed_database(Path(app.config["DATABASE_PATH"]))

    app.wsgi_app = PrefixMiddleware(app.wsgi_app, "/campusfix")
    app.teardown_appcontext(close_db)
    app.before_request(validate_csrf)

    @app.before_request
    def load_logged_in_user():
        uid = session.get("user_id")
        if uid is None:
            g.user = None
            return
        user = get_db().execute(
            "SELECT user_id, name, email, role, department, is_demo FROM users WHERE user_id = ?",
            (uid,),
        ).fetchone()
        if user is None:
            session.clear()
            g.user = None
        else:
            g.user = user

    @app.context_processor
    def inject_globals():
        return {"csrf_token": generate_csrf_token}

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if g.user is not None:
            return redirect(url_for("dashboard"))

        error = None
        email_val = ""
        if request.method == "POST":
            email_val = _clean(request.form.get("email"), 120).lower()
            password = request.form.get("password") or ""
            if not email_val or not password:
                error = "Email and password are required."
            else:
                user = get_db().execute(
                    "SELECT user_id, name, email, password_hash, role FROM users WHERE email = ?",
                    (email_val,),
                ).fetchone()
                if user is None or not check_password_hash(user["password_hash"], password):
                    error = "Invalid email or password."
                else:
                    session.clear()
                    session["user_id"] = user["user_id"]
                    flash(f"Logged in as {user['name']}.", "success")
                    next_url = request.args.get("next") or ""
                    if next_url.startswith("/") and not next_url.startswith("//"):
                        prefix = request.script_root
                        if prefix and not next_url.startswith(prefix + "/") and next_url != prefix:
                            next_url = prefix + next_url
                        return redirect(next_url)
                    return redirect(url_for("dashboard"))

        return render_template("login.html", error=error, email=email_val)

    @app.route("/register", methods=["GET", "POST"])
    def register():
        """Optional self-registration strictly limited to Student or Faculty."""
        if g.user is not None:
            return redirect(url_for("dashboard"))

        error = None
        name_val = ""
        email_val = ""
        role_val = "student"

        if request.method == "POST":
            name_val = _clean(request.form.get("name"), 80)
            email_val = _clean(request.form.get("email"), 120).lower()
            password = request.form.get("password") or ""
            role_val = _clean(request.form.get("role"), 20).lower()
            if role_val not in {"student", "faculty"}:
                role_val = "student"

            if len(name_val) < 2:
                error = "Full name must be at least 2 characters."
            elif "@" not in email_val or len(email_val) < 5:
                error = "Enter a valid email address."
            elif len(password) < 6:
                error = "Password must be at least 6 characters."
            else:
                db = get_db()
                if db.execute("SELECT 1 FROM users WHERE email = ?", (email_val,)).fetchone():
                    error = "An account with that email already exists."
                else:
                    cur = db.execute(
                        "INSERT INTO users (name, email, password_hash, role, department, is_demo) VALUES (?, ?, ?, ?, NULL, 0)",
                        (name_val, email_val, generate_password_hash(password), role_val),
                    )
                    db.commit()
                    session.clear()
                    session["user_id"] = cur.lastrowid
                    flash("Account created.", "success")
                    return redirect(url_for("dashboard"))

        return render_template("register.html", error=error, name=name_val, email=email_val, role=role_val)

    @app.route("/logout", methods=["POST"])
    def logout():
        session.clear()
        flash("You have been logged out.", "info")
        return redirect(url_for("login"))

    @app.route("/")
    @login_required
    def dashboard():
        """Role-based landing route protecting all private pages from logged-out users."""
        if g.user["role"] == "admin":
            return redirect(url_for("admin_dashboard"))
        if g.user["role"] == "staff":
            return redirect(url_for("staff_workspace"))

        db = get_db()
        q_ref = _clean(request.args.get("ref"), 40).upper()
        q_status = _clean(request.args.get("status"), 30)

        sql = """
            SELECT c.*, u.name AS staff_name
            FROM complaints c
            LEFT JOIN users u ON c.assigned_staff_id = u.user_id
            WHERE c.submitter_id = ?
        """
        params: list = [g.user["user_id"]]
        if q_ref:
            sql += " AND UPPER(c.reference_id) LIKE ?"
            params.append(f"%{q_ref}%")
        if q_status and q_status in app.config["STATUSES"]:
            sql += " AND c.status = ?"
            params.append(q_status)
        sql += " ORDER BY c.created_at DESC, c.complaint_id DESC"

        complaints = db.execute(sql, params).fetchall()
        return render_template(
            "dashboard.html",
            complaints=complaints,
            statuses=app.config["STATUSES"],
            q_ref=q_ref,
            q_status=q_status,
        )

    @app.route("/submit", methods=["GET", "POST"])
    @roles_required("student", "faculty")
    def submit():
        error = None
        form_data = {"title": "", "description": "", "category": "", "location": ""}

        if request.method == "POST":
            title = _clean(request.form.get("title"), 120)
            description = _clean(request.form.get("description"), 1500)
            category = _clean(request.form.get("category"), 40)
            location = _clean(request.form.get("location"), 120)
            form_data = {"title": title, "description": description, "category": category, "location": location}

            if len(title) < 5:
                error = "Title must be at least 5 characters."
            elif len(description) < 10:
                error = "Description must be at least 10 characters."
            elif len(location) < 2:
                error = "Campus location is required."
            elif category not in app.config["CATEGORIES"]:
                error = "Select a valid category."
            else:
                saved_filename, img_err = save_uploaded_image(request.files.get("image"))
                if img_err:
                    error = img_err
                else:
                    db = get_db()
                    ref_id = _generate_reference_id(db)
                    cur = db.execute(
                        """
                        INSERT INTO complaints (
                            reference_id, submitter_id, title, description, category,
                            location, image_filename, priority, status
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, 'Medium', 'Submitted')
                        """,
                        (ref_id, g.user["user_id"], title, description, category, location, saved_filename),
                    )
                    db.execute(
                        """
                        INSERT INTO complaint_history (complaint_id, actor_id, previous_status, new_status, note)
                        VALUES (?, ?, NULL, 'Submitted', 'Complaint submitted.')
                        """,
                        (cur.lastrowid, g.user["user_id"]),
                    )
                    db.commit()
                    flash(f"Complaint submitted. Reference ID: {ref_id}", "success")
                    return redirect(url_for("complaint_detail", reference_id=ref_id))

        return render_template("submit.html", categories=app.config["CATEGORIES"], error=error, form_data=form_data)

    @app.route("/complaints/<reference_id>")
    @login_required
    def complaint_detail(reference_id: str):
        db = get_db()
        complaint = db.execute(
            """
            SELECT c.*, sub.name AS submitter_name, sub.role AS submitter_role, st.name AS staff_name
            FROM complaints c
            JOIN users sub ON c.submitter_id = sub.user_id
            LEFT JOIN users st ON c.assigned_staff_id = st.user_id
            WHERE c.reference_id = ?
            """,
            (reference_id,),
        ).fetchone()
        if complaint is None:
            abort(404, description="Complaint not found.")
        if not _can_view_complaint(complaint):
            abort(403, description="You do not have permission to view this complaint.")

        history = db.execute(
            """
            SELECT h.*, u.name AS actor_name, u.role AS actor_role
            FROM complaint_history h
            JOIN users u ON h.actor_id = u.user_id
            WHERE h.complaint_id = ?
            ORDER BY h.created_at ASC, h.history_id ASC
            """,
            (complaint["complaint_id"],),
        ).fetchall()

        latest_resolution = None
        for row in reversed(history):
            if row["new_status"] == "Resolved":
                latest_resolution = row
                break

        staff_members = []
        if g.user["role"] == "admin":
            staff_members = db.execute(
                "SELECT user_id, name, department FROM users WHERE role = 'staff' ORDER BY department, name"
            ).fetchall()

        return render_template(
            "detail.html",
            complaint=complaint,
            history=history,
            latest_resolution=latest_resolution,
            departments=app.config["DEPARTMENTS"],
            priorities=app.config["PRIORITIES"],
            statuses=app.config["STATUSES"],
            staff_members=staff_members,
        )

    @app.route("/uploads/<filename>")
    @login_required
    def uploaded_image(filename: str):
        complaint = get_db().execute(
            "SELECT * FROM complaints WHERE image_filename = ?", (filename,)
        ).fetchone()
        if complaint is None:
            abort(404, description="Attachment not found.")
        if not _can_view_complaint(complaint):
            abort(403, description="You do not have permission to view this attachment.")
        return send_from_directory(Path(app.config["UPLOAD_FOLDER"]).resolve(), filename)

    @app.route("/complaints/<reference_id>/confirm", methods=["POST"])
    @roles_required("student", "faculty")
    def confirm_resolution(reference_id: str):
        db = get_db()
        complaint = db.execute("SELECT * FROM complaints WHERE reference_id = ?", (reference_id,)).fetchone()
        if complaint is None:
            abort(404, description="Complaint not found.")
        if complaint["submitter_id"] != g.user["user_id"]:
            abort(403, description="Only the submitter can confirm resolution.")
        if complaint["status"] != "Resolved":
            flash("Resolution confirmation is only available when status is Resolved.", "warning")
            return redirect(url_for("complaint_detail", reference_id=reference_id))

        decision = request.form.get("decision")
        note = _clean(request.form.get("note"), 400)

        if decision == "confirm":
            db.execute(
                "UPDATE complaints SET resolution_confirmed = 1, updated_at = datetime('now') WHERE complaint_id = ?",
                (complaint["complaint_id"],),
            )
            db.execute(
                "INSERT INTO complaint_history (complaint_id, actor_id, previous_status, new_status, note) VALUES (?, ?, 'Resolved', 'Resolved', ?)",
                (complaint["complaint_id"], g.user["user_id"], note or "Submitter confirmed issue is resolved."),
            )
            db.commit()
            flash("Resolution confirmed.", "success")
        elif decision == "reopen":
            db.execute(
                "UPDATE complaints SET status = 'In Progress', resolution_confirmed = 0, updated_at = datetime('now') WHERE complaint_id = ?",
                (complaint["complaint_id"],),
            )
            db.execute(
                "INSERT INTO complaint_history (complaint_id, actor_id, previous_status, new_status, note) VALUES (?, ?, 'Resolved', 'In Progress', ?)",
                (complaint["complaint_id"], g.user["user_id"], note or "Submitter reported issue is still not resolved."),
            )
            db.commit()
            flash("Complaint reopened and returned to In Progress.", "info")
        else:
            flash("Invalid confirmation action.", "danger")

        return redirect(url_for("complaint_detail", reference_id=reference_id))

    @app.route("/staff")
    @roles_required("staff")
    def staff_workspace():
        db = get_db()
        q_status = _clean(request.args.get("status"), 30)
        sql = """
            SELECT c.*, sub.name AS submitter_name
            FROM complaints c
            JOIN users sub ON c.submitter_id = sub.user_id
            WHERE (c.assigned_department = ? OR c.assigned_staff_id = ?)
        """
        params: list = [g.user["department"], g.user["user_id"]]
        if q_status and q_status in app.config["STATUSES"]:
            sql += " AND c.status = ?"
            params.append(q_status)
        sql += " ORDER BY CASE c.priority WHEN 'High' THEN 1 WHEN 'Medium' THEN 2 ELSE 3 END, c.created_at DESC"
        complaints = db.execute(sql, params).fetchall()
        return render_template("staff.html", complaints=complaints, statuses=app.config["STATUSES"], q_status=q_status)

    @app.route("/complaints/<reference_id>/staff-update", methods=["POST"])
    @roles_required("staff")
    def staff_update(reference_id: str):
        db = get_db()
        complaint = db.execute("SELECT * FROM complaints WHERE reference_id = ?", (reference_id,)).fetchone()
        if complaint is None:
            abort(404, description="Complaint not found.")
        if not _can_view_complaint(complaint):
            abort(403, description="You cannot modify complaints outside your department.")

        new_status = _clean(request.form.get("status"), 30)
        work_note = _clean(request.form.get("note"), 500)
        if new_status not in {"In Progress", "Resolved"}:
            flash("Staff can update status only to In Progress or Resolved.", "danger")
            return redirect(url_for("complaint_detail", reference_id=reference_id))
        if len(work_note) < 3:
            flash("Enter a short work or resolution note (at least 3 characters).", "danger")
            return redirect(url_for("complaint_detail", reference_id=reference_id))

        db.execute(
            "UPDATE complaints SET status = ?, resolution_confirmed = 0, updated_at = datetime('now') WHERE complaint_id = ?",
            (new_status, complaint["complaint_id"]),
        )
        db.execute(
            "INSERT INTO complaint_history (complaint_id, actor_id, previous_status, new_status, note) VALUES (?, ?, ?, ?, ?)",
            (complaint["complaint_id"], g.user["user_id"], complaint["status"], new_status, work_note),
        )
        db.commit()
        flash(f"Complaint {reference_id} marked {new_status}.", "success")
        return redirect(url_for("complaint_detail", reference_id=reference_id))

    @app.route("/admin")
    @roles_required("admin")
    def admin_dashboard():
        db = get_db()
        f_status = _clean(request.args.get("status"), 30)
        f_category = _clean(request.args.get("category"), 40)
        f_priority = _clean(request.args.get("priority"), 20)
        f_dept = _clean(request.args.get("department"), 40)

        counts = db.execute(
            """
            SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN status IN ('Submitted', 'Assigned') THEN 1 ELSE 0 END) AS pending,
                SUM(CASE WHEN status = 'In Progress' THEN 1 ELSE 0 END) AS in_progress,
                SUM(CASE WHEN status = 'Resolved' THEN 1 ELSE 0 END) AS resolved
            FROM complaints
            """
        ).fetchone()

        sql = """
            SELECT c.*, sub.name AS submitter_name, st.name AS staff_name
            FROM complaints c
            JOIN users sub ON c.submitter_id = sub.user_id
            LEFT JOIN users st ON c.assigned_staff_id = st.user_id
            WHERE 1=1
        """
        params: list = []
        if f_status in app.config["STATUSES"]:
            sql += " AND c.status = ?"
            params.append(f_status)
        if f_category in app.config["CATEGORIES"]:
            sql += " AND c.category = ?"
            params.append(f_category)
        if f_priority in app.config["PRIORITIES"]:
            sql += " AND c.priority = ?"
            params.append(f_priority)
        if f_dept in app.config["DEPARTMENTS"]:
            sql += " AND c.assigned_department = ?"
            params.append(f_dept)
        sql += " ORDER BY c.created_at DESC, c.complaint_id DESC"

        complaints = db.execute(sql, params).fetchall()
        return render_template(
            "admin.html",
            counts=counts,
            complaints=complaints,
            statuses=app.config["STATUSES"],
            categories=app.config["CATEGORIES"],
            priorities=app.config["PRIORITIES"],
            departments=app.config["DEPARTMENTS"],
            filters={"status": f_status, "category": f_category, "priority": f_priority, "department": f_dept},
        )

    @app.route("/complaints/<reference_id>/admin-update", methods=["POST"])
    @roles_required("admin")
    def admin_update(reference_id: str):
        db = get_db()
        complaint = db.execute("SELECT * FROM complaints WHERE reference_id = ?", (reference_id,)).fetchone()
        if complaint is None:
            abort(404, description="Complaint not found.")

        dept = _clean(request.form.get("assigned_department"), 40)
        raw_staff = _clean(request.form.get("assigned_staff_id"), 20)
        priority = _clean(request.form.get("priority"), 20)
        new_status = _clean(request.form.get("status"), 30)
        note = _clean(request.form.get("note"), 500)

        if dept and dept not in app.config["DEPARTMENTS"]:
            flash("Invalid department.", "danger")
            return redirect(url_for("complaint_detail", reference_id=reference_id))
        if priority not in app.config["PRIORITIES"] or new_status not in app.config["STATUSES"]:
            flash("Invalid priority or status.", "danger")
            return redirect(url_for("complaint_detail", reference_id=reference_id))

        staff_id = None
        if raw_staff:
            try:
                candidate = int(raw_staff)
            except ValueError:
                flash("Invalid staff selection.", "danger")
                return redirect(url_for("complaint_detail", reference_id=reference_id))
            st_row = db.execute(
                "SELECT user_id, department FROM users WHERE user_id = ? AND role = 'staff'", (candidate,)
            ).fetchone()
            if st_row is None:
                flash("Selected staff member not found.", "danger")
                return redirect(url_for("complaint_detail", reference_id=reference_id))
            staff_id = st_row["user_id"]
            if not dept and st_row["department"]:
                dept = st_row["department"]

        if new_status == "Submitted" and (dept or staff_id):
            new_status = "Assigned"

        reset_conf = 0 if new_status != "Resolved" else complaint["resolution_confirmed"]
        db.execute(
            """
            UPDATE complaints
            SET assigned_department = ?, assigned_staff_id = ?, priority = ?,
                status = ?, resolution_confirmed = ?, updated_at = datetime('now')
            WHERE complaint_id = ?
            """,
            (dept or None, staff_id, priority, new_status, reset_conf, complaint["complaint_id"]),
        )
        db.execute(
            """
            INSERT INTO complaint_history (complaint_id, actor_id, previous_status, new_status, note)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                complaint["complaint_id"],
                g.user["user_id"],
                complaint["status"],
                new_status,
                note or f"Updated by Admin (Dept: {dept or 'Unassigned'}, Priority: {priority}).",
            ),
        )
        db.commit()
        flash(f"Complaint {reference_id} updated.", "success")
        return redirect(url_for("complaint_detail", reference_id=reference_id))

    @app.route("/feedback", methods=["POST"])
    def site_feedback():
        """Store visitor/user feedback submitted from the bottom site form."""
        db = get_db()
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS site_feedback (
                feedback_id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL DEFAULT 'Campus User',
                rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
                message TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            )
            """
        )
        default_name = g.user["name"] if g.user else "Campus User"
        name = _clean(request.form.get("name"), 60) or default_name
        message = _clean(request.form.get("message"), 500)
        try:
            rating = max(1, min(5, int(request.form.get("rating", 5))))
        except (TypeError, ValueError):
            rating = 5

        next_path = _clean(request.form.get("next_path"), 200)
        prefix = request.script_root
        target = url_for("dashboard") if g.user else url_for("login")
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

    @app.errorhandler(413)
    def too_large(_err):
        return render_template("error.html", code=413, title="File Too Large", message="Uploaded image exceeds 2 MB."), 413

    @app.errorhandler(500)
    def server_err(_err):
        return render_template("error.html", code=500, title="Server Error", message="Unexpected error."), 500

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=False, host="127.0.0.1", port=5003)
