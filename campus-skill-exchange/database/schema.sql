-- Campus Skill Exchange SQLite Schema (privacy-minimal: no emails, phone numbers, or student IDs)
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS profiles (
    profile_id INTEGER PRIMARY KEY AUTOINCREMENT,
    display_name TEXT NOT NULL,
    year_group TEXT NOT NULL,
    can_teach_json TEXT NOT NULL DEFAULT '[]',
    want_to_learn_json TEXT NOT NULL DEFAULT '[]',
    experience_notes TEXT DEFAULT '',
    broad_availability TEXT NOT NULL,
    preferred_format TEXT NOT NULL,
    intro TEXT DEFAULT '',
    is_demo INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS learning_requests (
    request_id INTEGER PRIMARY KEY AUTOINCREMENT,
    learner_profile_id INTEGER NOT NULL,
    peer_profile_id INTEGER NOT NULL,
    requested_skill TEXT NOT NULL,
    offered_skill TEXT DEFAULT '',
    message TEXT DEFAULT '',
    match_reason TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'Requested' CHECK (
        status IN ('Requested', 'Accepted', 'Completed', 'Cancelled')
    ),
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (learner_profile_id) REFERENCES profiles(profile_id) ON DELETE CASCADE,
    FOREIGN KEY (peer_profile_id) REFERENCES profiles(profile_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_req_learner ON learning_requests(learner_profile_id);
CREATE INDEX IF NOT EXISTS idx_req_peer ON learning_requests(peer_profile_id);

CREATE TABLE IF NOT EXISTS session_plans (
    plan_id INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id INTEGER NOT NULL UNIQUE,
    goal TEXT NOT NULL,
    steps_json TEXT NOT NULL DEFAULT '[]',
    materials TEXT DEFAULT '',
    meeting_setting TEXT NOT NULL DEFAULT 'Campus Library (Public Area) or Online',
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (request_id) REFERENCES learning_requests(request_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS session_feedback (
    feedback_id INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id INTEGER NOT NULL UNIQUE,
    did_happen INTEGER NOT NULL CHECK (did_happen IN (0, 1)),
    improvement_note TEXT DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (request_id) REFERENCES learning_requests(request_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS concern_reports (
    concern_id INTEGER PRIMARY KEY AUTOINCREMENT,
    target_profile_id INTEGER NOT NULL,
    reason TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (target_profile_id) REFERENCES profiles(profile_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS site_feedback (
    feedback_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL DEFAULT 'Student',
    rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    message TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
