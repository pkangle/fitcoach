from dataclasses import asdict
from datetime import date
from pathlib import Path
import tempfile
import unittest

from coach.domain import Profile
from coach.journey import create_program, adjust_session, next_session, complete_session, program_summary
from coach.conversation import coach_graph, classify
from coach.storage import Store


class JourneyTests(unittest.TestCase):
    def test_dated_plan_and_single_session_change(self):
        p = Profile(minutes=40, days=[0, 2, 5])
        today = date(2026, 10, 15)
        plan = create_program(p, [], today)
        self.assertEqual([s["date"] for s in plan["sessions"]], ["2026-10-17", "2026-10-19", "2026-10-21"])
        adjusted = adjust_session(plan, p, "shorten", 20, today)
        self.assertEqual(next_session(adjusted, today)["minutes"], 20)
        self.assertEqual(plan["sessions"][0]["minutes"], 40)
        self.assertEqual(adjusted["sessions"][1:], plan["sessions"][1:])
        self.assertNotEqual(adjusted["revision"], plan["revision"])

    def test_shortening_respects_minimum(self):
        p = Profile()
        plan = create_program(p, [])
        for minutes in [0, 10, 100]:
            with self.assertRaises(ValueError):
                adjust_session(plan, p, "shorten", minutes)

    def test_home_recovery_and_missing_plan(self):
        p = Profile(equipment="健身房")
        plan = create_program(p, [])
        adjusted = adjust_session(plan, p, "home")
        self.assertFalse(any("卧推" in b["动作"] for b in next_session(adjusted)["blocks"]))
        shorter = adjust_session(adjusted, p, "shorten", 20)
        self.assertEqual(next_session(shorter)["equipment"], "徒手")
        self.assertFalse(any("卧推" in b["动作"] for b in next_session(shorter)["blocks"]))
        recovery = adjust_session(plan, p, "recovery")
        self.assertLessEqual(next_session(recovery)["minutes"], 20)
        with self.assertRaises(ValueError):
            adjust_session({}, p, "home")

    def test_conversation_proposal_and_pause(self):
        p = Profile()
        plan = create_program(p, [])
        base = {"profile": asdict(p), "program": plan, "logs": [], "workspace": {}}
        graph = coach_graph()
        result = graph.invoke({**base, "text": "我只有二十分钟"})
        self.assertEqual(result["proposal"]["after"]["minutes"], 20)
        self.assertEqual(result["program"], plan)
        pain = graph.invoke({**base, "text": "膝盖疼，还能练吗"})
        self.assertNotIn("paused",pain)
        self.assertIn("不会改动你的训练记录",pain["reply"])
        blocked = graph.invoke({**base, "workspace": {"paused": "疼痛"}, "text": "只有20分钟"})
        self.assertNotIn("proposal", blocked)
        self.assertNotEqual(classify("没有疼痛，只是太累")[0], "pain")
        self.assertNotEqual(classify("如何预防膝盖疼")[0], "pain")
        combined = graph.invoke({**base, "text": "今天在宿舍练，只有20分钟"})
        self.assertEqual(combined["proposal"]["after"]["minutes"], 20)

    def test_completion_is_persistent_and_idempotent(self):
        with tempfile.TemporaryDirectory() as folder:
            store = Store(Path(folder) / "test.db")
            p = Profile()
            plan = create_program(p, [])
            store.save_profile("a", asdict(p))
            store.save_workspace("a", {"program": plan})
            session = next_session(plan)
            updated = complete_session(store, "a", plan, session["id"], 20, 8, False)
            self.assertEqual(program_summary(updated, store.logs("a"))["done"], 1)
            self.assertEqual(store.logs("a")[0]["minutes"], 20)
            with self.assertRaises(ValueError):
                complete_session(store, "a", plan, session["id"], 20, 8, False)
            self.assertEqual(len(store.logs("a")), 1)

    def test_pain_completion_pauses(self):
        with tempfile.TemporaryDirectory() as folder:
            store = Store(Path(folder) / "test.db")
            p = Profile()
            plan = create_program(p, [])
            store.save_workspace("a", {"program": plan})
            complete_session(store, "a", plan, next_session(plan)["id"], 5, 6, True)
            self.assertTrue(store.workspace("a")["paused"])
