-- CampusBus Kerala SQLite Schema (10 tables with primary keys, foreign keys, and indexes)
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('user', 'admin')),
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS operators (
    operator_id INTEGER PRIMARY KEY AUTOINCREMENT,
    operator_name TEXT NOT NULL UNIQUE,
    operator_type TEXT NOT NULL CHECK (operator_type IN ('KSRTC / Public', 'Private', 'College')),
    contact_information TEXT
);

CREATE TABLE IF NOT EXISTS buses (
    bus_id INTEGER PRIMARY KEY AUTOINCREMENT,
    operator_id INTEGER NOT NULL,
    registration_number TEXT,
    bus_name TEXT NOT NULL,
    bus_category TEXT NOT NULL CHECK (bus_category IN ('KSRTC / Public', 'Private', 'College')),
    active_status INTEGER NOT NULL DEFAULT 1,
    FOREIGN KEY (operator_id) REFERENCES operators(operator_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_buses_category ON buses(bus_category);

CREATE TABLE IF NOT EXISTS routes (
    route_id INTEGER PRIMARY KEY AUTOINCREMENT,
    bus_id INTEGER NOT NULL,
    route_name TEXT NOT NULL,
    source TEXT NOT NULL,
    destination TEXT NOT NULL,
    route_description TEXT,
    verification_status TEXT NOT NULL DEFAULT 'Needs verification' CHECK (
        verification_status IN (
            'Verified schedule', 'Community submitted', 'Needs verification', 'Outdated information'
        )
    ),
    is_active INTEGER NOT NULL DEFAULT 1,
    is_demo INTEGER NOT NULL DEFAULT 1,
    FOREIGN KEY (bus_id) REFERENCES buses(bus_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_routes_source_dest ON routes(source, destination);

CREATE TABLE IF NOT EXISTS bus_stops (
    stop_id INTEGER PRIMARY KEY AUTOINCREMENT,
    stop_name TEXT NOT NULL UNIQUE,
    district TEXT NOT NULL DEFAULT 'Thiruvananthapuram',
    latitude REAL,
    longitude REAL
);

CREATE TABLE IF NOT EXISTS route_stops (
    route_stop_id INTEGER PRIMARY KEY AUTOINCREMENT,
    route_id INTEGER NOT NULL,
    stop_id INTEGER NOT NULL,
    stop_order INTEGER NOT NULL,
    FOREIGN KEY (route_id) REFERENCES routes(route_id) ON DELETE CASCADE,
    FOREIGN KEY (stop_id) REFERENCES bus_stops(stop_id) ON DELETE CASCADE,
    UNIQUE (route_id, stop_order)
);

CREATE INDEX IF NOT EXISTS idx_route_stops_route ON route_stops(route_id, stop_order);

CREATE TABLE IF NOT EXISTS service_days (
    service_day_id INTEGER PRIMARY KEY AUTOINCREMENT,
    day_code TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS data_sources (
    data_source_id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_name TEXT NOT NULL UNIQUE,
    source_url TEXT,
    notes TEXT
);

CREATE TABLE IF NOT EXISTS bus_schedules (
    schedule_id INTEGER PRIMARY KEY AUTOINCREMENT,
    route_id INTEGER NOT NULL,
    stop_id INTEGER NOT NULL,
    departure_time TEXT NOT NULL,
    arrival_time TEXT,
    service_day TEXT NOT NULL DEFAULT 'Daily',
    last_verified_date TEXT NOT NULL,
    data_source_id INTEGER NOT NULL,
    FOREIGN KEY (route_id) REFERENCES routes(route_id) ON DELETE CASCADE,
    FOREIGN KEY (stop_id) REFERENCES bus_stops(stop_id) ON DELETE CASCADE,
    FOREIGN KEY (data_source_id) REFERENCES data_sources(data_source_id) ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_schedules_route ON bus_schedules(route_id, departure_time);

CREATE TABLE IF NOT EXISTS community_reports (
    report_id INTEGER PRIMARY KEY AUTOINCREMENT,
    route_id INTEGER NOT NULL,
    reporter_name TEXT DEFAULT 'Commuter',
    report_type TEXT NOT NULL CHECK (report_type IN ('Delay', 'Route Correction', 'Service Change')),
    details TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Pending Review',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (route_id) REFERENCES routes(route_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS site_feedback (
    feedback_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL DEFAULT 'Commuter',
    rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    message TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
