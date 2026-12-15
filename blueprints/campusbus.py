"""CampusBus Kerala blueprint: unified public, private, and college bus search and map."""

from datetime import date, datetime

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    g,
    redirect,
    render_template,
    request,
    url_for,
)

from database import get_db
from services.security import roles_required
from services.validators import (
    clean_text,
    compute_duration_label,
    is_valid_hhmm,
    parse_optional_float,
    validate_length,
)

campusbus_bp = Blueprint("campusbus", __name__)


def _service_day_for_date(date_str: str) -> str:
    """Map YYYY-MM-DD travel date to Weekday, Saturday, or Sunday."""
    if not date_str:
        return "Weekday"
    try:
        dt = datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        return "Weekday"
    wd = dt.weekday()
    if wd == 5:
        return "Saturday"
    if wd == 6:
        return "Sunday"
    return "Weekday"


@campusbus_bp.route("/")
def home():
    """Render CampusBus Kerala homepage and search form."""
    db = get_db()
    stops = db.execute("SELECT stop_name FROM bus_stops ORDER BY stop_name").fetchall()
    featured_routes = db.execute(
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
        "campusbus/search.html",
        stops=[s["stop_name"] for s in stops],
        categories=current_app.config["BUS_CATEGORIES"],
        featured_routes=featured_routes,
        today_str=date.today().isoformat(),
    )


