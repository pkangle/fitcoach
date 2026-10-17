"""实际页面呈现目标差异、来源及余力记录。"""
from dataclasses import asdict
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest
from coach.domain import Profile, local_today
from coach.journey import create_program
from coach.storage import Store

ROOT = Path(__file__).resolve().parents[1]


class ProgrammingUITests(unittest.TestCase):
    def test_week_shows_real_goal_volume_sources_and_concrete_blocks(self):
        with TemporaryDirectory() as folder, patch.dict(os.environ, {"FITCOACH_DB_PATH": str(Path(folder)/"t.db"), "FITCOACH_AI_API_KEY": "", "DEEPSEEK_API_KEY": ""}):
            store=Store()
            for goal in ["减脂", "增肌", "维持"]:
                p=Profile(goal=goal,equipment="健身房",days=[0,2,5],minutes=40)
                store.save_profile("u",asdict(p))
                plan=create_program(p,[])
                store.save_workspace("u",{"onboarded":True,"program":plan})
                app=AppTest.from_file(str(ROOT/"app.py"),default_timeout=30)
                app.query_params["profile"]="u"
                app.run().switch_page("app_pages/week.py").run()
                self.assertFalse(app.exception)
                self.assertEqual(app.metric[0].value, f'{plan["weekly_summary"]["strength_sessions"]} 次')
                self.assertEqual(app.metric[1].value, f'{plan["weekly_summary"]["cardio_minutes"]} 分钟')
                text="\n".join(x.value for x in app.caption)
                self.assertIn("ACSM-RT-2026",text)
                self.assertIn("NSCA-FREQUENCY",text)
                self.assertIn("组间休息",text)

    def test_rir_is_optional_and_saved_as_actual_feedback(self):
        with TemporaryDirectory() as folder, patch.dict(os.environ, {"FITCOACH_DB_PATH": str(Path(folder)/"t.db"), "FITCOACH_AI_API_KEY": "", "DEEPSEEK_API_KEY": ""}):
            store=Store();p=Profile(days=[local_today().weekday()])
            store.save_profile("u",asdict(p))
            store.save_workspace("u",{"onboarded":True,"program":create_program(p,[])})
            app=AppTest.from_file(str(ROOT/"app.py"),default_timeout=30)
            app.query_params["profile"]="u"
            app.run().button(key="start_workout").click().run().button(key="warmup_complete").click().run()
            self.assertFalse(app.exception)
            option=next(x for x in app.selectbox if x.key.startswith("rir_set_"))
            self.assertIsNone(option.value)
            option.set_value(3)
            app.button(key="record_set").click().run()
            self.assertFalse(app.exception)
            done=[s for i in store.workouts("u")[0]["items"] for s in i["sets"] if s["status"]=="done"]
            self.assertEqual(len(done),1)
            self.assertEqual(done[0]["rir"],3)
