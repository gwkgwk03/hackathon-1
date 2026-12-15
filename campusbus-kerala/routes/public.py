"""Public commuter routes: homepage search, results, route details, interactive map, about."""

from datetime import date, datetime

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for

from models.db import clean_text, compute_duration, get_db, is_valid_hhmm

public_bp = Blueprint("public", __name__)


def _service_day_for_date(date_str: str) -> str:
    """Map YYYY-MM-DD date string to Weekday, Saturday, or Sunday."""
    if not date_str:
        return "Weekday"
    try:
        dt = datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        return "Weekday"
    if dt.weekday() == 5:
        return "Saturday"
    if dt.weekday() == 6:
        return "Sunday"
    return "Weekday"


@public_bp.route("/")
def index():
    """CampusBus Kerala homepage with prominent search interface."""
    db = get_db()
    stops = [r["stop_name"] for r in db.execute("SELECT stop_name FROM bus_stops ORDER BY stop_name").fetchall()]
    featured = db.execute(
        """
        SELECT r.*, b.bus_name, b.bus_category, o.operator_name
        FROM routes r
        JOIN buses b ON r.bus_id = b.bus_id
        JOIN operators o ON b.operator_id = o.operator_id
        WHERE r.is_active = 1 AND b.active_status = 1
        ORDER BY r.route_id ASC
        LIMIT 6
        """
    ).fetchall()

    return render_template(
        "index.html",
        stops=stops,
        categories=current_app.config["BUS_CATEGORIES"],
        featured_routes=featured,
        today_str=date.today().isoformat(),
    )


@public_bp.route("/results")
def results():
    """Search bus routes across KSRTC, Private, and College operators including intermediate stops."""
    db = get_db()
    origin = clean_text(request.args.get("origin"), 80)
    destination = clean_text(request.args.get("destination"), 80)
    travel_date = clean_text(request.args.get("travel_date"), 20)
    arrival_time = clean_text(request.args.get("arrival_time"), 10)
    category = clean_text(request.args.get("category"), 30)

    day_type = _service_day_for_date(travel_date)
    all_stops = [r["stop_name"] for r in db.execute("SELECT stop_name FROM bus_stops ORDER BY stop_name").fetchall()]

    routes = db.execute(
        """
        SELECT r.*, b.bus_name, b.bus_category, b.registration_number,
               o.operator_name, o.operator_type
        FROM routes r
        JOIN buses b ON r.bus_id = b.bus_id
        JOIN operators o ON b.operator_id = o.operator_id
        WHERE r.is_active = 1 AND b.active_status = 1
        ORDER BY r.route_id ASC
        """
    ).fetchall()

    matched = []
    origin_l = origin.lower()
    dest_l = destination.lower()

    for route in routes:
        if category and category in current_app.config["BUS_CATEGORIES"] and route["bus_category"] != category:
            continue

        stops = db.execute(
            """
            SELECT rs.stop_order, bs.stop_id, bs.stop_name
            FROM route_stops rs
            JOIN bus_stops bs ON rs.stop_id = bs.stop_id
            WHERE rs.route_id = ?
            ORDER BY rs.stop_order ASC
            """,
            (route["route_id"],),
        ).fetchall()
        if not stops:
            continue

        origin_idx = None
        dest_idx = None

        if origin_l:
            for idx, st in enumerate(stops):
                if origin_l in st["stop_name"].lower():
                    origin_idx = idx
                    break
            if origin_idx is None:
                continue
        else:
            origin_idx = 0

        if dest_l:
            for idx in range(origin_idx + 1, len(stops)):
                if dest_l in stops[idx]["stop_name"].lower():
                    dest_idx = idx
                    break
            if dest_idx is None:
                continue
        else:
            dest_idx = len(stops) - 1

        boarding = stops[origin_idx]
        alighting = stops[dest_idx]

        dep_sched = db.execute(
            """
            SELECT sch.*, ds.source_name
            FROM bus_schedules sch
            JOIN data_sources ds ON sch.data_source_id = ds.data_source_id
            WHERE sch.route_id = ? AND sch.stop_id = ? AND sch.service_day IN ('Daily', ?)
            ORDER BY sch.departure_time ASC
            LIMIT 1
            """,
            (route["route_id"], boarding["stop_id"], day_type),
        ).fetchone()

        arr_sched = db.execute(
            """
            SELECT sch.*
            FROM bus_schedules sch
            WHERE sch.route_id = ? AND sch.stop_id = ? AND sch.service_day IN ('Daily', ?)
            ORDER BY sch.departure_time ASC
            LIMIT 1
            """,
            (route["route_id"], alighting["stop_id"], day_type),
        ).fetchone()

        if dep_sched is None:
            continue

        dep_time = dep_sched["departure_time"]
        arr_time = (
            arr_sched["arrival_time"]
            if (arr_sched and arr_sched["arrival_time"])
            else (arr_sched["departure_time"] if arr_sched else None)
        )

        if arrival_time and is_valid_hhmm(arrival_time) and arr_time and is_valid_hhmm(arr_time):
            if arr_time > arrival_time:
                continue

        matched.append(
            {
                "route": route,
                "boarding_stop": boarding["stop_name"],
                "alighting_stop": alighting["stop_name"],
                "intermediate_stops": [s["stop_name"] for s in stops[origin_idx : dest_idx + 1]],
                "departure_time": dep_time,
                "arrival_time": arr_time,
                "duration": compute_duration(dep_time, arr_time),
                "source_name": dep_sched["source_name"],
                "last_verified_date": dep_sched["last_verified_date"],
                "service_day": dep_sched["service_day"],
            }
        )

    matched.sort(key=lambda x: x["departure_time"])

    return render_template(
        "results.html",
        results=matched,
        stops=all_stops,
        categories=current_app.config["BUS_CATEGORIES"],
        filters={
            "origin": origin,
            "destination": destination,
            "travel_date": travel_date or date.today().isoformat(),
            "arrival_time": arrival_time,
            "category": category,
            "day_type": day_type,
        },
    )


