"""Automated tests for CampusFix RBAC, ownership, uploads, and resolution workflow."""

import io
import tempfile
import unittest
from pathlib import Path

from app import create_app
from database.seed import seed_database


class CampusFixTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        tmp_path = Path(self.tmp_dir.name)
        self.db_path = tmp_path / "test_campus.db"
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
        self.tmp_dir.cleanup()

    def _get_csrf(self, path: str = "/login") -> str:
        resp = self.client.get(path)
        html = resp.get_data(as_text=True)
        marker = 'name="csrf_token" value="'
        start = html.index(marker) + len(marker)
        end = html.index('"', start)
        return html[start:end]

    def _login(self, email: str, password: str = "DemoUser!123") -> None:
        token = self._get_csrf("/login")
        resp = self.client.post(
            "/login",
            data={"csrf_token": token, "email": email, "password": password},
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)

    def test_student_cannot_view_other_students_complaint(self) -> None:
        # Asha owns CF-2026-0001; Rahul owns CF-2026-0003
        self._login("rahul.student@demo.campus")
        resp = self.client.get("/fix/complaints/CF-2026-0001")
        self.assertEqual(resp.status_code, 403)

    def test_staff_cannot_access_other_department_complaint(self) -> None:
        # IT staff cannot open Electrical complaint CF-2026-0001
        self._login("it.staff@demo.campus")
        resp = self.client.get("/fix/complaints/CF-2026-0001")
        self.assertEqual(resp.status_code, 403)

    def test_submit_complaint_with_invalid_image_rejected(self) -> None:
        self._login("asha.student@demo.campus")
        token = self._get_csrf("/fix/submit")
        resp = self.client.post(
            "/fix/submit",
            data={
                "csrf_token": token,
                "title": "Broken desk in Room 101",
                "category": "Furniture",
                "location": "Block A Room 101",
                "description": "One leg of the front desk is loose and wobbling.",
                "image": (io.BytesIO(b"not-a-real-image"), "bad.png"),
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("does not match a supported image format", resp.get_data(as_text=True))

    def test_submit_valid_complaint_and_png_upload(self) -> None:
        self._login("asha.student@demo.campus")
        token = self._get_csrf("/fix/submit")
        png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
        resp = self.client.post(
            "/fix/submit",
            data={
                "csrf_token": token,
                "title": "Lab chair damaged",
                "category": "Furniture",
                "location": "CS Lab 1",
                "description": "Chair height lever is broken and unsafe to sit on.",
                "image": (io.BytesIO(png_bytes), "chair.png"),
            },
            content_type="multipart/form-data",
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        body = resp.get_data(as_text=True)
        self.assertIn("CF-", body)
        self.assertIn("Lab chair damaged", body)

    def test_resolution_reopen_and_confirm_workflow(self) -> None:
        # CF-2026-0002 is submitted by Dr. Meera and currently Resolved
        self._login("meera.faculty@demo.campus")
        token = self._get_csrf("/fix/complaints/CF-2026-0002")
        reopen_resp = self.client.post(
            "/fix/complaints/CF-2026-0002/confirm",
            data={"csrf_token": token, "decision": "reopen", "note": "Wi-Fi still drops."},
            follow_redirects=True,
        )
        self.assertEqual(reopen_resp.status_code, 200)
        self.assertIn("In Progress", reopen_resp.get_data(as_text=True))
        self.assertIn("Wi-Fi still drops.", reopen_resp.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
