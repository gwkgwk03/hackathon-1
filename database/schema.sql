-- Unified SQLite schema for CampusOne
-- Modules: Shared Auth, CampusFix, CampusBus Kerala (10 tables), Campus Skill Exchange

PRAGMA foreign_keys = ON;

-- ============================================================================
-- 1. SHARED AUTHENTICATION & USERS
-- ============================================================================
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('student', 'faculty', 'staff', 'admin')),
    department TEXT,
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_users_role ON users(role);
CREATE INDEX IF NOT EXISTS idx_users_department ON users(department);

-- ============================================================================
-- 2. CAMPUSFIX (COMPLAINT REPORTING & RESOLUTION WORKFLOW)
-- ============================================================================
CREATE TABLE IF NOT EXISTS complaints (
    complaint_id INTEGER PRIMARY KEY AUTOINCREMENT,
    reference_id TEXT NOT NULL UNIQUE,
    submitter_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    category TEXT NOT NULL CHECK (category IN (
        'Electrical', 'Water', 'Cleanliness', 'Classroom',
        'Laboratory', 'Library', 'Internet', 'Furniture', 'Other'
    )),
    location TEXT NOT NULL,
    image_filename TEXT,
    priority TEXT NOT NULL DEFAULT 'Medium' CHECK (priority IN ('Low', 'Medium', 'High')),
    status TEXT NOT NULL DEFAULT 'Submitted' CHECK (status IN (
        'Submitted', 'Assigned', 'In Progress', 'Resolved', 'Rejected'
    )),
    assigned_department TEXT,
    assigned_staff_id INTEGER,
    resolution_confirmed INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (submitter_id) REFERENCES users(user_id) ON DELETE CASCADE,
    FOREIGN KEY (assigned_staff_id) REFERENCES users(user_id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_complaints_submitter ON complaints(submitter_id);
CREATE INDEX IF NOT EXISTS idx_complaints_status ON complaints(status);
CREATE INDEX IF NOT EXISTS idx_complaints_dept ON complaints(assigned_department);
CREATE INDEX IF NOT EXISTS idx_complaints_ref ON complaints(reference_id);

CREATE TABLE IF NOT EXISTS complaint_history (
    history_id INTEGER PRIMARY KEY AUTOINCREMENT,
    complaint_id INTEGER NOT NULL,
    actor_id INTEGER NOT NULL,
    previous_status TEXT,
    new_status TEXT NOT NULL,
    note TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (complaint_id) REFERENCES complaints(complaint_id) ON DELETE CASCADE,
    FOREIGN KEY (actor_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_history_complaint ON complaint_history(complaint_id);

-- ============================================================================
-- 3. CAMPUSBUS KERALA (UNIFIED PUBLIC, PRIVATE & COLLEGE BUS INFORMATION)
--    Includes all 10 tables specified in CampusBus_Kerala_Antigravity_Prompt.md
-- ============================================================================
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
    reporter_id INTEGER,
    report_type TEXT NOT NULL CHECK (report_type IN ('Delay', 'Route Correction', 'Service Change')),
    details TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Pending Review',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (route_id) REFERENCES routes(route_id) ON DELETE CASCADE,
    FOREIGN KEY (reporter_id) REFERENCES users(user_id) ON DELETE SET NULL
);

-- ============================================================================
-- 4. CAMPUS SKILL EXCHANGE (FREE PEER-TO-PEER LEARNING)
-- ============================================================================
CREATE TABLE IF NOT EXISTS skill_profiles (
    profile_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER UNIQUE,
    display_name TEXT NOT NULL,
    year_group TEXT NOT NULL,
    can_teach_json TEXT NOT NULL DEFAULT '[]',
    want_to_learn_json TEXT NOT NULL DEFAULT '[]',
    experience_notes TEXT DEFAULT '',
    broad_availability TEXT NOT NULL,
    preferred_format TEXT NOT NULL,
    intro TEXT DEFAULT '',
    is_demo INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS skill_requests (
    request_id INTEGER PRIMARY KEY AUTOINCREMENT,
    requester_id INTEGER NOT NULL,
    mentor_profile_id INTEGER NOT NULL,
    requested_skill TEXT NOT NULL,
    offered_skill TEXT DEFAULT '',
    message TEXT DEFAULT '',
    match_reason TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'Requested' CHECK (
        status IN ('Requested', 'Accepted', 'Completed', 'Cancelled')
    ),
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (requester_id) REFERENCES users(user_id) ON DELETE CASCADE,
    FOREIGN KEY (mentor_profile_id) REFERENCES skill_profiles(profile_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_skill_req_requester ON skill_requests(requester_id);
CREATE INDEX IF NOT EXISTS idx_skill_req_mentor ON skill_requests(mentor_profile_id);

CREATE TABLE IF NOT EXISTS session_plans (
    plan_id INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id INTEGER NOT NULL UNIQUE,
    goal TEXT NOT NULL,
    steps_json TEXT NOT NULL DEFAULT '[]',
    materials TEXT DEFAULT '',
    proposed_place TEXT NOT NULL DEFAULT 'Campus Library (public area) or Online',
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (request_id) REFERENCES skill_requests(request_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS session_feedback (
    feedback_id INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id INTEGER NOT NULL,
    author_id INTEGER NOT NULL,
    did_happen INTEGER NOT NULL CHECK (did_happen IN (0, 1)),
    improvement_note TEXT DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (request_id) REFERENCES skill_requests(request_id) ON DELETE CASCADE,
    FOREIGN KEY (author_id) REFERENCES users(user_id) ON DELETE CASCADE,
    UNIQUE (request_id, author_id)
);

CREATE TABLE IF NOT EXISTS concern_reports (
    concern_id INTEGER PRIMARY KEY AUTOINCREMENT,
    reporter_id INTEGER NOT NULL,
    target_profile_id INTEGER NOT NULL,
    reason TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (reporter_id) REFERENCES users(user_id) ON DELETE CASCADE,
    FOREIGN KEY (target_profile_id) REFERENCES skill_profiles(profile_id) ON DELETE CASCADE
);

-- ============================================================================
-- 5. GENERAL SITE FEEDBACK
-- ============================================================================
CREATE TABLE IF NOT EXISTS site_feedback (
    feedback_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL DEFAULT 'Campus Visitor',
    module TEXT NOT NULL DEFAULT 'General',
    rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    message TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
