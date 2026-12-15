from datetime import date
from dataclasses import asdict
import unittest
from unittest.mock import patch
from coach.domain import Profile,make_plan
from coach.exercises import CATALOG
from coach.programming import _progress
from coach.conversation import coach_graph,classify
from coach.journey import create_program


class RefinementTests(unittest.TestCase):
    def test_video_never_falls_back_to_different_variant_or_collection(self):
        for e in CATALOG.values():
            if e.get("video_match")!="exact":
                self.assertIsNone(e.get("video_page"))
                self.assertIsNone(e.get("player"))
                self.assertFalse(e.get("related_course"))
                self.assertFalse(e.get("fallback_videos"))
        self.assertGreaterEqual(sum(e.get("video_match")=="exact" and bool(e.get("video_page")) for e in CATALOG.values()),23)
        self.assertIsNone(CATALOG["db_floor_press"].get("video_page"))

    def test_action_question_works_during_workout_without_changing_it(self):
        p=Profile(equipment="健身房")
        state={"text":"手臂先累，怎么发力？","exercise_id":"lat_pulldown","profile":asdict(p),
               "program":create_program(p,[]),"logs":[],"workspace":{"has_active_workout":True}}
        with patch("coach.conversation.structured_coach",return_value=({"text":"先检查握杆和肘部路径，下一组减轻重量观察。"},"ok")) as call:
            result=coach_graph(use_ai=True).invoke(state)
        self.assertIn("握杆",result["reply"])
        self.assertNotIn("paused",result)
        self.assertNotIn("proposal",result)
        self.assertEqual(call.call_args.args[1]["exercise"]["name"],"高位下拉")
        self.assertEqual(classify("高位下拉时手臂先累")[0],"exercise")

    def test_short_sessions_keep_main_sets_instead_of_many_single_sets(self):
        p=Profile(goal="增肌",equipment="健身房",minutes=30,days=[0,2,4])
        plan=make_plan(p,today=date(2026,10,19))
        for session in plan["sessions"]:
            strength=[s for s in session["planned_specs"] if not CATALOG[s["exercise_id"]]["timed"]]
            self.assertGreaterEqual(len(strength),3)
            self.assertTrue(all(s["sets"]>=2 for s in strength))
            self.assertTrue({"胸","背","腿"}<=set(m for s in strength for m in CATALOG[s["exercise_id"]]["primary"]))

    def test_checked_sets_can_reduce_fatigue_but_cannot_invent_progress(self):
        w={"status":"completed","completed_on":"2026-10-18","fatigue":8,
           "items":[{"exercise_id":"chest_press","sets":[{"status":"checked"}]}]}
        spec={"exercise_id":"chest_press","sets":3,"target":10}
        self.assertEqual(_progress(spec,[w],date(2026,10,19))["sets"],2)
        w["fatigue"]=3
        result=_progress(spec,[w],date(2026,10,19))
        self.assertEqual(result["sets"],3);self.assertEqual(result["target"],10)

