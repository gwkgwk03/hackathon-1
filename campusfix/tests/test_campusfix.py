"""Comprehensive automated tests for CampusFix RBAC, uploads, history, and workflows."""

import io
import tempfile
import unittest
from pathlib import Path

from app import create_app
from database.seed import seed_database


class CampusFixStandaloneTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        tmp_path = Path(self.tmp.name)
        self.db_path = tmp_path / "test_campusfix.db"
        self.upload_dir = tmp_path / "uploads"
        seed_database(self.db_path, reset=True)

        self.app = create_app(
            {
                "TESTING": True,
                "DATABASE_PATH": self.db_path,
                "UPLOAD_FOLDER": self.upload_dir,
            }
        )
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _csrf(self, path: str = "/login") -> str:
        html = self.client.get(path, follow_redirects=True).get_data(as_text=True)
        marker = 'name="csrf_token" value="'
        return html.split(marker, 1)[1].split('"', 1)[0]

    def _login(self, email: str, password: str = "DemoUser!123") -> None:
        token = self._csrf("/login")
        resp = self.client.post(
            "/login",
            data={"csrf_token": token, "email": email, "password": password},
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)

    def _logout(self) -> None:
        token = self._csrf("/")
        self.client.post("/logout", data={"csrf_token": token}, follow_redirects=True)

    def test_private_pages_redirect_logged_out_users(self) -> None:
        for path in ["/", "/submit", "/staff", "/admin", "/complaints/CF-2026-0001"]:
            resp = self.client.get(path)
            self.assertEqual(resp.status_code, 302, f"Expected redirect for logged-out {path}")

    def test_login_logout_all_four_roles(self) -> None:
        for email, pw in [
            ("asha.student@demo.campus", "DemoUser!123"),
            ("meera.faculty@demo.campus", "DemoUser!123"),
            ("elec.staff@demo.campus", "DemoUser!123"),
            ("admin@demo.campus", "DemoAdmin!123"),
        ]:
            self._login(email, pw)
            resp = self.client.get("/", follow_redirects=True)
            self.assertEqual(resp.status_code, 200)
            self._logout()

    def test_student_and_faculty_cannot_view_others_complaints(self) -> None:
        # CF-2026-0001 belongs to Asha; CF-2026-0002 belongs to Dr. Meera
        self._login("rahul.student@demo.campus")
        self.assertEqual(self.client.get("/complaints/CF-2026-0001").status_code, 403)
        self.assertEqual(self.client.get("/complaints/CF-2026-0002").status_code, 403)
        self._logout()

        self._login("meera.faculty@demo.campus")
        self.assertEqual(self.client.get("/complaints/CF-2026-0001").status_code, 403)
        self.assertEqual(self.client.get("/complaints/CF-2026-0002").status_code, 200)

    def test_staff_department_isolation(self) -> None:
        # IT staff cannot view or modify Electrical complaint CF-2026-0001
        self._login("it.staff@demo.campus")
        self.assertEqual(self.client.get("/complaints/CF-2026-0001").status_code, 403)
        token = self._csrf("/staff")
        upd = self.client.post(
            "/complaints/CF-2026-0001/staff-update",
            data={"csrf_token": token, "status": "Resolved", "note": "Trying unauthorized update"},
        )
        self.assertEqual(upd.status_code, 403)

    def test_invalid_form_and_invalid_image_rejected(self) -> None:
        self._login("asha.student@demo.campus")
        token = self._csrf("/submit")
        bad_form = self.client.post(
            "/submit",
            data={
                "csrf_token": token,
                "title": "Bad",
                "category": "Electrical",
                "location": "Room 1",
                "description": "Too short",
            },
        )
        self.assertIn("Title must be at least 5 characters", bad_form.get_data(as_text=True))

        bad_img = self.client.post(
            "/submit",
            data={
                "csrf_token": token,
                "title": "Spoofed image file test",
                "category": "Electrical",
                "location": "Block A",
                "description": "Testing spoofed extension upload validation.",
                "image": (io.BytesIO(b"plain text disguised as png"), "fake.png"),
            },
            content_type="multipart/form-data",
        )
        self.assertIn("does not match a valid image format", bad_img.get_data(as_text=True))

    def test_full_complaint_admin_staff_resolution_confirmation_workflow(self) -> None:
        # 1. Student submits complaint with valid PNG
        self._login("asha.student@demo.campus")
        t1 = self._csrf("/submit")
        png_data = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
        sub = self.client.post(
            "/submit",
            data={
                "csrf_token": t1,
                "title": "Broken tube light in Lab 4",
                "category": "Electrical",
                "location": "Science Block, Lab 4",
                "description": "Main overhead tube light flickers continuously.",
                "image": (io.BytesIO(png_data), "light.png"),
            },
            content_type="multipart/form-data",
            follow_redirects=True,
        )
        self.assertEqual(sub.status_code, 200)
        html = sub.get_data(as_text=True)
        self.assertIn("CF-", html)
        ref_id = html.split("Reference ID: ")[1].split("<")[0].strip()
        self._logout()

        # 2. Admin assigns to Electrical with High priority
        self._login("admin@demo.campus", "DemoAdmin!123")
        t2 = self._csrf(f"/complaints/{ref_id}")
        adm = self.client.post(
            f"/complaints/{ref_id}/admin-update",
            data={
                "csrf_token": t2,
                "assigned_department": "Electrical",
                "assigned_staff_id": "",
                "priority": "High",
                "status": "Assigned",
                "note": "Assigned to Electrical team.",
            },
            follow_redirects=True,
        )
        self.assertIn("Assigned to Electrical team.", adm.get_data(as_text=True))
        self._logout()

        # 3. Electrical Staff marks Resolved
        self._login("elec.staff@demo.campus")
        t3 = self._csrf(f"/complaints/{ref_id}")
        st = self.client.post(
            f"/complaints/{ref_id}/staff-update",
            data={"csrf_token": t3, "status": "Resolved", "note": "Replaced starter and tube."},
            follow_redirects=True,
        )
        self.assertIn("Replaced starter and tube.", st.get_data(as_text=True))
        self._logout()

        # 4. Student reopens ("Still Not Resolved"), Staff resolves again, Student confirms
        self._login("asha.student@demo.campus")
        t4 = self._csrf(f"/complaints/{ref_id}")
        reopen = self.client.post(
            f"/complaints/{ref_id}/confirm",
            data={"csrf_token": t4, "decision": "reopen", "note": "Still flickering at switch."},
            follow_redirects=True,
        )
        self.assertIn("In Progress", reopen.get_data(as_text=True))
        self._logout()

        self._login("elec.staff@demo.campus")
        t5 = self._csrf(f"/complaints/{ref_id}")
        self.client.post(
            f"/complaints/{ref_id}/staff-update",
            data={"csrf_token": t5, "status": "Resolved", "note": "Replaced wall switch too."},
            follow_redirects=True,
        )
        self._logout()

        self._login("asha.student@demo.campus")
        t6 = self._csrf(f"/complaints/{ref_id}")
        conf = self.client.post(
            f"/complaints/{ref_id}/confirm",
            data={"csrf_token": t6, "decision": "confirm", "note": "Working properly now."},
            follow_redirects=True,
        )
        self.assertIn("Confirmed Resolved", conf.get_data(as_text=True))
        self.assertIn("Working properly now.", conf.get_data(as_text=True))

    def test_mounted_prefix_routing_and_login_redirect(self) -> None:
        red = self.client.get("/campusfix/submit")
        self.assertEqual(red.status_code, 302)
        self.assertIn("/campusfix/login", red.headers["Location"])

        login_page = self.client.get("/campusfix/login")
        self.assertEqual(login_page.status_code, 200)
        self.assertIn('href="/campusfix/static/css/style.css"', login_page.get_data(as_text=True))

    def test_bottom_site_feedback_submission(self) -> None:
        token = self._csrf("/login")
        resp = self.client.post(
            "/feedback",
            data={
                "csrf_token": token,
                "next_path": "/login",
                "name": "Meera",
                "rating": "5",
                "message": "Fast complaint submission and status tracking.",
            },
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Your feedback has been saved", resp.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
