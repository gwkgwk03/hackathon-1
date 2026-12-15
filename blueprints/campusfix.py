"""CampusFix blueprint: facility and service complaint reporting, routing, and resolution."""

from datetime import datetime
from pathlib import Path

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    g,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)

from database import get_db
from services.security import login_required, roles_required, save_uploaded_image
from services.validators import clean_text, validate_length

campusfix_bp = Blueprint("campusfix", __name__)


def _user_can_view_complaint(complaint) -> bool:
    """Enforce server-side ownership and department visibility rules."""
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
    """Generate a readable unique complaint reference ID like CF-2026-0001."""
    year = datetime.now().year
    row = db.execute("SELECT COALESCE(MAX(complaint_id), 0) + 1 AS next_num FROM complaints").fetchone()
    next_num = int(row["next_num"])
    return f"CF-{year}-{next_num:04d}"


@campusfix_bp.route("/")
@login_required
def dashboard():
    """Route each role to its dedicated CampusFix view or personal complaint tracker."""
    if g.user["role"] == "admin":
        return redirect(url_for("campusfix.admin_dashboard"))
    if g.user["role"] == "staff":
        return redirect(url_for("campusfix.staff_workspace"))

    db = get_db()
    q_ref = clean_text(request.args.get("ref"), 40).upper()
    q_status = clean_text(request.args.get("status"), 30)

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
    if q_status and q_status in current_app.config["CAMPUSFIX_STATUSES"]:
        sql += " AND c.status = ?"
        params.append(q_status)

    sql += " ORDER BY c.created_at DESC, c.complaint_id DESC"
    complaints = db.execute(sql, params).fetchall()

    return render_template(
        "campusfix/dashboard.html",
        complaints=complaints,
        statuses=current_app.config["CAMPUSFIX_STATUSES"],
        q_ref=q_ref,
        q_status=q_status,
    )


@campusfix_bp.route("/submit", methods=["GET", "POST"])
@roles_required("student", "faculty")
def submit():
    """Allow students and faculty to report a new facility or service complaint."""
    categories = current_app.config["CAMPUSFIX_CATEGORIES"]
    error = None
    form_data = {"title": "", "description": "", "category": "", "location": ""}

    if request.method == "POST":
        title = clean_text(request.form.get("title"), 120)
        description = clean_text(request.form.get("description"), 1500)
        category = clean_text(request.form.get("category"), 40)
        location = clean_text(request.form.get("location"), 120)
        form_data = {
            "title": title,
            "description": description,
            "category": category,
            "location": location,
        }

        err_title = validate_length(title, "Title", 5, 120)
        err_desc = validate_length(description, "Description", 10, 1500)
        err_loc = validate_length(location, "Campus location", 2, 120)

        if err_title or err_desc or err_loc:
            error = err_title or err_desc or err_loc
        elif category not in categories:
            error = "Please select a valid complaint category."
        else:
            image_file = request.files.get("image")
            saved_filename, img_err = save_uploaded_image(image_file)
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
                complaint_id = cur.lastrowid
                db.execute(
                    """
                    INSERT INTO complaint_history (complaint_id, actor_id, previous_status, new_status, note)
                    VALUES (?, ?, NULL, 'Submitted', 'Complaint submitted.')
                    """,
                    (complaint_id, g.user["user_id"]),
                )
                db.commit()
                flash(f"Complaint submitted successfully. Reference ID: {ref_id}", "success")
                return redirect(url_for("campusfix.detail", reference_id=ref_id))

    return render_template(
        "campusfix/submit.html",
        categories=categories,
        error=error,
        form_data=form_data,
    )


@campusfix_bp.route("/complaints/<reference_id>")
@login_required
def detail(reference_id: str):
    """Show complaint details and immutable status history after server-side permission checks."""
    db = get_db()
    complaint = db.execute(
        """
        SELECT c.*, sub.name AS submitter_name, sub.role AS submitter_role,
               st.name AS staff_name
        FROM complaints c
        JOIN users sub ON c.submitter_id = sub.user_id
        LEFT JOIN users st ON c.assigned_staff_id = st.user_id
        WHERE c.reference_id = ?
        """,
        (reference_id,),
    ).fetchone()

    if complaint is None:
        abort(404, description="Complaint not found.")
    if not _user_can_view_complaint(complaint):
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
        "campusfix/detail.html",
        complaint=complaint,
        history=history,
        latest_resolution=latest_resolution,
        departments=current_app.config["CAMPUSFIX_DEPARTMENTS"],
        priorities=current_app.config["CAMPUSFIX_PRIORITIES"],
        statuses=current_app.config["CAMPUSFIX_STATUSES"],
        staff_members=staff_members,
    )


@campusfix_bp.route("/uploads/<filename>")
@login_required
def uploaded_image(filename: str):
    """Serve complaint attachment only to users authorized to view that complaint."""
    db = get_db()
    complaint = db.execute(
        "SELECT * FROM complaints WHERE image_filename = ?",
        (filename,),
    ).fetchone()
    if complaint is None:
        abort(404, description="Attachment not found.")
    if not _user_can_view_complaint(complaint):
        abort(403, description="You do not have permission to access this attachment.")

    upload_dir = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    return send_from_directory(upload_dir, filename)


