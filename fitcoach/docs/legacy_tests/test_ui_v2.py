import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest
from coach.storage import Store

ROOT = Path(__file__).resolve().parents[1]


class JourneyUITests(unittest.TestCase):
    def test_onboarding_chat_adjustment_and_completion(self):
        with tempfile.TemporaryDirectory() as folder:
            db = str(Path(folder) / "ui.db")
            with patch.dict(os.environ, {"FITCOACH_DB_PATH": db, "FITCOACH_AI_API_KEY": "", "DEEPSEEK_API_KEY": ""}):
                app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
                self.assertFalse(app.exception)
                app.button(key="on_next0").click().run()
                self.assertFalse(app.exception)
                app.button(key="on_next1").click().run()
                self.assertFalse(app.exception)
                next(b for b in app.button if b.label == "生成我的第一周").click().run()
                self.assertFalse(app.exception)
                store = Store(db)
                key = app.session_state["profile_id"]
                self.assertTrue(store.workspace(key)["onboarded"])
                app.switch_page("app_pages/coach.py").run()
                app.button(key="suggest_0").click().run()
                self.assertFalse(app.exception)
                self.assertIn("pending", store.workspace(key))
                app.button(key="accept_adjustment").click().run()
                self.assertFalse(app.exception)
                self.assertNotIn("pending", store.workspace(key))
                app.switch_page("app_pages/training.py").run()
                app.button(key="start_workout").click().run()
                self.assertFalse(app.exception)
                app.button(key="warmup_complete").click().run()
                app.button(key="record_set").click().run()
                self.assertFalse(app.exception)
                resumed = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30)
                resumed.query_params["profile"] = key
                app = resumed.run()
                self.assertFalse(app.exception)
                if any(b.key == "open_finish" for b in app.button):
                    app.button(key="open_finish").click().run()
                app.number_input(key="actual_workout_minutes").set_value(20)
                app.button(key="finish_training").click().run()
                self.assertFalse(app.exception)
                self.assertEqual(len(store.logs(key)), 1)
                self.assertEqual(store.logs(key)[0]["minutes"], 20)
                for page in ["app_pages/week.py", "app_pages/progress.py", "app_pages/coach.py", "app_pages/library.py", "app_pages/nutrition.py"]:
                    app.switch_page(page).run()
                    self.assertFalse(app.exception, page)
                self.assertIn("meal_plan", store.workspace(key))
                reopened = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30)
                reopened.query_params["profile"] = key
                reopened.run()
                self.assertFalse(reopened.exception)
                self.assertEqual(reopened.session_state["profile_id"], key)
