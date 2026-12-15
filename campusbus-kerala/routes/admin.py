"""Administrator authentication and bus/route/schedule management blueprint."""

from datetime import date
from functools import wraps

from flask import Blueprint, abort, current_app, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from models.db import clean_text, get_db, is_valid_hhmm, parse_optional_float

admin_bp = Blueprint("admin", __name__)


def admin_required(view):
    """Require an authenticated administrator session."""

    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            flash("Please log in as Administrator to manage bus routes.", "warning")
            return redirect(url_for("admin.login", next=request.path))
        if g.user["role"] != "admin":
            abort(403, description="Administrator permission required.")
        return view(*args, **kwargs)

    return wrapped


@admin_bp.before_app_request
def load_user() -> None:
    """Load current user from session."""
    uid = session.get("user_id")
    if uid is None:
        g.user = None
        return
    user = get_db().execute(
        "SELECT user_id, name, email, role FROM users WHERE user_id = ?", (uid,)
    ).fetchone()
    if user is None:
        session.clear()
        g.user = None
    else:
        g.user = user


@admin_bp.route("/admin/login", methods=["GET", "POST"])
def login():
    """Admin login page."""
    if g.user is not None and g.user["role"] == "admin":
        return redirect(url_for("admin.dashboard"))

    error = None
    email_val = ""
    if request.method == "POST":
        email_val = clean_text(request.form.get("email"), 120).lower()
        password = request.form.get("password") or ""
        user = get_db().execute(
            "SELECT * FROM users WHERE email = ?", (email_val,)
        ).fetchone()
        if user is None or not check_password_hash(user["password_hash"], password):
            error = "Invalid email or password."
        elif user["role"] != "admin":
            error = "This login is for Administrators only."
        else:
            session.clear()
            session["user_id"] = user["user_id"]
            flash(f"Welcome, {user['name']}.", "success")
            return redirect(url_for("admin.dashboard"))

    return render_template("login.html", error=error, email=email_val)


@admin_bp.route("/admin/logout", methods=["POST"])
def logout():
    """Log out administrator."""
    session.clear()
    flash("Signed out of Admin.", "info")
    return redirect(url_for("public.index"))