@campusbus_bp.route("/results")
def results():
    """Search routes supporting intermediate boarding/alighting stops, category, and timings."""
    db = get_db()
    origin = clean_text(request.args.get("origin"), 80)
    destination = clean_text(request.args.get("destination"), 80)
    travel_date = clean_text(request.args.get("travel_date"), 20)
    arrival_time = clean_text(request.args.get("arrival_time"), 10)
    category = clean_text(request.args.get("category"), 30)

    day_type = _service_day_for_date(travel_date)
    all_stops = [s["stop_name"] for s in db.execute("SELECT stop_name FROM bus_stops ORDER BY stop_name").fetchall()]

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

    matched_results = []
    origin_l = origin.lower()
    dest_l = destination.lower()

    for route in routes:
        if category and category in current_app.config["BUS_CATEGORIES"] and route["bus_category"] != category:
            continue

        stops = db.execute(
            """
            SELECT rs.stop_order, bs.stop_id, bs.stop_name, bs.latitude, bs.longitude
            FROM route_stops rs
            JOIN bus_stops bs ON rs.stop_id = bs.stop_id
            WHERE rs.route_id = ?
            ORDER BY rs.stop_order ASC
            """,
            (route["route_id"],),
        ).fetchall()

        if not stops:
            continue

        # Match origin & destination along stop sequence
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

        boarding_stop = stops[origin_idx]
        alighting_stop = stops[dest_idx]

        # Fetch schedule for boarding stop and alighting stop
        dep_sched = db.execute(
            """
            SELECT sch.*, ds.source_name
            FROM bus_schedules sch
            JOIN data_sources ds ON sch.data_source_id = ds.data_source_id
            WHERE sch.route_id = ? AND sch.stop_id = ?
              AND sch.service_day IN ('Daily', ?)
            ORDER BY sch.departure_time ASC
            LIMIT 1
            """,
            (route["route_id"], boarding_stop["stop_id"], day_type),
        ).fetchone()

        arr_sched = db.execute(
            """
            SELECT sch.*
            FROM bus_schedules sch
            WHERE sch.route_id = ? AND sch.stop_id = ?
              AND sch.service_day IN ('Daily', ?)
            ORDER BY sch.departure_time ASC
            LIMIT 1
            """,
            (route["route_id"], alighting_stop["stop_id"], day_type),
        ).fetchone()

        if dep_sched is None:
            continue

        dep_time = dep_sched["departure_time"]
        arr_time = arr_sched["arrival_time"] if (arr_sched and arr_sched["arrival_time"]) else (
            arr_sched["departure_time"] if arr_sched else None
        )

        if arrival_time and is_valid_hhmm(arrival_time) and arr_time and is_valid_hhmm(arr_time):
            if arr_time > arrival_time:
                continue

        duration = compute_duration_label(dep_time, arr_time)
        intermediate = [s["stop_name"] for s in stops[origin_idx : dest_idx + 1]]

        matched_results.append(
            {
                "route": route,
                "boarding_stop": boarding_stop["stop_name"],
                "alighting_stop": alighting_stop["stop_name"],
                "intermediate_stops": intermediate,
                "departure_time": dep_time,
                "arrival_time": arr_time,
                "duration": duration,
                "source_name": dep_sched["source_name"],
                "last_verified_date": dep_sched["last_verified_date"],
                "service_day": dep_sched["service_day"],
            }
        )

    matched_results.sort(key=lambda item: item["departure_time"])

    return render_template(
        "campusbus/results.html",
        results=matched_results,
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


@campusbus_bp.route("/routes/<int:route_id>")
def route_detail(route_id: int):
    """Display full route stops, schedule table, freshness metadata, and Leaflet map if valid coords exist."""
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

    map_points = [
        {
            "order": s["stop_order"],
            "name": s["stop_name"],
            "lat": s["latitude"],
            "lng": s["longitude"],
            "time": s["departure_time"] or "",
        }
        for s in stop_rows
        if s["latitude"] is not None and s["longitude"] is not None
    ]
    # Deduplicate map_points by stop_order
    seen_orders: set[int] = set()
    unique_map_points = []
    for pt in map_points:
        if pt["order"] not in seen_orders:
            seen_orders.add(pt["order"])
            unique_map_points.append(pt)

    reports = db.execute(
        """
        SELECT cr.*, u.name AS reporter_name
        FROM community_reports cr
        LEFT JOIN users u ON cr.reporter_id = u.user_id
        WHERE cr.route_id = ?
        ORDER BY cr.created_at DESC
        LIMIT 5
        """,
        (route_id,),
    ).fetchall()

    return render_template(
        "campusbus/route_detail.html",
        route=route,
        stop_rows=stop_rows,
        map_points=unique_map_points,
        has_valid_map=len(unique_map_points) >= 2,
        reports=reports,
    )


@campusbus_bp.route("/routes/<int:route_id>/report", methods=["POST"])
def submit_report(route_id: int):
    """Allow commuters to submit a schedule correction or delay note for review."""
    db = get_db()
    route = db.execute("SELECT route_id FROM routes WHERE route_id = ?", (route_id,)).fetchone()
    if route is None:
        abort(404, description="Route not found.")

    report_type = clean_text(request.form.get("report_type"), 30)
    details = clean_text(request.form.get("details"), 400)

    if report_type not in {"Delay", "Route Correction", "Service Change"}:
        flash("Select a valid report type.", "danger")
        return redirect(url_for("campusbus.route_detail", route_id=route_id))

    err = validate_length(details, "Report details", 5, 400)
    if err:
        flash(err, "danger")
        return redirect(url_for("campusbus.route_detail", route_id=route_id))

    reporter_id = g.user["user_id"] if g.user else None
    db.execute(
        """
        INSERT INTO community_reports (route_id, reporter_id, report_type, details)
        VALUES (?, ?, ?, ?)
        """,
        (route_id, reporter_id, report_type, details),
    )
    db.commit()
    flash("Community note submitted for admin review. Displayed schedules remain unchanged until verified.", "success")
    return redirect(url_for("campusbus.route_detail", route_id=route_id))


@campusbus_bp.route("/map")
def route_map():
    """Interactive map showing all active routes that have valid stop coordinates."""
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

    return render_template(
        "campusbus/map.html",
        map_routes=map_routes,
        list_only_routes=list_only_routes,
    )


@campusbus_bp.route("/about")
def about():
    """Explain project scope, data freshness labels, and open data sources."""
    return render_template("campusbus/about.html")


@campusbus_bp.route("/admin", methods=["GET", "POST"])
@roles_required("admin")
def admin_dashboard():
    """Admin dashboard to manage operators, buses, stops, routes, schedules, and verification."""
    db = get_db()

    if request.method == "POST":
        action = request.form.get("action")

        if action == "add_stop":
            stop_name = clean_text(request.form.get("stop_name"), 80)
            district = clean_text(request.form.get("district"), 60) or "Thiruvananthapuram"
            lat, lat_ok = parse_optional_float(request.form.get("latitude"), -90.0, 90.0)
            lng, lng_ok = parse_optional_float(request.form.get("longitude"), -180.0, 180.0)

            err = validate_length(stop_name, "Stop name", 2, 80)
            if err:
                flash(err, "danger")
            elif not lat_ok or not lng_ok or ((lat is None) != (lng is None)):
                flash("Provide both valid latitude/longitude coordinates, or leave both blank.", "danger")
            else:
                exists = db.execute(
                    "SELECT stop_id FROM bus_stops WHERE LOWER(stop_name) = LOWER(?)", (stop_name,)
                ).fetchone()
                if exists:
                    flash("A bus stop with that name already exists.", "warning")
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

            err = validate_length(bus_name, "Bus name", 2, 80)
            if err:
                flash(err, "danger")
            elif bus_category not in current_app.config["BUS_CATEGORIES"]:
                flash("Invalid bus category.", "danger")
            elif not operator_id or not db.execute("SELECT 1 FROM operators WHERE operator_id = ?", (operator_id,)).fetchone():
                flash("Select a valid operator.", "danger")
            else:
                db.execute(
                    """
                    INSERT INTO buses (operator_id, registration_number, bus_name, bus_category, active_status)
                    VALUES (?, ?, ?, ?, 1)
                    """,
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

            if (
                validate_length(route_name, "Route name", 3, 100)
                or validate_length(source, "Source", 2, 80)
                or validate_length(destination, "Destination", 2, 80)
            ):
                flash("Route name, source, and destination are required.", "danger")
            elif source.lower() == destination.lower():
                flash("Source and destination must be different.", "danger")
            elif ver_status not in current_app.config["BUS_VERIFICATION_STATUSES"]:
                flash("Invalid verification status.", "danger")
            elif not bus_id or not db.execute("SELECT 1 FROM buses WHERE bus_id = ?", (bus_id,)).fetchone():
                flash("Select a valid bus.", "danger")
            else:
                db.execute(
                    """
                    INSERT INTO routes (
                        bus_id, route_name, source, destination, route_description,
                        verification_status, is_active, is_demo
                    )
                    VALUES (?, ?, ?, ?, ?, ?, 1, 0)
                    """,
                    (bus_id, route_name, source, destination, description, ver_status),
                )
                db.commit()
                flash(f"Route '{route_name}' added. Next, add stops & schedules below.", "success")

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
                flash("Select a valid route, stop, and positive stop order.", "danger")
            elif not is_valid_hhmm(dep_time):
                flash("Departure time must be in HH:MM (24-hour) format.", "danger")
            elif arr_time and not is_valid_hhmm(arr_time):
                flash("Arrival time must be in HH:MM (24-hour) format.", "danger")
            elif service_day not in current_app.config["BUS_SERVICE_DAYS"]:
                flash("Invalid service day.", "danger")
            elif not data_source_id:
                flash("Select a data source.", "danger")
            else:
                existing_stop = db.execute(
                    "SELECT route_stop_id FROM route_stops WHERE route_id = ? AND stop_order = ?",
                    (route_id, stop_order),
                ).fetchone()
                if existing_stop is None:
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
                flash("Route stop and departure timing saved.", "success")

        elif action == "update_route_status":
            route_id = request.form.get("route_id", type=int)
            ver_status = clean_text(request.form.get("verification_status"), 40)
            is_active = 1 if request.form.get("is_active") == "1" else 0
            if route_id and ver_status in current_app.config["BUS_VERIFICATION_STATUSES"]:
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

        return redirect(url_for("campusbus.admin_dashboard"))

    operators = db.execute("SELECT * FROM operators ORDER BY operator_name").fetchall()
    buses = db.execute(
        """
        SELECT b.*, o.operator_name
        FROM buses b JOIN operators o ON b.operator_id = o.operator_id
        ORDER BY b.bus_name
        """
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
        "campusbus/admin.html",
        operators=operators,
        buses=buses,
        stops=stops,
        data_sources=data_sources,
        routes=routes,
        reports=reports,
        categories=current_app.config["BUS_CATEGORIES"],
        service_days=current_app.config["BUS_SERVICE_DAYS"],
        verification_statuses=current_app.config["BUS_VERIFICATION_STATUSES"],
        today_str=date.today().isoformat(),
    )
