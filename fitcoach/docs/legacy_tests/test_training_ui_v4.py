"""真实页面交互：本次条件调整、热身、逐组、休息、暂停续练和部分保存。"""
from dataclasses import asdict
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from coach.domain import Profile, local_today
from coach.journey import create_program
from coach.storage import Store


ROOT = Path(__file__).resolve().parents[1]


class TrainingExperienceUITests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.db = str(Path(self.folder.name) / "training-ui.db")
        self.environment = patch.dict(os.environ, {"FITCOACH_DB_PATH": self.db,
            "FITCOACH_AI_API_KEY": "", "DEEPSEEK_API_KEY": ""})
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.store = Store(self.db)
        self.p = Profile(name="测试同学", equipment="健身房", days=[local_today().weekday()])
        program = create_program(self.p, [])
        program["sessions"][0].update(kind="通用·力量", date=local_today().isoformat())
        self.store.save_profile("u", asdict(self.p))
        self.store.save_workspace("u", {"onboarded": True, "program": program})

    def open_app(self):
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30)
        app.query_params["profile"] = "u"
        app.run()
        self.assertFalse(app.exception)
        return app

    def test_adjust_time_and_equipment_requires_preview_and_adoption(self):
        app = self.open_app()
        original = self.store.workspace("u")["training_draft"]
        app.number_input(key="today_minutes").set_value(20)
        app.selectbox(key="today_equipment").set_value("徒手")
        app.button(key="preview_adjustment").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(self.store.workspace("u")["training_draft"]["equipment"], "健身房")
        self.assertIn("training_adjustment", self.store.workspace("u"))
        app.button(key="adopt_adjustment").click().run()
        self.assertFalse(app.exception)
        saved = self.store.workspace("u")["training_draft"]
        self.assertEqual(saved["equipment"], "徒手")
        self.assertEqual(saved["budget"], 20)
        self.assertLessEqual(saved["estimated_minutes"], 20)
        self.assertEqual(saved["id"], original["id"])
        self.assertNotIn("training_adjustment", self.store.workspace("u"))
        self.assertTrue(all(not x["exercise_id"].startswith("db_") for x in saved["items"]))
        self.assertFalse(any(b.key == "record_set" for b in app.button))

    def test_guided_session_rest_pause_resume_and_early_finish(self):
        app = self.open_app()
        app.button(key="start_workout").click().run()
        self.assertFalse(app.exception)
        self.assertTrue(any(b.key == "warmup_complete" for b in app.button))
        self.assertFalse(any(b.key == "record_set" for b in app.button))
        self.assertFalse(any(b.key == "finish_training" for b in app.button))
        app.button(key="warmup_complete").click().run()
        self.assertFalse(app.exception)
        app.button(key="record_set").click().run()
        self.assertFalse(app.exception)
        self.assertTrue(any(b.key == "rest_skip" for b in app.button))
        self.assertFalse(any(b.key == "record_set" for b in app.button))
        app.button(key="rest_skip").click().run()
        self.assertFalse(app.exception)
        app.button(key="pause_workout").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(self.store.workouts("u")[0]["status"], "paused")
        app = self.open_app()
        app.button(key="resume_workout").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(self.store.workouts("u")[0]["status"], "in_progress")
        app.button(key="open_finish").click().run()
        self.assertFalse(app.exception)
        app.number_input(key="actual_workout_minutes").set_value(12)
        app.button(key="finish_training").click().run()
        self.assertFalse(app.exception)
        saved = self.store.workouts("u")[0]
        self.assertEqual(saved["status"], "ended_early")
        self.assertEqual(saved["actual_minutes"], 12)
        self.assertEqual(sum(s["status"] == "done" for i in saved["items"] for s in i["sets"]), 1)
        self.assertIn(saved["id"], self.store.workspace("u")["reviews"])


if __name__ == "__main__":
    unittest.main()
