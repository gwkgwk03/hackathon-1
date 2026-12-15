"""Automated walkthrough tests for Campus Skill Exchange standalone prototype."""

import tempfile
import unittest
from pathlib import Path

from app import create_app
from database.seed import seed_database
from services.skill_helper import explain_peer_match, suggest_skills_from_text


class CampusSkillExchangeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "test_skill_exchange.db"
        seed_database(self.db_path, reset=True)
        self.app = create_app({"TESTING": True, "DATABASE_PATH": self.db_path})
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _csrf(self, path: str) -> str:
        html = self.client.get(path).get_data(as_text=True)
        marker = 'name="csrf_token" value="'
        return html.split(marker, 1)[1].split('"', 1)[0]

    def test_explore_filters_and_empty_state(self) -> None:
        resp = self.client.get("/?skill=Python&year_group=3rd+Year")
        self.assertEqual(resp.status_code, 200)
        html = resp.get_data(as_text=True)
        self.assertIn('<h2 style="margin:0;">Rahul M.</h2>', html)
        self.assertNotIn('<h2 style="margin:0;">Devika S.</h2>', html)

        empty = self.client.get("/?skill=NonexistentQuantumSkill")
        self.assertEqual(empty.status_code, 200)
        self.assertIn("No listings matched these filters", empty.get_data(as_text=True))

    def test_local_deterministic_helper_never_invents(self) -> None:
        res = suggest_skills_from_text("I can help with Canva posters and want to learn beginner Python.")
        self.assertTrue(res["recognized"])
        self.assertIn("Poster Design", res["can_teach"])
        self.assertIn("Python", res["want_to_learn"])
        self.assertTrue(any("Beginner" in x for x in res["stated_levels"]))

        # Unstated level & unrecognized text
        unknown = suggest_skills_from_text("I enjoy woodworking.")
        self.assertFalse(unknown["recognized"])
        self.assertEqual(unknown["stated_levels"], [])

    def test_explainable_matching_logic(self) -> None:
        match = explain_peer_match(
            learner_wants=["Python"],
            learner_availability="Wednesday Afternoons",
            learner_format="Campus Library (Public Area)",
            peer_can_teach=["Python", "SQL & Databases"],
            peer_availability="Wednesday Afternoons",
            peer_format="Campus Library (Public Area)",
            peer_label="Rahul M.",
        )
        self.assertTrue(match["is_match"])
        self.assertIn("Rahul M. lists Python under Can teach", match["explanation"])
        self.assertIn("Wednesday Afternoons", match["explanation"])

    def test_full_journey_profile_match_request_plan_status_feedback(self) -> None:
        # 1. Create a new learner profile with NO teaching skill required
        token = self._csrf("/profile?mode=new")
        prof_resp = self.client.post(
            "/profile?mode=new",
            data={
                "csrf_token": token,
                "action_mode": "new",
                "display_name": "Meenu K.",
                "year_group": "1st Year",
                "can_teach": "",
                "want_to_learn": "Python",
                "experience_notes": "Complete beginner",
                "broad_availability": "Wednesday Afternoons",
                "preferred_format": "Campus Library (Public Area)",
                "intro": "Looking for friendly Python study help.",
            },
            follow_redirects=True,
        )
        self.assertEqual(prof_resp.status_code, 200)
        self.assertIn("Suggested Match", prof_resp.get_data(as_text=True))

        # 2. Test JSON suggest endpoint
        sug_token = self._csrf("/profile")
        sug_resp = self.client.post(
            "/suggest",
            json={"text": "I can help with Canva posters and want to learn beginner Python."},
            headers={"X-CSRF-Token": sug_token},
        )
        self.assertEqual(sug_resp.status_code, 200)
        self.assertIn("Poster Design", sug_resp.get_json()["can_teach"])

        # 3. View Match Details for Rahul M. (profile_id=2)
        det_resp = self.client.get("/matches/2")
        self.assertEqual(det_resp.status_code, 200)
        self.assertIn("Not Verified", det_resp.get_data(as_text=True))

        # 4. Send request without offering a skill -> redirects to editable session planner
        req_token = self._csrf("/matches/2")
        req_resp = self.client.post(
            "/request/2",
            data={
                "csrf_token": req_token,
                "requested_skill": "Python",
                "offered_skill": "",
                "message": "Library ground floor table this Wednesday?",
            },
            follow_redirects=True,
        )
        self.assertEqual(req_resp.status_code, 200)
        self.assertIn("First-Session Outline", req_resp.get_data(as_text=True))

        # 5. Edit session plan (new request is request_id=2 since seed created 1)
        plan_token = self._csrf("/sessions/2/plan")
        plan_resp = self.client.post(
            "/sessions/2/plan",
            data={
                "csrf_token": plan_token,
                "goal": "Understand Python variables and loops",
                "step1": "Install Python or open online editor",
                "step2": "Try 3 loop examples",
                "step3": "Pick one small practice problem",
                "materials": "Notebook",
                "meeting_setting": "Campus Library (Public Area)",
            },
            follow_redirects=True,
        )
        self.assertEqual(plan_resp.status_code, 200)
        self.assertIn("Requested", plan_resp.get_data(as_text=True))

        # 6. Accept -> Complete -> Feedback
        st_token = self._csrf("/sessions")
        acc = self.client.post(
            "/sessions/2/status",
            data={"csrf_token": st_token, "status": "Accepted"},
            follow_redirects=True,
        )
        self.assertIn("Accepted", acc.get_data(as_text=True))

        st_token2 = self._csrf("/sessions")
        comp = self.client.post(
            "/sessions/2/status",
            data={"csrf_token": st_token2, "status": "Completed"},
            follow_redirects=True,
        )
        self.assertIn("Did the session happen?", comp.get_data(as_text=True))

        fb_token = self._csrf("/sessions")
        fb = self.client.post(
            "/sessions/2/feedback",
            data={"csrf_token": fb_token, "did_happen": "1", "improvement_note": "Very clear pace!"},
            follow_redirects=True,
        )
        self.assertIn("Feedback recorded", fb.get_data(as_text=True))
        self.assertIn("not presented as proof of ability or safety", fb.get_data(as_text=True))

    def test_mounted_prefix_routing_rewrites_links(self) -> None:
        resp = self.client.get("/campus-skill-exchange/")
        self.assertEqual(resp.status_code, 200)
        html = resp.get_data(as_text=True)
        self.assertIn('href="/campus-skill-exchange/profile"', html)
        self.assertIn('href="/campus-skill-exchange/static/css/style.css"', html)

    def test_bottom_site_feedback_submission(self) -> None:
        token = self._csrf("/")
        resp = self.client.post(
            "/feedback",
            data={
                "csrf_token": token,
                "next_path": "/",
                "name": "Asha",
                "rating": "5",
                "message": "Super friendly peer learning interface!",
            },
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Your feedback has been saved", resp.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
