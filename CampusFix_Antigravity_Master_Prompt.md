# CampusFix — Antigravity Build Prompt

Copy the full prompt in the next section into Google Antigravity. Run it from the root folder of a new or existing project.

---

## MASTER PROMPT

Act as a senior full-stack engineer, product designer, QA engineer, and technical lead working with a beginner hackathon team.

Build **CampusFix**, a simple, reliable, responsive web application for reporting and managing everyday college facility and service problems. The users are students, faculty, and the college staff responsible for handling complaints.

Your priority is a **complete, working minimum viable product (MVP)**. Do not add unnecessary features, complicated architecture, paid services, or AI features. Do not pretend a feature works if it is only a placeholder.

## 1. Before coding

1. Inspect the current project folder and identify its existing files, framework, and setup.
2. If the folder already contains a project, preserve useful working code and explain any significant changes before making them.
3. If it is empty, create the project using the stack below.
4. Write a short implementation plan and list the files you intend to create or modify.
5. If a critical requirement is genuinely ambiguous, ask one concise question. Otherwise, use the defaults in this prompt and continue.
6. Work in small stages. After each stage, run the relevant checks and fix errors before moving on.

Do not stop after producing a plan. Implement and test the application.

## 2. Required technology

Use this beginner-friendly, no-paid-API stack:

- Backend: Python with Flask.
- Database: SQLite.
- Frontend: HTML, CSS, and vanilla JavaScript.
- Templates: Flask/Jinja templates.
- Charts: Do not add charts unless the core workflow is complete. If a simple chart is useful, use Chart.js from its free public CDN; the app must still work without it.
- Image uploads: local project storage for the prototype.

Use stable, compatible package versions. Keep the project easy to run on a normal laptop.

Do not use:
- Paid APIs or paid services.
- OpenAI or other AI APIs.
- Firebase, Supabase, or a cloud database.
- A complex frontend framework.
- Real payment, SMS, email, or push-notification integrations.
- External maps or geolocation services.

The app must run locally without secret keys or paid accounts.

## 3. Users and permissions

Implement these four roles:

1. **Student** — can create complaints and view only their own complaints.
2. **Faculty** — can create complaints and view only their own complaints.
3. **Staff** — can view complaints assigned to their department and update their status.
4. **Admin** — can view all complaints, assign a department and staff member, change priority, and manage complaint status.

Enforce permissions on the server, not only by hiding buttons in the interface. A user must not be able to access another user's complaint by changing an ID in the URL.

For the hackathon prototype, provide a safe way to create demo accounts or seed clearly labelled sample accounts. Do not include real college or personal data. Store passwords as secure hashes; never store plain-text passwords.

## 4. Core features — build only these

### A. Authentication
- Login and logout.
- Role-based access.
- Password hashing.
- Clear validation and helpful error messages.
- Protect all private pages from logged-out users.

Registration is optional. If implemented, do not allow users to register themselves as Admin or Staff. Prefer admin-created staff accounts or seeded demo accounts.

### B. Submit a complaint
Students and faculty must be able to:
- Enter a short title.
- Describe the issue.
- Select a category.
- Select a campus location/building/room using a simple text field or predefined list.
- Optionally attach one image.
- Submit the complaint.

Use these initial categories:
- Electrical
- Water
- Cleanliness
- Classroom
- Laboratory
- Library
- Internet
- Furniture
- Other

Validate required fields and reasonable text lengths. Restrict image uploads to safe image types and a reasonable file size. Generate a unique, readable complaint reference ID. Do not trust a filename supplied by the user.

### C. Complaint tracking
A student or faculty member must be able to:
- See their own complaints in a list.
- Search or filter by reference ID or status if straightforward.
- Open a complaint details page.
- See its current status, priority, assigned department, submission date, and status history.

Use these statuses:
- Submitted
- Assigned
- In Progress
- Resolved
- Rejected

Show status changes clearly. Do not let a student or faculty member change the status themselves.

### D. Staff workspace
Staff must be able to:
- See complaints assigned to their department.
- Open complaint details.
- Update status to In Progress or Resolved.
- Add a short work/update note.

Staff must not be able to view or change complaints outside their department unless explicitly assigned by the admin.

### E. Admin dashboard
Admin must be able to:
- View all complaints.
- Filter by status, category, priority, and department.
- Open complaint details.
- Assign a complaint to a department and, where available, a staff member.
- Set priority to Low, Medium, or High.
- Update status.
- View a simple count of total, pending, in-progress, and resolved complaints.

Use a small, predefined list of departments for the demo, such as Electrical, Maintenance, Housekeeping, IT Support, and Administration. Make the list easy to edit in one place.

### F. Resolution confirmation
When staff marks a complaint as Resolved:
- Record who made the change and when.
- Show the resolution note to the person who submitted it.
- Allow the submitter to confirm whether the issue is resolved, or report that it is still not resolved.
- If the submitter reports it is not resolved, return it to In Progress and record that action in the history.

