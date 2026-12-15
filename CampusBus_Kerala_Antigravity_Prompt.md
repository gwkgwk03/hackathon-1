# CampusBus Kerala — Google Antigravity Master Prompt

> **Project goal:** Build a beginner-friendly hackathon MVP for discovering public, private, and participating college bus routes and schedules in Kerala.
>
> **Recommended scope:** Design for future Kerala-wide coverage, but demonstrate a small, verified set of routes in one district first.

Copy the prompt in **Section 1** into Google Antigravity.

---

## 1. Master prompt for Google Antigravity

```text
# PROJECT: CampusBus Kerala – Unified Public and Private Bus Information Platform

Act as a senior full-stack developer, software architect, UI/UX designer, and beginner-friendly programming mentor.

I am a beginner participating in a hackathon. Help me develop a working web application called CampusBus Kerala.

Do not just explain the project. Create the project files, implement the features, run the application, test it, identify errors, and fix them.

Explain important implementation decisions in simple language because I am learning programming.

## 1. PROJECT OVERVIEW

CampusBus Kerala is a centralized bus information platform that helps college students, day scholars, faculty members, and other commuters in Kerala discover public and private bus services.

The application should help users find:
- Available bus routes.
- Bus stops and boarding points.
- Bus departure timings.
- Destination information.
- Alternative bus routes.
- Public and private bus service information.
- College bus information where data is available.

The long-term vision is to support the entire state of Kerala.

For the hackathon MVP, start with a limited set of routes in one district, such as Thiruvananthapuram.

## 2. PROBLEM STATEMENT

Students and faculty members can face difficulties discovering suitable buses, identifying boarding points, finding schedules, and comparing alternative bus services.

Transport information may be scattered across different sources.

Our platform aims to centralize available and verified bus information in one easy-to-use application.

Do not claim that existing applications completely fail to solve this problem. Present our project as an additional campus-focused transport information solution.

## 3. TECHNOLOGY STACK

Use beginner-friendly and free technologies.

Frontend:
- HTML5
- CSS3
- JavaScript
- Bootstrap 5 or simple responsive CSS

Backend:
- Python
- Flask

Database:
- SQLite

Maps:
- Leaflet.js
- OpenStreetMap

Development:
- Visual Studio Code or Antigravity
- Python virtual environment
- Git for version control

Avoid paid APIs and paid subscriptions.

Do not introduce React, complex microservices, AI models, or unnecessary technologies unless they become genuinely necessary.

## 4. USER ROLES

Create two main user roles.

A. Regular User:
- Student
- Faculty
- General commuter

B. Administrator:
- Add bus routes.
- Edit bus details.
- Add bus stops.
- Update bus timings.
- Manage public and private bus records.
- Mark outdated information.
- Verify submitted information.

Implement simple authentication only if it does not delay the core MVP.

## 5. CORE FEATURES

### Feature 1: Homepage

Create a modern homepage with:
- Project name: CampusBus Kerala.
- Tagline: "Your Route. Your Bus. Your Time."
- Starting location input.
- Destination input.
- Travel date.
- Optional preferred arrival time.
- Bus category selection:
  - All buses
  - KSRTC / public buses
  - Private buses
  - College buses
- Search button.

### Feature 2: Bus Route Search

Users should be able to:
1. Enter their starting locality.
2. Enter their destination.
3. Select a bus category.
4. View matching bus routes.
5. See the available bus stops.
6. View scheduled departure times.
7. Compare different routes.

Search results should display:
- Bus operator name.
- Bus type.
- Route name.
- Starting point.
- Destination.
- Intermediate stops.
- Scheduled departure time.
- Scheduled arrival time, if available.
- Estimated duration, if supported by the data.
- Information source.
- Last verified date.

Do not invent bus timings, operators, routes, or live arrival estimates.

### Feature 3: Public and Private Bus Support

The system must support multiple transport categories.

Public:
- Kerala KSRTC.
- KSRTC Swift.
- Other participating public transport services.

Private:
- Private stage carriage buses.
- Participating private intercity operators.

College:
- College-owned buses.
- Contracted college transport.

Use a common database structure so that all operators can be searched through the same interface.

Do not assume every operator provides live GPS or official timetable APIs.

### Feature 4: Interactive Bus Route Map

Use Leaflet and OpenStreetMap.

Display:
- Bus stops.
- Starting point.
- Destination.
- Available route lines, when route geometry exists.

If geographical coordinates are unavailable, show the route as a list instead of inventing map locations.

Include OpenStreetMap attribution.

### Feature 5: Admin Dashboard

Create a simple admin dashboard.

Admin should be able to:
- Add a new bus.
- Add a new route.
- Add bus stops.
- Add and update timings.
- Select public/private/college category.
- Update the source of information.
- Set the last verified date.
- Mark routes as active or inactive.

Add basic validation to avoid duplicate or incomplete records.

### Feature 6: Data Freshness and Reliability

Every bus schedule must have:
- Information source.
- Last updated date.
- Verification status.
- Operator category.

Display clear labels:
- Verified schedule.
- Community submitted.
- Needs verification.
- Outdated information.

Never display scheduled information as live tracking.

### Feature 7: Future Community Updates

Prepare the architecture for future additions such as:
- Users reporting bus delays.
- Users suggesting route corrections.
- Users reporting service changes.

For the first MVP, this feature can be optional.

## 6. DATABASE DESIGN

Use SQLite.

Create these tables:
1. users
2. operators
3. buses
4. routes
5. bus_stops
6. route_stops
7. bus_schedules
8. service_days
9. data_sources
10. community_reports

Suggested fields:

Operators:
- operator_id
- operator_name
- operator_type
- contact_information

Buses:
- bus_id
- operator_id
- registration_number (optional)
- bus_name
- bus_category
- active_status

Routes:
- route_id
- bus_id
- source
- destination
- route_description
- verification_status

Bus stops:
- stop_id
- stop_name
- latitude
- longitude

Route stops:
- route_stop_id
- route_id
- stop_id
- stop_order

Bus schedules:
- schedule_id
- route_id
- stop_id
- departure_time
- arrival_time (optional)
- service_day
- last_verified_date
- data_source_id

You may improve the database structure when needed, but explain the reason. Use appropriate primary keys, foreign keys, and indexes.

## 7. FREE DATA SOURCES

Investigate these resources before implementing data import:

- Kerala MVD: https://mvd.kerala.gov.in/
- Kerala KSRTC: https://onlineksrtcswift.com/
- Kochi Metro: https://kochimetro.org/
- GTFS documentation: https://gtfs.org/
- OpenStreetMap: https://www.openstreetmap.org/
- Leaflet: https://leafletjs.com/

Investigate whether relevant public or private bus route datasets are available.

Check licensing, update frequency, coverage, and permission before importing.

If reliable data is unavailable, create a small sample dataset clearly marked DEMO DATA.

Never present sample data as verified real-world information.

Do not scrape websites without checking their terms and permissions.

## 8. USER INTERFACE DESIGN

Create a professional, modern, mobile-responsive application.

Design preferences:
- Clean white background.
- Blue and green accent colors.
- Easy-to-read typography.
- Simple navigation.
- Attractive bus cards.
- Search interface prominently displayed.
- Responsive desktop and mobile layouts.
- Clear distinction between public and private buses.

Pages required:
1. Home page.
2. Bus search results.
3. Route details.
4. Interactive map.
5. Admin login.
6. Admin dashboard.
7. About the project.

Use intuitive icons and simple navigation.

## 9. PROJECT STRUCTURE

Create a well-organized folder structure.

Suggested structure:

campusbus-kerala/
    app.py
    config.py
    requirements.txt
    database/
        schema.sql
        seed.py
    models/
    routes/
    templates/
        base.html
        index.html
        results.html
        route_details.html
        login.html
        admin_dashboard.html
    static/
        css/
            style.css
        js/
            app.js
    instance/
    README.md

You may adjust this structure when necessary.

## 10. IMPLEMENTATION PROCESS

Work in small stages.

Stage 1: Project setup
- Create the project folder.
- Create the virtual environment.
- Install dependencies.
- Create the Flask application.
- Configure SQLite.

Stage 2: Database
- Create database tables.
- Insert clearly labelled demo records.
- Verify database relationships.

Stage 3: Frontend
- Build homepage.
- Build search form.
- Build results page.
- Build route details page.

Stage 4: Backend
- Implement route search.
- Implement category filtering.
- Implement timetable filtering.
- Connect backend to database.

Stage 5: Maps
- Integrate Leaflet.
- Display available bus stops.
- Draw route lines only when valid coordinates and route geometry are available.

Stage 6: Admin
- Build admin authentication.
- Implement route and timetable management.
- Add verification and source management.

Stage 7: Testing
- Test search functionality.
- Test public/private filtering.
- Test invalid inputs.
- Test database operations.
- Test mobile responsiveness.
- Fix errors.

Stage 8: Final preparation
- Write README.md.
- Add installation instructions.
- Explain project architecture.
- Prepare demo records.
- Prepare hackathon presentation points.

## 11. IMPORTANT RULES FOR AI DEVELOPMENT

Since I am a beginner:

1. Do not create the entire project in one complicated step.
2. Implement one stage at a time.
3. Explain every important file.
4. Tell me exactly which commands to run.
5. Do not assume I know Python, Flask, SQL, or JavaScript.
6. If errors occur, diagnose and fix them.
7. Do not leave important buttons non-functional.
8. Do not use paid APIs.
9. Do not fabricate real-world bus information.
10. Do not claim live GPS functionality unless it is genuinely integrated and tested.
11. Keep the code simple and maintainable.
12. Test every major feature before moving to the next stage.

When using terminal commands or modifying files, explain what you are doing before proceeding.

Ask for my approval before destructive file operations, installing unexpected dependencies, or making significant architectural changes.

## 12. EXPECTED FINAL DELIVERABLE

I want a functioning MVP where a user can:
1. Open CampusBus Kerala.
2. Enter a starting location.
3. Enter a destination.
4. Select public, private, or all buses.
5. Search available routes.
6. View stops and scheduled timings.
7. View the route on a map where valid geographical data exists.

An administrator should be able to add and update bus information.

The final application should be runnable locally and suitable for a live hackathon demonstration.

## YOUR FIRST TASK

Do not start coding immediately.

First:
1. Analyze the project requirements.
2. Explain the architecture in beginner-friendly language.
3. Show the proposed folder structure.
4. Identify the minimum features required for a hackathon MVP.
5. Identify the free dependencies.
6. Explain the limitations and data requirements.
7. Present the implementation plan.

Then wait for my approval before beginning Stage 1.
```