@campusfix_bp.route("/complaints/<reference_id>/confirm", methods=["POST"])
@roles_required("student", "faculty")
def confirm_resolution(reference_id: str):
    """Allow the original submitter to confirm resolution or reopen to In Progress."""
    db = get_db()
    complaint = db.execute(
        "SELECT * FROM complaints WHERE reference_id = ?", (reference_id,)
    ).fetchone()

    if complaint is None:
        abort(404, description="Complaint not found.")
    if complaint["submitter_id"] != g.user["user_id"]:
        abort(403, description="Only the complaint submitter can confirm resolution.")
    if complaint["status"] != "Resolved":
        flash("Resolution confirmation is only available when the complaint status is Resolved.", "warning")
        return redirect(url_for("campusfix.detail", reference_id=reference_id))

    decision = request.form.get("decision")
    note = clean_text(request.form.get("note"), 400)

    if decision == "confirm":
        db.execute(
            """
            UPDATE complaints
            SET resolution_confirmed = 1, updated_at = datetime('now')
            WHERE complaint_id = ?
            """,
            (complaint["complaint_id"],),
        )
        db.execute(
            """
            INSERT INTO complaint_history (complaint_id, actor_id, previous_status, new_status, note)
            VALUES (?, ?, 'Resolved', 'Resolved', ?)
            """,
            (
                complaint["complaint_id"],
                g.user["user_id"],
                note or "Submitter confirmed that the issue is resolved.",
            ),
        )
        db.commit()
        flash("Thank you. Resolution confirmed.", "success")
    elif decision == "reopen":
        db.execute(
            """
            UPDATE complaints
            SET status = 'In Progress', resolution_confirmed = 0, updated_at = datetime('now')
            WHERE complaint_id = ?
            """,
            (complaint["complaint_id"],),
        )
        db.execute(
            """
            INSERT INTO complaint_history (complaint_id, actor_id, previous_status, new_status, note)
            VALUES (?, ?, 'Resolved', 'In Progress', ?)
            """,
            (
                complaint["complaint_id"],
                g.user["user_id"],
                note or "Submitter reported that the issue is still not resolved.",
            ),
        )
        db.commit()
        flash("Complaint returned to In Progress for further work.", "info")
    else:
        flash("Invalid confirmation option.", "danger")

    return redirect(url_for("campusfix.detail", reference_id=reference_id))


@campusfix_bp.route("/staff")
@roles_required("staff")
def staff_workspace():
    """Department-scoped workspace for maintenance/IT/campus staff."""
    db = get_db()
    q_status = clean_text(request.args.get("status"), 30)

    sql = """
        SELECT c.*, sub.name AS submitter_name
        FROM complaints c
        JOIN users sub ON c.submitter_id = sub.user_id
        WHERE (c.assigned_department = ? OR c.assigned_staff_id = ?)
    """
    params: list = [g.user["department"], g.user["user_id"]]

    if q_status and q_status in current_app.config["CAMPUSFIX_STATUSES"]:
        sql += " AND c.status = ?"
        params.append(q_status)

    sql += " ORDER BY CASE c.priority WHEN 'High' THEN 1 WHEN 'Medium' THEN 2 ELSE 3 END, c.created_at DESC"
    complaints = db.execute(sql, params).fetchall()

    return render_template(
        "campusfix/staff.html",
        complaints=complaints,
        statuses=current_app.config["CAMPUSFIX_STATUSES"],
        q_status=q_status,
    )


@campusfix_bp.route("/complaints/<reference_id>/staff-update", methods=["POST"])
@roles_required("staff")
def staff_update(reference_id: str):
    """Allow assigned/department staff to update status to In Progress or Resolved."""
    db = get_db()
    complaint = db.execute(
        "SELECT * FROM complaints WHERE reference_id = ?", (reference_id,)
    ).fetchone()

    if complaint is None:
        abort(404, description="Complaint not found.")
    if not _user_can_view_complaint(complaint):
        abort(403, description="You cannot modify complaints outside your department.")

    new_status = clean_text(request.form.get("status"), 30)
    work_note = clean_text(request.form.get("note"), 500)

    if new_status not in {"In Progress", "Resolved"}:
        flash("Staff can only update status to In Progress or Resolved.", "danger")
        return redirect(url_for("campusfix.detail", reference_id=reference_id))

    if len(work_note) < 3:
        flash("Please provide a short work or resolution note (at least 3 characters).", "danger")
        return redirect(url_for("campusfix.detail", reference_id=reference_id))

    db.execute(
        """
        UPDATE complaints
        SET status = ?, resolution_confirmed = 0, updated_at = datetime('now')
        WHERE complaint_id = ?
        """,
        (new_status, complaint["complaint_id"]),
    )
    db.execute(
        """
        INSERT INTO complaint_history (complaint_id, actor_id, previous_status, new_status, note)
        VALUES (?, ?, ?, ?, ?)
        """,
        (complaint["complaint_id"], g.user["user_id"], complaint["status"], new_status, work_note),
    )
    db.commit()
    flash(f"Complaint {reference_id} updated to {new_status}.", "success")
    return redirect(url_for("campusfix.detail", reference_id=reference_id))