@public_bp.route("/routes/<int:route_id>")
def route_details(route_id: int):
    """Show stop timetable, freshness metadata, and Leaflet map when valid coordinates exist."""
    db = get_db()
    route = db.execute(
        """
        SELECT r.*, b.bus_name, b.bus_category, b.registration_number,
               o.operator_name, o.operator_type, o.contact_information
        FROM routes r
        JOIN buses b ON r.bus_id = b.bus_id
        JOIN operators o ON b.operator_id = o.operator_id
        WHERE r.route_id = ?
        """,
        (route_id,),
    ).fetchone()
    if route is None:
        abort(404, description="Bus route not found.")

    stop_rows = db.execute(
        """
        SELECT rs.stop_order, bs.stop_id, bs.stop_name, bs.district, bs.latitude, bs.longitude,
               sch.departure_time, sch.arrival_time, sch.service_day, sch.last_verified_date,
               ds.source_name
        FROM route_stops rs
        JOIN bus_stops bs ON rs.stop_id = bs.stop_id
        LEFT JOIN bus_schedules sch ON sch.route_id = rs.route_id AND sch.stop_id = rs.stop_id
        LEFT JOIN data_sources ds ON sch.data_source_id = ds.data_source_id
        WHERE rs.route_id = ?
        ORDER BY rs.stop_order ASC, sch.departure_time ASC
        """,
        (route_id,),
    ).fetchall()

    map_points = []
    seen_orders: set[int] = set()
    for s in stop_rows:
        if s["latitude"] is not None and s["longitude"] is not None and s["stop_order"] not in seen_orders:
            seen_orders.add(s["stop_order"])
            map_points.append(
                {
                    "order": s["stop_order"],
                    "name": s["stop_name"],
                    "lat": s["latitude"],
                    "lng": s["longitude"],
                    "time": s["departure_time"] or "",
                }
            )

    reports = db.execute(
        "SELECT * FROM community_reports WHERE route_id = ? ORDER BY created_at DESC LIMIT 5",
        (route_id,),
    ).fetchall()

    return render_template(
        "route_details.html",
        route=route,
        stop_rows=stop_rows,
        map_points=map_points,
        has_valid_map=len(map_points) >= 2,
        reports=reports,
    )