---

## 2. How to use this prompt in Antigravity

1. Open [Google Antigravity](https://antigravity.google/).
2. Create a project folder named `campusbus-kerala`.
3. Open the Agent interface.
4. Copy the complete master prompt above and paste it into the Agent.
5. Review the proposed architecture and folder structure.
6. Approve the first implementation stage only after you understand the plan.
7. Run and test each feature before moving to the next stage.

## 3. Useful follow-up prompts

Use these individually as the project progresses.

| Task | Follow-up prompt |
|---|---|
| Fix errors | Inspect the application, identify errors and fix them without breaking existing features. |
| Improve UI | Make the application look like a professional modern transport platform. |
| Add bus data | Help me import and validate a legally reusable Kerala bus dataset. |
| Improve search | Make route search support intermediate stops and public/private bus filtering. |
| Test application | Test every user workflow and provide a list of passed and failed tests. |
| Prepare demo | Create a realistic hackathon demonstration using clearly labelled sample data. |

## 4. Hackathon MVP checklist

### Build first
- [ ] Homepage and search form
- [ ] Public and private bus categories
- [ ] Bus route database
- [ ] Timetable search
- [ ] Route details
- [ ] Admin dashboard
- [ ] Basic map

### Build later
- [ ] Live GPS tracking
- [ ] AI arrival predictions
- [ ] Community bus updates
- [ ] Push notifications
- [ ] Full Kerala coverage

## 5. Final advice

A working application with 20 accurate, verified routes is stronger than a beautiful application claiming to track thousands of buses without actual data.

Start with a small, reliable public-and-private bus search in one district. Expand only after the MVP works.
