import itertools
import json
import tempfile
import unittest
from dataclasses import asdict
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

from coach.domain import Profile, make_plan, screen, validate_plan, recent_logs
from coach.knowledge import retrieve, validate_citations, load_sources
from coach.pose import CycleCounter, angle
from coach.storage import Store
from coach.workflow import run_local
from coach.llm import explain


class CoreTests(unittest.TestCase):
    def test_all_calendars_fit_budget(self):
        # 所有1–6天组合，验证总时长、日历与力量恢复间隔。
        for n in range(1, 7):
            for days in itertools.combinations(range(7), n):
                p = Profile(days=list(days), minutes=15, sport="篮球")
                result = validate_plan(make_plan(p), p)
                self.assertEqual(result["weekly_minutes"], n * 15)
                strength = [s["day_index"] for s in result["sessions"] if s["kind"] == "通用·力量"]
                for a, b in itertools.combinations(strength, 2):
                    self.assertGreater(min(abs(a - b), 7 - abs(a - b)), 1)

    def test_unknown_goal_maintains(self):
        plan = make_plan(Profile(goal="不确定"))
        self.assertEqual(plan["nutrition"]["goal"], "维持")
        self.assertEqual(plan["nutrition"]["energy_kcal"], plan["metrics"]["tdee"])

    def test_health_gate(self):
        for p in [Profile(age=16), Profile(risk=True), Profile(weight=45), Profile(weight=120)]:
            self.assertTrue(screen(p))
        self.assertFalse(screen(Profile()))

    def test_fatigue_and_old_records(self):
        today = date.today()
        rows = [{"day": today.isoformat(), "fatigue": 9, "pain": False},
                {"day": (today - timedelta(days=20)).isoformat(), "fatigue": 1, "pain": True}]
        self.assertEqual(len(recent_logs(rows)), 1)
        self.assertFalse(screen(Profile(), rows))
        self.assertEqual(make_plan(Profile(minutes=40), rows)["sessions"][0]["minutes"], 32)
        rows[0]["pain"] = True
        self.assertTrue(screen(Profile(), rows))

    def test_allergy_avoids_food_examples(self):
        notes = make_plan(Profile(allergies="大豆、鸡蛋"))["nutrition"]["notes"]
        self.assertFalse(any("示例搭配" in note for note in notes))

    def test_no_court_no_shooting_drill(self):
        p = Profile(sport="篮球", basketball=True, court=False)
        blocks = [b["动作"] for s in make_plan(p)["sessions"] for b in s["blocks"]]
        self.assertNotIn("近距离定点投篮", blocks)

    def test_retrieval_unknown_and_citations(self):
        self.assertFalse(retrieve("量子纠缠"))
        docs = retrieve("增肌蛋白质")
        self.assertTrue(any(d["id"] == "ISSN-PROTEIN-2017" for d in docs))
        self.assertTrue(validate_citations("参考[ISSN-PROTEIN-2017]", docs))
        self.assertFalse(validate_citations("参考[FAKE-2026]", docs))
        self.assertFalse(validate_citations("无引用", docs))

    def test_database_isolation_and_upsert(self):
        with tempfile.TemporaryDirectory() as folder:
            store = Store(Path(folder) / "test.db")
            for key in ["a", "b"]:
                store.save_profile(key, asdict(Profile()))
            row = {"day": date.today().isoformat(), "weight": 70, "minutes": 30, "fatigue": 3, "pain": False}
            store.save_log("a", row)
            store.save_log("a", {**row, "minutes": 20})
            self.assertEqual(len(store.logs("a")), 1)
            self.assertEqual(store.logs("a")[0]["minutes"], 20)
            self.assertFalse(store.logs("b"))
            store.save_report("a", {"x": 1})
            store.delete_profile("a")
            self.assertFalse(store.reports("a"))
            self.assertIn("b", store.profiles())

    def test_complete_cycles_and_occlusion(self):
        c = CycleCounter()
        for t, value in [(0, 170), (.2, 170), (.5, 80), (.7, 80)]:
            c.update(value, t)
        self.assertEqual(c.count, 0)
        c.update(170, 1)
        c.update(170, 1.2)
        self.assertEqual(c.count, 1)
        c.update(80, 1.5)
        c.update(80, 1.7)
        c.update(None, 1.8)
        c.update(170, 2)
        c.update(170, 2.2)
        self.assertEqual(c.count, 1)

    def test_angle_and_degenerate_points(self):
        self.assertAlmostEqual(angle((0, 1), (0, 0), (1, 0)), 90)
        self.assertIsNone(angle((0, 0), (0, 0), (1, 1)))

    def test_workflow_gates_and_no_evidence(self):
        base = {"profile": asdict(Profile()), "logs": [], "question": "", "use_ai": False}
        out = run_local({**base, "task": "plan"})
        self.assertIn("sessions", out["result"])
        out = run_local({**base, "task": "general", "profile": asdict(Profile(risk=True))})
        self.assertTrue(out["blocked"])
        self.assertNotIn("sessions", out["result"])
        out = run_local({**base, "task": "qa", "question": "量子纠缠"})
        self.assertFalse(out["evidence"])

    def test_llm_timeout_fallback(self):
        with patch("urllib.request.urlopen", side_effect=TimeoutError):
            answer, status = explain("qa", "蛋白质", {}, retrieve("蛋白质"), "test")
            self.assertEqual(answer, "")
            self.assertIn("异常", status)

    def test_invalid_inputs(self):
        for p in [Profile(days=[]), Profile(days=[1, 1]), Profile(weight=float("nan")), Profile(sport="未知")]:
            with self.assertRaises(ValueError):
                p.validate()


if __name__ == "__main__":
    unittest.main()
