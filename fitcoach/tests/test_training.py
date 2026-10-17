from copy import deepcopy
from dataclasses import asdict
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from coach.domain import Profile
from coach.storage import Store
from coach.journey import create_program, next_session
from coach.training import draft, start, mutate, active, facts, validate_ai_plan, estimate
from coach.trainer_agent import plan_graph


class TrainingTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.store = Store(Path(self.folder.name) / "test.db")
        self.p = Profile(days=[0, 2, 5])
        self.plan = create_program(self.p, [])
        session = next_session(self.plan)
        session["kind"] = "通用·力量"
        self.store.save_profile("u", asdict(self.p))
        self.store.save_workspace("u", {"program": self.plan})
        self.draft = draft(self.p, session)
        self.draft["source_revision"] = self.plan["revision"]

    def test_resume_replace_and_duplicate_guard(self):
        w = start(self.store, "u", self.draft, self.p)
        w = mutate(self.store, "u", w["id"], w["version"], "warmup")
        original = w["items"][0]
        w = mutate(self.store, "u", w["id"], w["version"], "record", item_id=original["id"], set_id=original["sets"][0]["id"], actual=7)
        with self.assertRaises(ValueError):
            mutate(self.store, "u", w["id"], 1, "record", item_id=original["id"], set_id=original["sets"][0]["id"], actual=7)
        reopened = Store(self.store.path)
        self.assertEqual(facts(active(reopened, "u"))[0]["实际"], [7])
        w = mutate(self.store, "u", w["id"], w["version"], "replace", item_id=original["id"], exercise_id="chair_squat")
        self.assertEqual(w["items"][0]["sets"][0]["actual"], 7)
        self.assertEqual(w["items"][1]["exercise_id"], "chair_squat")
        self.assertEqual(len(w["items"][1]["sets"]), 1)
        with self.assertRaises(ValueError):
            start(self.store, "u", self.draft, self.p)

    def test_finish_pain_and_history(self):
        w = start(self.store, "u", self.draft, self.p)
        w = mutate(self.store, "u", w["id"], w["version"], "finish", minutes=12, fatigue=8, pain=True)
        self.assertEqual(w["status"], "ended_early")
        self.assertIsNone(active(self.store, "u"))
        self.assertEqual(self.store.logs("u")[0]["minutes"], 12)
        self.assertTrue(self.store.workspace("u")["paused"])
        self.assertFalse(self.store.logs("other"))
        with self.assertRaises(ValueError):
            mutate(self.store, "u", w["id"], w["version"], "finish", minutes=12, fatigue=8)

    def test_stale_draft_rejected(self):
        ws = self.store.workspace("u")
        ws["program"]["revision"] = "changed"
        self.store.save_workspace("u", ws)
        with self.assertRaises(ValueError):
            start(self.store, "u", self.draft, self.p)

    def test_budget_and_equipment(self):
        for equipment in ["徒手", "哑铃", "健身房"]:
            for minutes in [15, 20, 30, 40, 60]:
                p = Profile(equipment=equipment)
                s = {"id": "x", "kind": "通用·力量", "minutes": minutes}
                d = draft(p, s)
                self.assertLessEqual(estimate(d["items"]), minutes)
                if equipment == "哑铃":
                    self.assertNotIn("db_press", [i["exercise_id"] for i in d["items"]])

    def test_ai_validation_and_fallback(self):
        valid = {"items": [{"exercise_id": i["exercise_id"], "sets": len(i["sets"]), "target": i["sets"][0]["target"], "rest": i["sets"][0]["rest"]} for i in self.draft["items"]], "reason": "适合徒手"}
        result = validate_ai_plan(valid, self.draft)
        self.assertIn("AI", result["origin"])
        bad = deepcopy(valid)
        bad["items"][0]["exercise_id"] = "db_squat"
        with self.assertRaises(ValueError):
            validate_ai_plan(bad, self.draft)
        with patch("coach.trainer_agent.structured_coach", return_value=(bad, "模拟模型返回")):
            result = plan_graph().invoke({"base": self.draft, "profile": asdict(self.p), "history": []})
        self.assertEqual(result["result"], self.draft)
        self.assertIn("未通过", result["status"])

    def test_invalid_values_and_cross_profile(self):
        w = start(self.store, "u", self.draft, self.p)
        i = w["items"][0]
        with self.assertRaises(ValueError):
            mutate(self.store, "u", w["id"], w["version"], "record", item_id=i["id"], set_id=i["sets"][0]["id"], actual=-1)
        with self.assertRaises(ValueError):
            mutate(self.store, "other", w["id"], w["version"], "rest", seconds=30)