@campusfix_bp.route("/admin")
@roles_required("admin")
def admin_dashboard():
    """Full complaint overview with filters and summary counters for administrators."""
    db = get_db()
    f_status = clean_text(request.args.get("status"), 30)
    f_category = clean_text(request.args.get("category"), 40)
    f_priority = clean_text(request.args.get("priority"), 20)
    f_dept = clean_text(request.args.get("department"), 40)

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

    if f_status in current_app.config["CAMPUSFIX_STATUSES"]:
        sql += " AND c.status = ?"
        params.append(f_status)
    if f_category in current_app.config["CAMPUSFIX_CATEGORIES"]:
        sql += " AND c.category = ?"
        params.append(f_category)
    if f_priority in current_app.config["CAMPUSFIX_PRIORITIES"]:
        sql += " AND c.priority = ?"
        params.append(f_priority)
    if f_dept in current_app.config["CAMPUSFIX_DEPARTMENTS"]:
        sql += " AND c.assigned_department = ?"
        params.append(f_dept)

    sql += " ORDER BY c.created_at DESC, c.complaint_id DESC"
    complaints = db.execute(sql, params).fetchall()

    return render_template(
        "campusfix/admin.html",
        counts=counts,
        complaints=complaints,
        statuses=current_app.config["CAMPUSFIX_STATUSES"],
        categories=current_app.config["CAMPUSFIX_CATEGORIES"],
        priorities=current_app.config["CAMPUSFIX_PRIORITIES"],
        departments=current_app.config["CAMPUSFIX_DEPARTMENTS"],
        filters={
            "status": f_status,
            "category": f_category,
            "priority": f_priority,
            "department": f_dept,
        },
    )


@campusfix_bp.route("/complaints/<reference_id>/admin-update", methods=["POST"])
@roles_required("admin")
def admin_update(reference_id: str):
    """Allow Admin to assign department/staff, change priority, and update status."""
    db = get_db()
    complaint = db.execute(
        "SELECT * FROM complaints WHERE reference_id = ?", (reference_id,)
    ).fetchone()
    if complaint is None:
        abort(404, description="Complaint not found.")

    department = clean_text(request.form.get("assigned_department"), 40)
    raw_staff_id = clean_text(request.form.get("assigned_staff_id"), 20)
    priority = clean_text(request.form.get("priority"), 20)
    new_status = clean_text(request.form.get("status"), 30)
    note = clean_text(request.form.get("note"), 500)

    if department and department not in current_app.config["CAMPUSFIX_DEPARTMENTS"]:
        flash("Invalid department selected.", "danger")
        return redirect(url_for("campusfix.detail", reference_id=reference_id))
    if priority not in current_app.config["CAMPUSFIX_PRIORITIES"]:
        flash("Invalid priority selected.", "danger")
        return redirect(url_for("campusfix.detail", reference_id=reference_id))
    if new_status not in current_app.config["CAMPUSFIX_STATUSES"]:
        flash("Invalid status selected.", "danger")
        return redirect(url_for("campusfix.detail", reference_id=reference_id))

    staff_id = None
    if raw_staff_id:
        try:
            candidate = int(raw_staff_id)
        except ValueError:
            flash("Invalid staff member.", "danger")
            return redirect(url_for("campusfix.detail", reference_id=reference_id))
        staff_row = db.execute(
            "SELECT user_id, department FROM users WHERE user_id = ? AND role = 'staff'",
            (candidate,),
        ).fetchone()
        if staff_row is None:
            flash("Selected staff user does not exist.", "danger")
            return redirect(url_for("campusfix.detail", reference_id=reference_id))
        staff_id = staff_row["user_id"]
        if not department and staff_row["department"]:
            department = staff_row["department"]

    # Automatically move Submitted -> Assigned if department/staff assigned without manual status change
    if new_status == "Submitted" and (department or staff_id):
        new_status = "Assigned"

    reset_confirmed = 0 if new_status != "Resolved" else complaint["resolution_confirmed"]

    db.execute(
        """
        UPDATE complaints
        SET assigned_department = ?, assigned_staff_id = ?, priority = ?,
            status = ?, resolution_confirmed = ?, updated_at = datetime('now')
        WHERE complaint_id = ?
        """,
        (
            department or None,
            staff_id,
            priority,
            new_status,
            reset_confirmed,
            complaint["complaint_id"],
        ),
    )

    history_note = note or f"Updated by Admin (Department: {department or 'Unassigned'}, Priority: {priority})."
    db.execute(
        """
        INSERT INTO complaint_history (complaint_id, actor_id, previous_status, new_status, note)
        VALUES (?, ?, ?, ?, ?)
        """,
        (complaint["complaint_id"], g.user["user_id"], complaint["status"], new_status, history_note),
    )
    db.commit()
    flash(f"Complaint {reference_id} updated.", "success")
    return redirect(url_for("campusfix.detail", reference_id=reference_id))
