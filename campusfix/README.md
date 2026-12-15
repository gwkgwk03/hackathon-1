# CampusFix — College Facility & Service Complaint Management (MVP)

A responsive, beginner-friendly Flask + SQLite web application for reporting, assigning, tracking, and confirming resolution of everyday campus facility and service problems.

---

## Setup & Run Instructions

### 1. Create and Activate a Python Virtual Environment

**Windows (PowerShell):**
```powershell
cd campusfix
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**macOS / Linux:**
```bash
cd campusfix
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Initialize & Seed the Database
```bash
python database/seed.py --reset
```

### 4. Start the Flask Application
```bash
python app.py
```

### 5. Open in Browser
Visit **http://127.0.0.1:5003** in your browser.

### 6. Run Automated Tests
```bash
python -m unittest discover -s tests -v
```

---

## Local Demonstration Accounts (Prototype Only)

All demo passwords are stored as secure Werkzeug hashes in SQLite.

| Role | Department | Email | Password |
|---|---|---|---|
| Student | — | `asha.student@demo.campus` | `DemoUser!123` |
| Student | — | `rahul.student@demo.campus` | `DemoUser!123` |
| Faculty | — | `meera.faculty@demo.campus` | `DemoUser!123` |
| Staff | Electrical | `elec.staff@demo.campus` | `DemoUser!123` |
| Staff | IT Support | `it.staff@demo.campus` | `DemoUser!123` |
| Admin | Administration | `admin@demo.campus` | `DemoAdmin!123` |

---

## Core Feature List
- Role-based authentication (`student`, `faculty`, `staff`, `admin`) with password hashing and CSRF protection.
- Complaint submission across 9 campus categories (`Electrical`, `Water`, `Cleanliness`, `Classroom`, `Laboratory`, `Library`, `Internet`, `Furniture`, `Other`) with optional safe image upload (`.png`, `.jpg`, `.jpeg`, `.gif`, `.webp` up to 2 MB, magic-byte checked) and unique `CF-YYYY-NNNN` reference IDs.
- Student/Faculty personal tracker with search by reference ID and status filtering.
- Department-scoped Staff workspace (`In Progress` / `Resolved` updates + work notes).
- Admin dashboard with summary counts, multi-filter table, department/staff assignment, priority setting, and rejection confirmation.
- Submitter resolution confirmation loop (confirm fixed, or reopen back to `In Progress`).

---

## Database Tables & Role Permissions

### Tables (`database/schema.sql`)
- `users`: `user_id`, `name`, `email`, `password_hash`, `role`, `department`, `is_demo`, `created_at`.
- `complaints`: `complaint_id`, `reference_id`, `submitter_id`, `title`, `description`, `category`, `location`, `image_filename`, `priority`, `status`, `assigned_department`, `assigned_staff_id`, `resolution_confirmed`, `created_at`, `updated_at`.
- `complaint_history`: `history_id`, `complaint_id`, `actor_id`, `previous_status`, `new_status`, `note`, `created_at`.

### Server-Enforced Permissions
- **Student / Faculty:** Create complaints, view/search only their own complaints, confirm or reopen resolved own complaints. Cannot view others' complaints or change statuses directly.
- **Staff:** View and update (`In Progress` / `Resolved`) only complaints assigned to their department or directly to them.
- **Admin:** View all complaints, filter, assign department & staff, change priority, and update any status.

---

## Manual Testing Checklist
- [ ] Log in and log out as Student, Faculty, Staff, and Admin.
- [ ] Submit a complaint with valid fields and a valid PNG/JPG photo; verify `CF-2026-XXXX` is generated.
- [ ] Verify a second student receives `403 Access Denied` when opening the first student's complaint URL.
- [ ] Verify IT Support staff receives `403 Access Denied` on an Electrical complaint.
- [ ] Assign and resolve a complaint via Admin + Staff, then test both "Still Not Resolved (Reopen)" and "Confirm Issue is Resolved" as the submitter.
- [ ] Test invalid form inputs and a spoofed `.png` text file upload.

---

## Prototype Limitations (Before Real College Deployment)
This is a **hackathon prototype**, not production-ready. Before real deployment:
1. Override `CAMPUSFIX_SECRET_KEY` via environment variable instead of using the development fallback in `config.py`.
2. Add login rate-limiting, HTTPS/TLS with `SESSION_COOKIE_SECURE=True`, and institutional SSO.
3. Move uploaded files and SQLite/PostgreSQL data to managed backups and antivirus/content scanning for uploads.