@admin_bp.route("/admin", methods=["GET", "POST"])
@admin_required
def dashboard():
    """Admin dashboard to manage bus stops, buses, routes, timings, and verification."""
    db = get_db()

    if request.method == "POST":
        action = request.form.get("action")

        if action == "add_stop":
            stop_name = clean_text(request.form.get("stop_name"), 80)
            district = clean_text(request.form.get("district"), 60) or "Thiruvananthapuram"
            lat, lat_ok = parse_optional_float(request.form.get("latitude"), -90.0, 90.0)
            lng, lng_ok = parse_optional_float(request.form.get("longitude"), -180.0, 180.0)

            if len(stop_name) < 2:
                flash("Stop name must be at least 2 characters.", "danger")
            elif not lat_ok or not lng_ok or ((lat is None) != (lng is None)):
                flash("Provide both valid latitude & longitude, or leave both blank.", "danger")
            elif db.execute("SELECT 1 FROM bus_stops WHERE LOWER(stop_name) = LOWER(?)", (stop_name,)).fetchone():
                flash("That bus stop already exists.", "warning")
            else:
                db.execute(
                    "INSERT INTO bus_stops (stop_name, district, latitude, longitude) VALUES (?, ?, ?, ?)",
                    (stop_name, district, lat, lng),
                )
                db.commit()
                flash(f"Bus stop '{stop_name}' added.", "success")

        elif action == "add_bus":
            operator_id = request.form.get("operator_id", type=int)
            bus_name = clean_text(request.form.get("bus_name"), 80)
            bus_category = clean_text(request.form.get("bus_category"), 30)
            reg_no = clean_text(request.form.get("registration_number"), 30)

            if len(bus_name) < 2:
                flash("Bus name must be at least 2 characters.", "danger")
            elif bus_category not in current_app.config["BUS_CATEGORIES"]:
                flash("Select a valid bus category.", "danger")
            elif not operator_id or not db.execute("SELECT 1 FROM operators WHERE operator_id = ?", (operator_id,)).fetchone():
                flash("Select a valid operator.", "danger")
            else:
                db.execute(
                    "INSERT INTO buses (operator_id, registration_number, bus_name, bus_category, active_status) VALUES (?, ?, ?, ?, 1)",
                    (operator_id, reg_no or None, bus_name, bus_category),
                )
                db.commit()
                flash(f"Bus '{bus_name}' added.", "success")

        elif action == "add_route":
            bus_id = request.form.get("bus_id", type=int)
            route_name = clean_text(request.form.get("route_name"), 100)
            source = clean_text(request.form.get("source"), 80)
            destination = clean_text(request.form.get("destination"), 80)
            description = clean_text(request.form.get("route_description"), 300)
            ver_status = clean_text(request.form.get("verification_status"), 40)

            if len(route_name) < 3 or len(source) < 2 or len(destination) < 2:
                flash("Route name, source, and destination are required.", "danger")
            elif source.lower() == destination.lower():
                flash("Source and destination cannot be identical.", "danger")
            elif ver_status not in current_app.config["VERIFICATION_STATUSES"]:
                flash("Invalid verification status.", "danger")
            elif not bus_id or not db.execute("SELECT 1 FROM buses WHERE bus_id = ?", (bus_id,)).fetchone():
                flash("Select a valid bus.", "danger")
            else:
                db.execute(
                    """
                    INSERT INTO routes (bus_id, route_name, source, destination, route_description, verification_status, is_active, is_demo)
                    VALUES (?, ?, ?, ?, ?, ?, 1, 0)
                    """,
                    (bus_id, route_name, source, destination, description, ver_status),
                )
                db.commit()
                flash(f"Route '{route_name}' added.", "success")

        elif action == "add_schedule":
            route_id = request.form.get("route_id", type=int)
            stop_id = request.form.get("stop_id", type=int)
            stop_order = request.form.get("stop_order", type=int)
            dep_time = clean_text(request.form.get("departure_time"), 10)
            arr_time = clean_text(request.form.get("arrival_time"), 10)
            service_day = clean_text(request.form.get("service_day"), 20)
            data_source_id = request.form.get("data_source_id", type=int)
            verified_date = clean_text(request.form.get("last_verified_date"), 20) or date.today().isoformat()

            if not route_id or not stop_id or not stop_order or stop_order < 1:
                flash("Choose a valid route, stop, and positive stop order.", "danger")
            elif not is_valid_hhmm(dep_time):
                flash("Departure time must use 24-hour HH:MM format.", "danger")
            elif arr_time and not is_valid_hhmm(arr_time):
                flash("Arrival time must use 24-hour HH:MM format.", "danger")
            elif service_day not in current_app.config["SERVICE_DAYS"]:
                flash("Select a valid service day.", "danger")
            elif not data_source_id:
                flash("Select a data source.", "danger")
            else:
                if not db.execute("SELECT 1 FROM route_stops WHERE route_id = ? AND stop_order = ?", (route_id, stop_order)).fetchone():
                    db.execute(
                        "INSERT INTO route_stops (route_id, stop_id, stop_order) VALUES (?, ?, ?)",
                        (route_id, stop_id, stop_order),
                    )
                db.execute(
                    """
                    INSERT INTO bus_schedules (
                        route_id, stop_id, departure_time, arrival_time,
                        service_day, last_verified_date, data_source_id
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (route_id, stop_id, dep_time, arr_time or None, service_day, verified_date, data_source_id),
                )
                db.commit()
                flash("Schedule timing added to route.", "success")

        elif action == "update_route_status":
            route_id = request.form.get("route_id", type=int)
            ver_status = clean_text(request.form.get("verification_status"), 40)
            is_active = 1 if request.form.get("is_active") == "1" else 0
            if route_id and ver_status in current_app.config["VERIFICATION_STATUSES"]:
                db.execute(
                    "UPDATE routes SET verification_status = ?, is_active = ? WHERE route_id = ?",
                    (ver_status, is_active, route_id),
                )
                db.execute(
                    "UPDATE bus_schedules SET last_verified_date = ? WHERE route_id = ?",
                    (date.today().isoformat(), route_id),
                )
                db.commit()
                flash("Route verification and active status updated.", "success")

        return redirect(url_for("admin.dashboard"))

    operators = db.execute("SELECT * FROM operators ORDER BY operator_name").fetchall()
    buses = db.execute(
        "SELECT b.*, o.operator_name FROM buses b JOIN operators o ON b.operator_id = o.operator_id ORDER BY b.bus_name"
    ).fetchall()
    stops = db.execute("SELECT * FROM bus_stops ORDER BY stop_name").fetchall()
    data_sources = db.execute("SELECT * FROM data_sources ORDER BY source_name").fetchall()
    routes = db.execute(
        """
        SELECT r.*, b.bus_name, b.bus_category, o.operator_name
        FROM routes r
        JOIN buses b ON r.bus_id = b.bus_id
        JOIN operators o ON b.operator_id = o.operator_id
        ORDER BY r.route_id DESC
        """
    ).fetchall()
    reports = db.execute(
        """
        SELECT cr.*, r.route_name
        FROM community_reports cr
        JOIN routes r ON cr.route_id = r.route_id
        ORDER BY cr.created_at DESC
        LIMIT 10
        """
    ).fetchall()

    return render_template(
        "admin_dashboard.html",
        operators=operators,
        buses=buses,
        stops=stops,
        data_sources=data_sources,
        routes=routes,
        reports=reports,
        categories=current_app.config["BUS_CATEGORIES"],
        service_days=current_app.config["SERVICE_DAYS"],
        verification_statuses=current_app.config["VERIFICATION_STATUSES"],
        today_str=date.today().isoformat(),
    )
