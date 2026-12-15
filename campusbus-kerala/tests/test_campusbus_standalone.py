"""Automated tests for standalone CampusBus Kerala MVP."""

import tempfile
import unittest
from pathlib import Path

from app import create_app
from database.seed import seed_database


class StandaloneCampusBusTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "test_campusbus.db"
        seed_database(self.db_path, reset=True)
        self.app = create_app({"TESTING": True, "DATABASE_PATH": self.db_path})
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _csrf(self, path: str) -> str:
        html = self.client.get(path).get_data(as_text=True)
        marker = 'name="csrf_token" value="'
        return html.split(marker, 1)[1].split('"', 1)[0]

    def test_public_pages_load(self) -> None:
        for path in ["/", "/results", "/map", "/about", "/admin/login"]:
            resp = self.client.get(path)
            self.assertEqual(resp.status_code, 200, f"Failed on {path}")

    def test_intermediate_stop_search_and_category_filtering(self) -> None:
        # Pattom -> CET College Gate on Weekday: KSRTC & College match, Private doesn't stop at CET College Gate
        resp_all = self.client.get("/results?origin=Pattom&destination=CET+College+Gate&travel_date=2026-12-15")
        html_all = resp_all.get_data(as_text=True)
        self.assertIn("Thampanoor - Technopark via Sreekaryam", html_all)
        self.assertIn("Thampanoor - CET College Morning Shuttle", html_all)
        self.assertNotIn("East Fort - Kazhakootam NH Bypass", html_all)

        # Filter to Private only between Pattom and Kazhakootam
        resp_priv = self.client.get("/results?origin=Pattom&destination=Kazhakootam&travel_date=2026-12-15&category=Private")
        html_priv = resp_priv.get_data(as_text=True)
        self.assertIn("East Fort - Kazhakootam NH Bypass", html_priv)
        self.assertNotIn("Thampanoor - Kazhakootam Swift Corridor", html_priv)

    def test_arrival_time_filter(self) -> None:
        # KSRTC Swift arrives at Kazhakootam at 08:48; Private arrives at 08:52
        resp = self.client.get("/results?origin=Pattom&destination=Kazhakootam&travel_date=2026-12-15&arrival_time=08:50")
        html = resp.get_data(as_text=True)
        self.assertIn("Thampanoor - Kazhakootam Swift Corridor", html)
        self.assertNotIn("East Fort - Kazhakootam NH Bypass", html)

    def test_missing_coordinates_list_fallback(self) -> None:
        resp = self.client.get("/routes/5")
        self.assertEqual(resp.status_code, 200)
        html = resp.get_data(as_text=True)
        self.assertIn("List View Only", html)
        self.assertNotIn('id="route-map"', html)

    def test_valid_coordinates_render_leaflet_and_osm_attribution(self) -> None:
        resp = self.client.get("/routes/1")
        self.assertEqual(resp.status_code, 200)
        html = resp.get_data(as_text=True)
        self.assertIn('id="route-map"', html)
        self.assertIn("OpenStreetMap", html)

    def test_admin_login_and_crud_operations(self) -> None:
        # Unauthenticated admin redirect
        self.assertEqual(self.client.get("/admin").status_code, 302)

        # Wrong password rejected
        bad_token = self._csrf("/admin/login")
        bad_login = self.client.post(
            "/admin/login",
            data={"csrf_token": bad_token, "email": "admin@campusbus.demo", "password": "wrong"},
        )
        self.assertIn("Invalid email or password", bad_login.get_data(as_text=True))

        # Valid login
        token = self._csrf("/admin/login")
        ok_login = self.client.post(
            "/admin/login",
            data={"csrf_token": token, "email": "admin@campusbus.demo", "password": "DemoAdmin!123"},
            follow_redirects=True,
        )
        self.assertEqual(ok_login.status_code, 200)
        self.assertIn("Manage Routes", ok_login.get_data(as_text=True))

        # Add stop with invalid lat/lng rejected gracefully
        adm_token = self._csrf("/admin")
        bad_stop = self.client.post(
            "/admin",
            data={
                "csrf_token": adm_token,
                "action": "add_stop",
                "stop_name": "Invalid Coords Stop",
                "district": "Thiruvananthapuram",
                "latitude": "999",
                "longitude": "76.9",
            },
            follow_redirects=True,
        )
        self.assertIn("Provide both valid latitude", bad_stop.get_data(as_text=True))

        # Add valid stop
        adm_token2 = self._csrf("/admin")
        good_stop = self.client.post(
            "/admin",
            data={
                "csrf_token": adm_token2,
                "action": "add_stop",
                "stop_name": "Kowdiar Square",
                "district": "Thiruvananthapuram",
                "latitude": "8.5284",
                "longitude": "76.9598",
            },
            follow_redirects=True,
        )
        self.assertIn("Kowdiar Square", good_stop.get_data(as_text=True))

        # Add bus, route, schedule, and update route status
        t3 = self._csrf("/admin")
        bus_resp = self.client.post(
            "/admin",
            data={
                "csrf_token": t3,
                "action": "add_bus",
                "operator_id": "1",
                "bus_category": "KSRTC / Public",
                "bus_name": "KSRTC Kowdiar Special",
                "registration_number": "KL-15-DEMO-999",
            },
            follow_redirects=True,
        )
        self.assertIn("KSRTC Kowdiar Special", bus_resp.get_data(as_text=True))

        t4 = self._csrf("/admin")
        rt_resp = self.client.post(
            "/admin",
            data={
                "csrf_token": t4,
                "action": "add_route",
                "bus_id": "1",
                "verification_status": "Verified schedule",
                "route_name": "Kowdiar - Pattom Loop",
                "source": "Kowdiar Square",
                "destination": "Pattom",
                "route_description": "Test route",
            },
            follow_redirects=True,
        )
        self.assertIn("Kowdiar - Pattom Loop", rt_resp.get_data(as_text=True))

        # Community note submission
        rep_token = self._csrf("/routes/1")
        rep_resp = self.client.post(
            "/routes/1/report",
            data={
                "csrf_token": rep_token,
                "report_type": "Delay",
                "reporter_name": "Asha",
                "details": "Delayed 5 minutes near Pattom.",
            },
            follow_redirects=True,
        )
        self.assertIn("Delayed 5 minutes near Pattom.", rep_resp.get_data(as_text=True))

    def test_mounted_prefix_routing_rewrites_links(self) -> None:
        resp = self.client.get("/campusbus-kerala/")
        self.assertEqual(resp.status_code, 200)
        html = resp.get_data(as_text=True)
        self.assertIn('action="/campusbus-kerala/results"', html)
        self.assertIn('href="/campusbus-kerala/static/css/style.css"', html)

    def test_bottom_site_feedback_submission(self) -> None:
        token = self._csrf("/")
        resp = self.client.post(
            "/feedback",
            data={
                "csrf_token": token,
                "next_path": "/",
                "name": "Rahul",
                "rating": "5",
                "message": "Clear timings and helpful route map.",
            },
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Your feedback has been saved", resp.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
