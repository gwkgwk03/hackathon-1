# CampusOne — Unified Campus Problem-Solving Platform

**CampusOne** solves three everyday campus challenges inside a single, beginner-friendly Flask + SQLite web application with **zero paid APIs**:

1. **CampusFix** — Report, route, track, and confirm resolution of campus facility and service problems.
2. **CampusBus Kerala** (*"Your Route. Your Bus. Your Time."*) — Search public (KSRTC), private stage carriage, and college bus routes, schedules, data freshness, and OpenStreetMap stop maps.
3. **Campus Skill Exchange** — Browse and match with peers for free skill learning (no payments, tokens, or mandatory reciprocity), powered by a transparent local rule-based tag helper.

---

## Quick Setup & Run Instructions

### 1. Create and Activate a Virtual Environment

**Windows (PowerShell):**
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Initialize and Seed Demo Data
```bash
python database/seed.py --reset
```
*(This creates `instance/campus_hub.db` with clearly labelled `DEMO DATA`.)*

### 4. Start the Flask Application
```bash
python app.py
```
Then open **http://127.0.0.1:5000** in your browser.

### 5. Run Automated Tests
```bash
python -m unittest discover -s tests -v
```

---

## Local Prototype Demo Credentials

All demo accounts are clearly labelled and intended **only for local prototype demonstration**:

| Role | Email | Password |
|---|---|---|
| Student | `asha.student@demo.campus` | `DemoUser!123` |
| Student 2 | `rahul.student@demo.campus` | `DemoUser!123` |
| Faculty | `meera.faculty@demo.campus` | `DemoUser!123` |
| Staff (Electrical) | `elec.staff@demo.campus` | `DemoUser!123` |
| Staff (IT Support) | `it.staff@demo.campus` | `DemoUser!123` |
| Admin | `admin@demo.campus` | `DemoAdmin!123` |

---

## Architecture & Database Overview

- **Unified Auth (`users`):** Stores hashed passwords (`Werkzeug`) and server-enforced roles (`student`, `faculty`, `staff`, `admin`).
- **CampusFix (`complaints`, `complaint_history`):** Tracks unique `CF-YYYY-NNNN` references, local safe image uploads (`instance/uploads/`), immutable status transitions, department/staff assignment, and submitter resolution confirmation.
- **CampusBus Kerala (`operators`, `buses`, `routes`, `bus_stops`, `route_stops`, `bus_schedules`, `service_days`, `data_sources`, `community_reports`):** Searches across public, private, and college operators including intermediate stops, tracks verification status & last verified date, and loads Leaflet + OpenStreetMap *only* when valid stop coordinates exist.
- **Campus Skill Exchange (`skill_profiles`, `skill_requests`, `session_plans`, `session_feedback`, `concern_reports`):** Keeps student emails/IDs private from public listings, provides a deterministic rule-based keyword helper (`services/skill_helper.py`), explains rule-based matches, and supports editable first-session plans.

---

## Prototype Limitations & Production Checklist

- **Prototype Secret Key:** `config.py` includes a fallback key for local development. Always set the `CAMPUSONE_SECRET_KEY` environment variable before any real deployment.
- **Data Freshness:** All bus routes, profiles, and sample complaints are `DEMO DATA`. CampusBus Kerala displays scheduled records only—not live GPS telemetry.
- **Skill Helper Scope:** The local tag suggester uses a deterministic keyword/synonym table (`services/skill_helper.py`) rather than a generative AI model; unrecognized phrases fall back cleanly to manual tag entry.
- **Security Review Needed Before Production:** Add rate-limiting on login/submission endpoints, HTTPS-only session cookies (`SESSION_COOKIE_SECURE`), automated backups, and institutional SSO integration if deployed campus-wide.

---

## Manual Verification Checklist

- [ ] Log in as Student, Faculty, Staff, and Admin using `/login`.
- [ ] Submit a CampusFix complaint with a valid PNG/JPG and verify `CF-2026-XXXX` is generated.
- [ ] Confirm another student receives `403 Access Denied` when visiting that complaint URL directly.
- [ ] Confirm Staff in `IT Support` cannot open an `Electrical` complaint.
- [ ] Assign and resolve a complaint as Admin/Staff, then test "Still Not Resolved (Reopen)" and "Confirm Resolved" as the submitter.
- [ ] Search CampusBus Kerala from `Pattom` to `CET College Gate` and inspect route details + Leaflet map.
- [ ] Open Route 4 (`Hostel Annex - South Campus Gate`) and verify it displays the list-only fallback without inventing coordinates.
- [ ] On Skill Exchange Profile Editor, test `"I can help with Canva posters and want to learn beginner Python."` in the Local Smart Suggestions box.
- [ ] Send a learning request without offering a skill in return, customize the session outline, and save feedback after marking Completed.
