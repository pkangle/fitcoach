import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]


class SettingsUITests(unittest.TestCase):
    def test_profile_switch_clears_training_but_keeps_service_preference(self):
        from coach.ui import reset_profile_state
        state = {"profile_id": "b", "actual_workout_minutes": 45, "workout_pain": True,
                 "workout_note": "A备注", "today_equipment": "健身房", "active_squat_answer": "A回答",
                 "show_finish_id": "A训练", "ai_mode": "byok", "ai_key": "session-only"}
        reset_profile_state(state)
        self.assertEqual(state, {"profile_id": "b", "ai_mode": "byok", "ai_key": "session-only"})

    def test_default_project_and_personal_switch(self):
        with TemporaryDirectory() as folder, patch.dict(os.environ, {
                "FITCOACH_DB_PATH": str(Path(folder) / "ui.db"), "FITCOACH_AI_API_KEY": "", "DEEPSEEK_API_KEY": ""}):
            app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
            app.button(key="welcome_create").click().run()
            app.button(key="demo_preview").click().run()
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state["ai_mode"], "project")
            self.assertEqual(app.session_state["ai_key"], "")
            app = AppTest.from_string('''
import streamlit as st
from coach.storage import Store
from coach.ai_config import initialize_ai_session, activate_ai_session
from coach.settings_ui import ai_settings
initialize_ai_session(st.session_state)
activate_ai_session(st.session_state)
ai_settings(Store(), "test")
''', default_timeout=30).run()
            app.radio(key="choose_ai_mode").set_value("byok").run()
            self.assertFalse(app.exception)
            app.text_input(key="personal_secret").set_value("personal-test-not-real")
            app.text_input(key="personal_model").set_value("my/custom-model:v2")
            app.text_input(key="personal_url").set_value("https://models.example.com/v1")
            app.button(key="save_personal_ai").click().run()
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state["ai_mode"], "byok")
            self.assertEqual(app.session_state["ai_key"], "personal-test-not-real")
            self.assertEqual(app.session_state["ai_provider"], "custom")
            self.assertEqual(app.session_state["ai_model"], "my/custom-model:v2")
            # 此次只保存设置，不请求真实接口；关闭配置回到基础模式。
            app.radio(key="choose_ai_mode").set_value("offline").run()
            app.button(key="use_offline_ai").click().run()
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state["ai_mode"], "offline")
            self.assertFalse(app.session_state["ai_enabled"])
