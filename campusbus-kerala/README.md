# CampusBus Kerala — Unified Public, Private & College Bus Discovery

> **"Your Route. Your Bus. Your Time."**

A beginner-friendly hackathon MVP built with **Python, Flask, SQLite, HTML5/CSS3, Vanilla JavaScript, and Leaflet.js + OpenStreetMap** (zero paid APIs).

---

## Quick Start

### 1. Create and Activate a Virtual Environment

**Windows (PowerShell):**
```powershell
cd campusbus-kerala
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**macOS / Linux:**
```bash
cd campusbus-kerala
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Initialize & Seed Demo Data
```bash
python database/seed.py --reset
```

### 4. Run the Application
```bash
python app.py
```
Open **http://127.0.0.1:5001** in your browser.

### 5. Run Automated Tests
```bash
python -m unittest discover -s tests -v
```

---

## Demo Admin Credentials
- **Login URL:** `http://127.0.0.1:5001/admin/login`
- **Email:** `admin@campusbus.demo`
- **Password:** `DemoAdmin!123`

---

## Architecture & Database Schema (10 Tables)
- `users`: Admin and regular commuter accounts (Werkzeug hashed passwords).
- `operators` & `buses`: Public (`KSRTC / Public`), `Private`, and `College` operators stored in one unified structure.
- `routes`, `bus_stops`, `route_stops`: Ordered route-stop sequences with optional lat/lng coordinates.
- `bus_schedules`, `service_days`, `data_sources`: Stop departure/arrival timings linked to source and `last_verified_date`.
- `community_reports`: Stores commuter delay/correction notes for admin review.

---

## Data Limitations & Hackathon Presentation Notes
- All initial routes represent clearly labelled `DEMO DATA` along a sample **Thiruvananthapuram** corridor.
- Schedules represent stored timetable records, **not live GPS tracking**.
- Routes without stop coordinates (such as Route 5) automatically render as an ordered list without inventing map pins.