@public_bp.route("/routes/<int:route_id>/report", methods=["POST"])
def submit_report(route_id: int):
    """Save a future-ready community delay or correction note for admin verification."""
    db = get_db()
    if db.execute("SELECT 1 FROM routes WHERE route_id = ?", (route_id,)).fetchone() is None:
        abort(404, description="Route not found.")

    report_type = clean_text(request.form.get("report_type"), 30)
    details = clean_text(request.form.get("details"), 400)
    reporter_name = clean_text(request.form.get("reporter_name"), 60) or "Commuter"

    if report_type not in {"Delay", "Route Correction", "Service Change"}:
        flash("Select a valid report type.", "danger")
        return redirect(url_for("public.route_details", route_id=route_id))
    if len(details) < 5:
        flash("Please describe the update (at least 5 characters).", "danger")
        return redirect(url_for("public.route_details", route_id=route_id))

    db.execute(
        "INSERT INTO community_reports (route_id, reporter_name, report_type, details) VALUES (?, ?, ?, ?)",
        (route_id, reporter_name, report_type, details),
    )
    db.commit()
    flash("Thank you! Your note was queued for admin verification.", "success")
    return redirect(url_for("public.route_details", route_id=route_id))


@public_bp.route("/map")
def route_map():
    """Interactive Leaflet + OpenStreetMap overview for routes with stop coordinates."""
    db = get_db()
    routes = db.execute(
        """
        SELECT r.route_id, r.route_name, r.source, r.destination, r.verification_status,
               b.bus_name, b.bus_category, o.operator_name
        FROM routes r
        JOIN buses b ON r.bus_id = b.bus_id
        JOIN operators o ON b.operator_id = o.operator_id
        WHERE r.is_active = 1 AND b.active_status = 1
        ORDER BY r.route_id ASC
        """
    ).fetchall()

    map_routes = []
    list_only_routes = []

    for r in routes:
        pts = db.execute(
            """
            SELECT rs.stop_order, bs.stop_name, bs.latitude, bs.longitude
            FROM route_stops rs
            JOIN bus_stops bs ON rs.stop_id = bs.stop_id
            WHERE rs.route_id = ?
            ORDER BY rs.stop_order ASC
            """,
            (r["route_id"],),
        ).fetchall()
        valid_pts = [
            {"name": p["stop_name"], "lat": p["latitude"], "lng": p["longitude"]}
            for p in pts
            if p["latitude"] is not None and p["longitude"] is not None
        ]
        if len(valid_pts) >= 2:
            map_routes.append(
                {
                    "route_id": r["route_id"],
                    "route_name": r["route_name"],
                    "bus_name": r["bus_name"],
                    "category": r["bus_category"],
                    "points": valid_pts,
                }
            )
        else:
            list_only_routes.append(r)

    return render_template("map.html", map_routes=map_routes, list_only_routes=list_only_routes)


@public_bp.route("/about")
def about():
    """Project overview, data freshness definitions, and open data sources."""
    return render_template("about.html")


@public_bp.route("/feedback", methods=["POST"])
def site_feedback():
    """Save visitor feedback submitted from the bottom feedback form."""
    db = get_db()
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS site_feedback (
            feedback_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL DEFAULT 'Commuter',
            rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
            message TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        )
        """
    )
    name = clean_text(request.form.get("name"), 60) or "Commuter"
    message = clean_text(request.form.get("message"), 500)
    try:
        rating = max(1, min(5, int(request.form.get("rating", 5))))
    except (TypeError, ValueError):
        rating = 5

    next_path = clean_text(request.form.get("next_path"), 200)
    prefix = request.script_root
    target = url_for("public.index")
    if next_path.startswith("/") and not next_path.startswith("//"):
        target = (prefix + next_path) if (prefix and not next_path.startswith(prefix + "/") and next_path != prefix) else next_path

    if len(message) < 5:
        flash("Please enter at least 5 characters of feedback.", "warning")
        return redirect(target)

    db.execute("INSERT INTO site_feedback (name, rating, message) VALUES (?, ?, ?)", (name, rating, message))
    db.commit()
    flash("Thank you! Your feedback has been saved.", "success")
    return redirect(target)