Keep this workflow simple. Do not build a complicated rating or feedback system.

## 5. Interface and usability

Create a clean, modern, accessible interface suitable for a college.

Requirements:
- Responsive layout for mobile phones, tablets, and laptops.
- Clear navigation based on the logged-in role.
- Consistent buttons, forms, spacing, typography, and status badges.
- Readable contrast and visible keyboard focus.
- Helpful empty states when there are no complaints.
- Confirmation before important actions such as rejecting a complaint.
- Clear success and error messages.
- Avoid clutter, excessive animations, and decorative features that make the app harder to use.

The main user journey should be obvious:

**Log in → Submit complaint → Receive reference ID → Track progress → Confirm resolution.**

The admin/staff journey should be:

**Log in → View assigned/all complaints → Assign or update → Add note → Resolve.**

Do not use fake buttons, dead links, or UI controls that do nothing.

## 6. Database and data integrity

Use SQLite with a clear schema. At minimum, store:

- Users: ID, name, email or username, password hash, role, department if applicable.
- Complaints: ID, reference ID, submitter ID, title, description, category, location, image filename if present, priority, status, assigned department, assigned staff ID, created timestamp, updated timestamp.
- Complaint history: complaint ID, actor ID, previous status, new status, note, timestamp.

Use foreign keys and enable SQLite foreign-key enforcement. Use parameterized database queries or a safe ORM approach. Do not build SQL queries by concatenating user input.

Store timestamps consistently and display them in a readable local format. Preserve the complaint history rather than overwriting past updates.

## 7. Security and reliability

Implement sensible prototype-level security:
- Password hashing.
- Server-side role and ownership checks on every protected action.
- CSRF protection for forms that change data.
- Input validation and output escaping.
- Secure handling of uploaded images: allow only supported image formats, impose a size limit, generate safe filenames, and prevent path traversal.
- Do not expose password hashes or secret configuration in pages or logs.
- Use environment variables for the Flask secret key, with a clearly documented local-development fallback that must be changed before deployment.
- Use safe error handling; do not show stack traces to normal users.
- Do not commit real credentials or personal data.

Do not describe this hackathon prototype as production-ready. Clearly document what would need further security review before real college deployment.

## 8. Testing — mandatory

Before declaring the project complete:

1. Install dependencies using the documented command.
2. Initialize the database from a clean state.
3. Run the application.
4. Test login and logout for each role.
5. Test complaint creation and reference ID generation.
6. Verify students and faculty cannot see other users' complaints.
7. Verify staff cannot access complaints outside their department.
8. Verify admin can assign and update complaints.
9. Test the full status history and resolution-confirmation workflow.
10. Test invalid form data and invalid image uploads.
11. Check the browser console and server output for errors.
12. Fix all errors found and repeat the relevant tests.

Create automated tests for the most important permissions and complaint workflows if practical. At minimum, provide a clear manual test checklist.

Never claim tests passed unless you actually ran them. Clearly report any test that could not be run and why.

## 9. Deliverables

The finished project must include:

- Working source code.
- `requirements.txt`.
- A clear `README.md` with setup and run instructions.
- Database initialization or seed script.
- Demo account instructions and credentials for local demonstration only.
- A short feature list.
- A manual testing checklist.
- A brief explanation of the database tables and role permissions.
- A section listing limitations and what should be improved before real deployment.

The README must explain commands for:
1. Creating and activating a Python virtual environment.
2. Installing dependencies.
3. Initializing/seeding the database.
4. Starting the Flask app.
5. Opening the local app in a browser.

Use commands appropriate for both Windows and macOS/Linux where they differ.

## 10. Strict scope control

Do not add these unless the core application is complete and tested:
- AI chatbot or AI categorization.
- Anonymous complaints.
- Live notifications.
- Email or SMS.
- GPS tracking or maps.
- Social feed or comments.
- Complex analytics.
- Mobile app packaging.
- Multi-college support.
- Payment or attendance features.

If time is short, prioritize in this order:

1. Login and role permissions.
2. Complaint submission and database storage.
3. Admin assignment and status updates.
4. Student/faculty tracking.
5. Staff workspace.
6. Resolution confirmation.
7. Visual polish.

A small, fully working application is better than a large, incomplete one.

## 11. Final report to the team

When implementation and testing are finished, provide:

- What was built.
- Exact commands to run it.
- Demo login details.
- Main files and their purpose.
- Tests actually performed and their results.
- Known bugs or limitations.
- Any manual steps still required.

Be honest about unfinished work. Do not silently skip requirements. Do not rewrite working parts unnecessarily. Keep the code readable and explain important decisions in beginner-friendly language.

**Start by inspecting the project folder, then create the implementation plan and build CampusFix.**
