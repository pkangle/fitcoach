"""真实Streamlit交互，替代已归档的旧分步建档及逐组阻断界面用例。"""
from dataclasses import asdict
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from streamlit.testing.v1 import AppTest

from coach.domain import Profile,local_today
from coach.journey import create_program
from coach.storage import Store
from coach.exercises import CATALOG

ROOT=Path(__file__).resolve().parents[1]


class UITests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.db=str(Path(tmp.name)/"t.db")
        env=patch.dict(os.environ,{"FITCOACH_DB_PATH":self.db,"FITCOACH_AI_API_KEY":"","DEEPSEEK_API_KEY":""});env.start();self.addCleanup(env.stop)
        self.store=Store(self.db);self.p=Profile(name="原档案",goal="增肌",equipment="健身房",days=[local_today().weekday()],minutes=60)
        self.store.save_profile("u",asdict(self.p));self.store.save_workspace("u",{"onboarded":True,"program":create_program(self.p,[])})

    def open(self):
        app=AppTest.from_file(str(ROOT/"app.py"),default_timeout=30);app.query_params["profile"]="u";app.run()
        self.assertFalse(app.exception);return app

    def test_empty_home_create_and_cancel(self):
        self.store.delete_profile("u")
        app=AppTest.from_file(str(ROOT/"app.py"),default_timeout=30).run()
        self.assertTrue(any(b.key=="welcome_create" for b in app.button))
        app.button(key="welcome_create").click().run()
        self.assertTrue(any(b.key=="on6_back" for b in app.button))
        app.button(key="on6_back").click().run()
        self.assertFalse(app.exception)
        self.assertTrue(any(b.key=="welcome_create" for b in app.button))

    def test_existing_accounts_wait_for_selection(self):
        second=Profile(name="第二账号",equipment="徒手")
        self.store.save_profile("v",asdict(second))
        self.store.save_workspace("v",{"onboarded":True,"program":create_program(second,[])})
        app=AppTest.from_file(str(ROOT/"app.py"),default_timeout=30).run()
        self.assertFalse(app.exception)
        self.assertTrue(any(b.key=="account_enter_u" for b in app.button))
        self.assertTrue(any(b.key=="account_enter_v" for b in app.button))
        app.button(key="account_enter_v").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["profile_id"],"v")
        self.assertTrue(any(b.key=="start_workout" for b in app.button))

    def test_new_profile_does_not_overwrite_or_inherit_gym(self):
        original=self.store.profiles()["u"]
        app=self.open();app.button(key="open_settings").click().run()
        app.button(key="signout_account").click().run()
        app.button(key="welcome_create").click().run()
        self.assertFalse(app.exception)
        app.text_input(key="on6_name").set_value("新档案")
        app.button(key="create_profile").click().run()
        self.assertFalse(app.exception)
        key=app.session_state["profile_id"]
        self.assertNotEqual(key,"u");self.assertEqual(self.store.profiles()["u"],original)
        self.assertEqual(self.store.profiles()[key]["equipment"],"徒手")
        plan=self.store.workspace(key)["program"]
        self.assertTrue(all(CATALOG[x["exercise_id"]]["equipment"]=="徒手" for s in plan["sessions"] for x in s["planned_specs"]))

    def test_accidental_new_profile_can_return_to_account_chooser(self):
        app=self.open();app.button(key="open_settings").click().run()
        app.button(key="signout_account").click().run()
        app.button(key="welcome_create").click().run()
        self.assertFalse(app.exception)
        app.button(key="on6_back").click().run()
        self.assertFalse(app.exception)
        self.assertIsNone(app.session_state["profile_id"])
        self.assertFalse(app.session_state["new_profile"])
        self.assertTrue(any(b.key=="account_enter_u" for b in app.button))
        app.button(key="account_enter_u").click().run()
        self.assertTrue(any(b.key=="start_workout" for b in app.button))

    def test_sign_out_clears_personal_key_and_keeps_records(self):
        app=self.open()
        app.session_state["ai_mode"]="byok"
        app.session_state["ai_key"]="session-secret"
        app.session_state["vision_key"]="photo-session-secret"
        app.button(key="open_settings").click().run()
        app.button(key="signout_account").click().run()
        self.assertFalse(app.exception)
        self.assertIsNone(app.session_state["profile_id"])
        self.assertEqual(app.session_state["ai_key"],"")
        self.assertNotIn("vision_key",app.session_state)
        self.assertIn("u",self.store.profiles())
        self.assertTrue(any(b.key=="account_enter_u" for b in app.button))
        app.button(key="account_enter_u").click().run()
        self.assertEqual(app.session_state["profile_id"],"u")
        app.button(key="open_settings").click().run()
        app.button(key="signout_account").click().run()
        self.assertIsNone(app.session_state["profile_id"])

    def test_action_question_opens_dialog_without_leaving_training(self):
        app=self.open()
        app.button(key="start_workout").click().run()
        app.button(key="warmup_complete").click().run()
        workout=self.store.workouts("u")[0]
        first=workout["items"][0]
        app.button(key="teach7_"+first["id"]+"_ask").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["coach_dialog_exercise"],first["exercise_id"])
        self.assertTrue(any(b.key=="coach_video_analyze" for b in app.button))
        self.assertTrue(any(b.key=="bottom_finish" for b in app.button))
        self.assertEqual(self.store.workouts("u")[0]["version"],workout["version"])

    def test_edit_inventory_preview_and_saved_plan_match(self):
        self.store.save_measurement("u",local_today().isoformat(),70.)
        app=self.open()
        app.button(key="open_settings").click().run()
        app.button(key="edit_profile_button").click().run()
        self.assertFalse(app.exception)
        app.text_input(key="on6_name").set_value("修改后的档案")
        app.multiselect(key="on6_resources").set_value(["腿举","高位下拉"]).run()
        self.assertFalse(app.exception)
        app.button(key="create_profile").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(len(self.store.profiles()),1)
        self.assertEqual(app.session_state["profile_id"],"u")
        self.assertEqual(self.store.profiles()["u"]["name"],"修改后的档案")
        self.assertEqual(len(self.store.measurements("u")),1)
        for s in self.store.workspace("u")["program"]["sessions"]:
            for x in s["planned_specs"]:self.assertTrue(set(CATALOG[x["exercise_id"]]["requirements"])<={"腿举","高位下拉"})

    def test_whole_board_tiles_rest_pause_resume_and_finish(self):
        app=self.open();base=self.store.workspace("u")["training_draft"];first=base["items"][0]
        app.button(key="start_workout").click().run();app.button(key="warmup_complete").click().run()
        self.assertFalse(app.exception)
        self.assertGreaterEqual(len([b for b in app.button if str(b.key).startswith("complete_set_")]),10)
        self.assertFalse(any(str(b.key).startswith("record_item_") for b in app.button))
        for group in first["sets"]:
            app.button(key="complete_set_"+group["id"]).click().run()
            self.assertFalse(app.exception)
        w=self.store.workouts("u")[0]
        self.assertTrue(all(s["status"]=="checked" and s.get("actual") is None and s.get("weight") is None for s in w["items"][0]["sets"]))
        app.button(key="corner_start").click().run();self.assertFalse(app.exception)
        self.assertTrue(any(str(b.key).startswith("complete_set_") for b in app.button))
        app.button(key="pause_workout").click().run();self.assertFalse(app.exception)
        self.assertEqual(self.store.workouts("u")[0]["status"],"paused")
        app=self.open();app.button(key="resume_workout").click().run()
        app.button(key="bottom_finish").click().run();app.number_input(key="actual_workout_minutes").set_value(35)
        app.button(key="finish_training").click().run();self.assertFalse(app.exception)
        self.assertEqual(self.store.workouts("u")[0]["status"],"ended_early")
        self.assertEqual(self.store.logs("u")[0]["minutes"],35)
        app.run();self.assertFalse(app.exception)
        self.assertTrue(any(b.key=="view_saved_workout" for b in app.button))
        app.button(key="view_saved_workout").click().run();self.assertFalse(app.exception)
        self.assertTrue(any(t.value=="我的记录" for t in app.title))
        for page in ("app_pages/progress.py","app_pages/week.py","app_pages/library.py","app_pages/nutrition.py"):
            app.switch_page(page).run();self.assertFalse(app.exception,page)

    def test_quick_check_in_saves_no_guessed_reps(self):
        app=self.open();i=self.store.workspace("u")["training_draft"]["items"][0]
        app.button(key="start_workout").click().run();app.button(key="warmup_complete").click().run()
        for group in i["sets"]:app.button(key="complete_set_"+group["id"]).click().run()
        self.assertFalse(app.exception)
        sets=self.store.workouts("u")[0]["items"][0]["sets"]
        self.assertTrue(all(s["status"]=="checked" and s["actual"] is None for s in sets))
        for group in i["sets"]:app.button(key="complete_set_"+group["id"]).click().run()
        self.assertFalse(app.exception)
        self.assertTrue(all(s["status"]=="pending" for s in self.store.workouts("u")[0]["items"][0]["sets"]))

    def test_experienced_default_does_not_embed_tutorial_players(self):
        app=self.open();self.assertEqual(len(app.get("iframe")),0)
        self.assertTrue(any(x.label=="动作教学与设置" for x in app.expander))
        p=Profile(**{**asdict(self.p),"experience":"有经验"})
        self.store.save_profile("u",asdict(p))
        app=self.open();self.assertEqual(len(app.get("iframe")),0)
        self.assertEqual(self.store.workspace("u")["training_draft"]["warmup_minutes"],6)

    def test_set_tiles_record_immediately_undo_and_survive_reload(self):
        app=self.open();base=self.store.workspace("u")["training_draft"];i=base["items"][0]
        keys=["complete_set_"+s["id"] for s in i["sets"]]
        app.button(key=keys[0]).click().run()
        self.assertFalse(self.store.workouts("u"))
        app.button(key="warmup_complete").click().run()
        self.assertFalse(app.exception)
        sets=self.store.workouts("u")[0]["items"][0]["sets"]
        self.assertEqual(sets[0]["status"],"checked");self.assertIsNone(sets[0]["actual"]);self.assertIsNone(sets[0]["weight"])
        self.assertEqual(sets[1]["status"],"pending")
        self.assertEqual(app.button(key=keys[0]).label,"✓ 1")
        self.assertFalse(any(str(n.key).startswith("v7_actual_") for n in app.number_input))
        app.button(key=keys[1]).click().run();self.assertFalse(app.exception)
        app=self.open();self.assertEqual(app.button(key=keys[1]).label,"✓ 2")
        app.button(key=keys[0]).click().run();self.assertFalse(app.exception)
        self.assertEqual(app.button(key=keys[0]).label,"1")
        sets=self.store.workouts("u")[0]["items"][0]["sets"]
        self.assertEqual([s["status"] for s in sets],["pending","checked"])

    def test_label_food_complete_invalidation_and_reversible_void(self):
        app=self.open();app.switch_page("app_pages/nutrition.py").run()
        self.assertIsNone(app.number_input(key="intake_low").value)
        app.button_group(key="intake_method").set_value("营养标签").run()
        app.text_input(key="intake_name").set_value("牛奶")
        app.number_input(key="label_energy").set_value(418.4);app.selectbox(key="label_unit").set_value("kJ")
        app.number_input(key="label_portion").set_value(250.)
        app.button(key="save_intake").click().run();self.assertFalse(app.exception)
        self.assertEqual(self.store.intakes("u")[0]["kcal_low"],250)
        app.checkbox(key="food_day_complete").set_value(True).run();self.assertFalse(app.exception)
        self.assertIn(local_today().isoformat(),self.store.workspace("u")["complete_food_days"])
        app.button(key="food_manage_"+self.store.intakes("u",include_void=True)[0]["id"]).click().run();self.assertFalse(app.exception)
        self.assertFalse(self.store.intakes("u"));self.assertNotIn(local_today().isoformat(),self.store.workspace("u")["complete_food_days"])
        app.switch_page("app_pages/progress.py").run();app.button_group(key="record_kind").set_value("饮食").run()
        app.button(key="food_manage_"+self.store.intakes("u",include_void=True)[0]["id"]).click().run();self.assertFalse(app.exception)
        self.assertEqual(len(self.store.intakes("u")),1)

    def test_progress_trend_can_generate_ai_summary(self):
        self.store.save_log("u", {"day":local_today().isoformat(),"minutes":35,"fatigue":5,
                                  "weight":70,"pain":False,"note":""})
        with patch.dict(os.environ,{"FITCOACH_AI_API_KEY":"test-key"}):
            app=self.open();app.switch_page("app_pages/progress.py").run()
            app.button_group(key="record_kind").set_value("趋势").run()
            self.assertFalse(app.exception)
            self.assertTrue(any(b.key=="progress_ai_generate" for b in app.button))
            with patch("coach.progress_review.structured_coach",return_value=(
                {"observation":"最近7天记录1次训练。","next_step":"继续记录训练时长。",
                 "caution":"记录时间较短，无法判断长期趋势。"},"成功")):
                app.button(key="progress_ai_generate").click().run()
            self.assertFalse(app.exception)
            self.assertTrue(any("最近7天记录1次训练" in item.value for item in app.markdown))

    def test_onboarding_chat_adjustment_then_card_session(self):
        app=self.open();app.switch_page("app_pages/coach.py").run()
        app.button(key="suggest_1").click().run();self.assertFalse(app.exception)
        self.assertIn("pending",self.store.workspace("u"))
        app.button(key="accept_adjustment").click().run();app.switch_page("app_pages/training.py").run()
        self.assertFalse(app.exception)
        self.assertEqual(self.store.workspace("u")["training_draft"]["budget"],20)
