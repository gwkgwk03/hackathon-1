"""Authentication and role-session blueprint."""

from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from database import get_db
from services.validators import clean_text, validate_length

auth_bp = Blueprint("auth", __name__)


@auth_bp.before_app_request
def load_logged_in_user() -> None:
    """Attach the current user row (without exposing password_hash in templates) to g.user."""
    user_id = session.get("user_id")
    if user_id is None:
        g.user = None
        return
    db = get_db()
    user = db.execute(
        "SELECT user_id, name, email, role, department, is_demo FROM users WHERE user_id = ?",
        (user_id,),
    ).fetchone()
    if user is None:
        session.clear()
        g.user = None
    else:
        g.user = user


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """Authenticate an existing user across Student, Faculty, Staff, or Admin roles."""
    if g.user is not None:
        return redirect(url_for("hub.index"))

    error = None
    email_val = ""

    if request.method == "POST":
        email_val = clean_text(request.form.get("email"), 120).lower()
        password = request.form.get("password") or ""

        if not email_val or not password:
            error = "Email and password are both required."
        else:
            db = get_db()
            user = db.execute(
                "SELECT user_id, name, email, password_hash, role, department FROM users WHERE email = ?",
                (email_val,),
            ).fetchone()
            if user is None or not check_password_hash(user["password_hash"], password):
                error = "Invalid email or password."
            else:
                session.clear()
                session["user_id"] = user["user_id"]
                flash(f"Welcome back, {user['name']} ({user['role'].title()}).", "success")
                next_url = request.args.get("next") or request.form.get("next") or ""
                # Only allow local relative redirects
                if next_url.startswith("/") and not next_url.startswith("//"):
                    return redirect(next_url)
                return redirect(url_for("hub.index"))

    return render_template("auth/login.html", error=error, email=email_val)


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    """Optional self-registration restricted strictly to Student or Faculty roles."""
    if g.user is not None:
        return redirect(url_for("hub.index"))

    error = None
    name_val = ""
    email_val = ""
    role_val = "student"

    if request.method == "POST":
        name_val = clean_text(request.form.get("name"), 80)
        email_val = clean_text(request.form.get("email"), 120).lower()
        password = request.form.get("password") or ""
        role_val = clean_text(request.form.get("role"), 20).lower()

        # Server-side enforcement: never allow self-registration as Staff or Admin
        if role_val not in {"student", "faculty"}:
            role_val = "student"

        err_name = validate_length(name_val, "Full name", 2, 80)
        err_email = validate_length(email_val, "Email", 5, 120)
        err_pw = validate_length(password, "Password", 6, 128)

        if err_name or err_email or err_pw:
            error = err_name or err_email or err_pw
        elif "@" not in email_val:
            error = "Please enter a valid email address."
        else:
            db = get_db()
            existing = db.execute(
                "SELECT user_id FROM users WHERE email = ?", (email_val,)
            ).fetchone()
            if existing is not None:
                error = "An account with that email already exists."
            else:
                cur = db.execute(
                    """
                    INSERT INTO users (name, email, password_hash, role, department, is_demo)
                    VALUES (?, ?, ?, ?, NULL, 0)
                    """,
                    (name_val, email_val, generate_password_hash(password), role_val),
                )
                db.commit()
                session.clear()
                session["user_id"] = cur.lastrowid
                flash("Account created successfully.", "success")
                return redirect(url_for("hub.index"))

    return render_template(
        "auth/register.html",
        error=error,
        name=name_val,
        email=email_val,
        role=role_val,
    )


@auth_bp.route("/logout", methods=["POST"])
def logout():
    """Log out the current user via CSRF-protected POST."""
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("hub.index"))
