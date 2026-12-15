"""Automated tests for CampusBus Kerala search, map fallback, and admin CRUD."""

import tempfile
import unittest
from pathlib import Path

from app import create_app
from database.seed import seed_database


class CampusBusTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp_dir.name) / "test_bus.db"
        seed_database(self.db_path, reset=True)
        self.app = create_app({"TESTING": True, "DATABASE_PATH": self.db_path})
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def test_intermediate_stop_search_and_category_filter(self) -> None:
        # Pattom -> CET College Gate is served by KSRTC and College shuttle on Weekday
        resp = self.client.get(
            "/bus/results?origin=Pattom&destination=CET+College+Gate&travel_date=2026-12-15&category=College"
        )
        self.assertEqual(resp.status_code, 200)
        html = resp.get_data(as_text=True)
        self.assertIn("Thampanoor - CET College Morning Bus", html)
        self.assertNotIn("Thampanoor - Technopark via Sreekaryam", html)

    def test_missing_coordinates_fallback_shows_list_without_map(self) -> None:
        # Route 4 is the Hostel Annex route without coordinates
        resp = self.client.get("/bus/routes/4")
        self.assertEqual(resp.status_code, 200)
        html = resp.get_data(as_text=True)
        self.assertIn("List View Only", html)
        self.assertNotIn('id="route-map"', html)

    def test_route_with_coordinates_renders_leaflet_map(self) -> None:
        resp = self.client.get("/bus/routes/1")
        self.assertEqual(resp.status_code, 200)
        html = resp.get_data(as_text=True)
        self.assertIn('id="route-map"', html)
        self.assertIn("OpenStreetMap", html)

    def test_non_admin_blocked_from_bus_admin(self) -> None:
        login_page = self.client.get("/login").get_data(as_text=True)
        marker = 'name="csrf_token" value="'
        token = login_page.split(marker, 1)[1].split('"', 1)[0]
        self.client.post(
            "/login",
            data={"csrf_token": token, "email": "asha.student@demo.campus", "password": "DemoUser!123"},
        )
        resp = self.client.get("/bus/admin")
        self.assertEqual(resp.status_code, 403)


if __name__ == "__main__":
    unittest.main()
