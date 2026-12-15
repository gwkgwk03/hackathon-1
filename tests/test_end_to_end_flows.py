"""End-to-end workflow tests across Hub, CampusFix, CampusBus Admin, and Skill Exchange."""

import tempfile
import unittest
from pathlib import Path

from app import create_app
from database.seed import seed_database


class EndToEndWorkflowTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp_dir.name) / "e2e_campus.db"
        seed_database(self.db_path, reset=True)
        self.app = create_app({"TESTING": True, "DATABASE_PATH": self.db_path})
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def _csrf(self, path: str) -> str:
        html = self.client.get(path).get_data(as_text=True)
        marker = 'name="csrf_token" value="'
        return html.split(marker, 1)[1].split('"', 1)[0]

    def _login(self, email: str, password: str) -> None:
        token = self._csrf("/login")
        resp = self.client.post(
            "/login",
            data={"csrf_token": token, "email": email, "password": password},
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)

    def test_public_pages_render_cleanly(self) -> None:
        for path in ["/", "/login", "/register", "/bus/", "/bus/results", "/bus/map", "/bus/about", "/skills/"]:
            resp = self.client.get(path)
            self.assertEqual(resp.status_code, 200, f"Expected 200 on {path}")
        home_html = self.client.get("/").get_data(as_text=True)
        for expected in [
            "CampusFix",
            "CampusBus Kerala",
            "Campus Skill Exchange",
            "/campusbus-kerala/",
            "/campus-skill-exchange/",
            "/campusfix/",
        ]:
            self.assertIn(expected, home_html)

        status_resp = self.client.get("/services/status")
        self.assertEqual(status_resp.status_code, 200)
        status_json = status_resp.get_json()
        self.assertIn("campusbus-kerala", status_json)
        self.assertIn("campus-skill-exchange", status_json)
        self.assertIn("campusfix", status_json)

    def test_campusfix_admin_assign_and_staff_resolve(self) -> None:
        # Admin assigns CF-2026-0003 (Submitted) to Electrical
        self._login("admin@demo.campus", "DemoAdmin!123")
        token = self._csrf("/fix/complaints/CF-2026-0003")
        resp = self.client.post(
            "/fix/complaints/CF-2026-0003/admin-update",
            data={
                "csrf_token": token,
                "assigned_department": "Electrical",
                "assigned_staff_id": "",
                "priority": "High",
                "status": "Assigned",
                "note": "Dispatching electrical team.",
            },
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Assigned", resp.get_data(as_text=True))

        # Logout and login as Electrical staff to resolve
        self.client.post("/logout", data={"csrf_token": self._csrf("/fix/admin")})
        self._login("elec.staff@demo.campus", "DemoUser!123")
        staff_token = self._csrf("/fix/complaints/CF-2026-0003")
        resp2 = self.client.post(
            "/fix/complaints/CF-2026-0003/staff-update",
            data={
                "csrf_token": staff_token,
                "status": "Resolved",
                "note": "Replaced faulty valve and cleaned area.",
            },
            follow_redirects=True,
        )
        self.assertEqual(resp2.status_code, 200)
        self.assertIn("Resolved", resp2.get_data(as_text=True))

    def test_campusbus_admin_adds_stop_and_route(self) -> None:
        self._login("admin@demo.campus", "DemoAdmin!123")
        token = self._csrf("/bus/admin")
        resp = self.client.post(
            "/bus/admin",
            data={
                "csrf_token": token,
                "action": "add_stop",
                "stop_name": "Medical College Junction",
                "district": "Thiruvananthapuram",
                "latitude": "8.5231",
                "longitude": "76.9284",
            },
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Medical College Junction", resp.get_data(as_text=True))

    def test_skill_exchange_full_session_lifecycle(self) -> None:
        # Asha requests Python help from Rahul (profile 2) without offering a skill
        self._login("asha.student@demo.campus", "DemoUser!123")

        # Test local rule-based JSON suggest endpoint
        token = self._csrf("/skills/profile")
        sug_resp = self.client.post(
            "/skills/suggest",
            json={"text": "I can help with Canva posters and want to learn beginner Python."},
            headers={"X-CSRF-Token": token},
        )
        self.assertEqual(sug_resp.status_code, 200)
        sug_data = sug_resp.get_json()
        self.assertIn("Poster Design", sug_data["can_teach"])
        self.assertIn("Python", sug_data["want_to_learn"])

        # Send request to Rahul (profile_id=2) with empty offered_skill
        req_token = self._csrf("/skills/matches/2")
        req_resp = self.client.post(
            "/skills/request/2",
            data={
                "csrf_token": req_token,
                "requested_skill": "Python",
                "offered_skill": "",
                "message": "Library study table on Wednesday?",
            },
            follow_redirects=True,
        )
        self.assertEqual(req_resp.status_code, 200)
        self.assertIn("Editable First-Session Outline", req_resp.get_data(as_text=True))

        # Customize session plan
        plan_token = self._csrf("/skills/sessions/1/plan")
        plan_resp = self.client.post(
            "/skills/sessions/1/plan",
            data={
                "csrf_token": plan_token,
                "goal": "Practice Python loops and lists",
                "step1": "Review variables",
                "step2": "Write 3 for-loop exercises",
                "step3": "Q&A",
                "materials": "Laptop",
                "proposed_place": "Central Library Ground Floor",
            },
            follow_redirects=True,
        )
        self.assertEqual(plan_resp.status_code, 200)

        # Mark Completed and leave reflection feedback
        sess_token = self._csrf("/skills/sessions")
        comp_resp = self.client.post(
            "/skills/sessions/1/status",
            data={"csrf_token": sess_token, "status": "Completed"},
            follow_redirects=True,
        )
        self.assertEqual(comp_resp.status_code, 200)
        self.assertIn("Did the session happen?", comp_resp.get_data(as_text=True))

        fb_token = self._csrf("/skills/sessions")
        fb_resp = self.client.post(
            "/skills/sessions/1/feedback",
            data={"csrf_token": fb_token, "did_happen": "1", "improvement_note": "More time for exercises."},
            follow_redirects=True,
        )
        self.assertEqual(fb_resp.status_code, 200)
        self.assertIn("Session feedback recorded", fb_resp.get_data(as_text=True))

    def test_bottom_site_feedback_submission(self) -> None:
        token = self._csrf("/")
        resp = self.client.post(
            "/feedback",
            data={
                "csrf_token": token,
                "next_path": "/",
                "name": "Asha",
                "module": "CampusBus Kerala",
                "rating": "5",
                "message": "Love the holiday theme and bus search!",
            },
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Your site feedback has been recorded", resp.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
