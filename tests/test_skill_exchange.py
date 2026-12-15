"""Automated tests for Campus Skill Exchange deterministic helper, matching, and privacy."""

import tempfile
import unittest
from pathlib import Path

from app import create_app
from database.seed import seed_database
from services.skill_helper import explain_peer_match, suggest_skills_from_text


class SkillExchangeTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp_dir.name) / "test_skills.db"
        seed_database(self.db_path, reset=True)
        self.app = create_app({"TESTING": True, "DATABASE_PATH": self.db_path})
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def test_deterministic_helper_extracts_explicit_skills_without_inventing(self) -> None:
        res = suggest_skills_from_text(
            "I can help with Canva posters and want to learn beginner Python."
        )
        self.assertTrue(res["recognized"])
        self.assertIn("Poster Design", res["can_teach"])
        self.assertIn("Python", res["want_to_learn"])
        self.assertTrue(any("Beginner" in lv for lv in res["stated_levels"]))

        # When no level is stated, stated_levels must remain empty
        res2 = suggest_skills_from_text("I want to learn Git.")
        self.assertEqual(res2["stated_levels"], [])

    def test_explainable_matching_states_exact_overlap(self) -> None:
        match = explain_peer_match(
            learner_wants=["Python"],
            learner_availability="Wednesday Afternoons",
            learner_format="Campus Library",
            peer_can_teach=["Python", "SQL & Databases"],
            peer_availability="Wednesday Afternoons",
            peer_format="Campus Library",
        )
        self.assertTrue(match["is_match"])
        self.assertIn("Python", match["explanation"])
        self.assertIn("Wednesday Afternoons", match["explanation"])

    def test_explore_never_exposes_user_emails(self) -> None:
        resp = self.client.get("/skills/")
        self.assertEqual(resp.status_code, 200)
        html = resp.get_data(as_text=True)
        self.assertIn("Asha N.", html)
        self.assertNotIn("asha.student@demo.campus", html)
        self.assertNotIn("rahul.student@demo.campus", html)


if __name__ == "__main__":
    unittest.main()
